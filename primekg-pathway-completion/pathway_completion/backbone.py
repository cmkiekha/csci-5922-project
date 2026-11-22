"""Query graphs and the pretrained MOTIF / ULTRA backbones, partially fine-tuned for pathway completion.

Reused from the MOTIF repository: the model classes, the released checkpoints and the
relation (hyper)graph builders. Added here: the query-graph construction, a CPU sparse
implementation of the entity layers (equal to the released fused kernel), caching of the
four frozen layers, and fine-tuning of the last two layers and the head with a pairwise loss.
"""
import hashlib
import sys

import numpy as np
import torch
from torch import nn
from torch_geometric.data import Data

from . import config as C

sys.path.insert(0, str(C.UPSTREAM))
from motif import models, tasks  # noqa: E402  (upstream MOTIF code)

torch.set_num_threads(1)  # results are reproduced exactly only single-threaded
N_RELATIONS = 6           # membership (and query attachment), interaction, function, and their inverses


# ---------------------------------------------------------------------------
# Query graph
# ---------------------------------------------------------------------------
def query_graph(kg, proteins, m, support=range(C.N_CLUES), evidence="full"):
    """Local graph around clues and candidates.

    Node 0 is the anonymous query node attached to the clues (relation 0); nodes 1..n are
    `proteins` (clues first, then candidates); then function terms, then training pathways.
    Every relation gets an inverse (+3). The relation graphs are built after the group mask.
    """
    n = len(proteins)
    go = kg.G[proteins].tocoo()
    ppi = kg.P[proteins][:, proteins].tocoo()
    if evidence == "no_functions":
        go = type(go)(go.shape)
    if evidence == "no_ppi":
        ppi = type(ppi)(ppi.shape)
    terms, term_index = np.unique(go.col, return_inverse=True)
    bg = m[:, proteins].tocoo()
    pathways, path_index = np.unique(bg.row, return_inverse=True)
    triples = np.concatenate([
        np.stack([n + 1 + len(terms) + path_index, 1 + bg.col, np.zeros(bg.nnz, int)], 1),
        np.stack([1 + ppi.row, 1 + ppi.col, np.ones(ppi.nnz, int)], 1),
        np.stack([1 + go.row, n + 1 + term_index, np.full(go.nnz, 2, int)], 1),
        np.array([[0, 1 + int(i), 0] for i in support])])
    edge = torch.as_tensor(triples, dtype=torch.long)
    index = edge[:, :2].T.contiguous()
    graph = Data(edge_index=torch.cat([index, index.flip(0)], 1), edge_type=torch.cat([edge[:, 2], edge[:, 2] + 3]),
                 num_relations=N_RELATIONS, num_nodes=n + 1 + len(terms) + len(pathways), device=torch.device("cpu"))
    return tasks.build_relation_hypergraph(graph)


def adjacencies(graph):
    """One sparse matrix per relation. Row is the receiving node (edge_index[0]), as in the released kernel."""
    out = []
    for r in range(N_RELATIONS):
        index = graph.edge_index[:, graph.edge_type == r]
        out.append(torch.sparse_coo_tensor(index, torch.ones(index.shape[1]), (graph.num_nodes, graph.num_nodes)).coalesce())
    return out


# ---------------------------------------------------------------------------
# Backbones
# ---------------------------------------------------------------------------
def load_backbone(name):
    """Released checkpoint, loaded strictly after checking its hash."""
    conf = dict(input_dim=64, hidden_dims=[64] * 6, aggregate_func="sum", short_cut=True)
    entity = dict(conf, message_func="distmult", layer_norm=True)
    model = models.MOTIF(dict(conf), entity) if name == "motif" else models.Ultra(dict(entity), dict(entity))
    file, sha = C.CHECKPOINTS[name]
    path = C.UPSTREAM / "ckpts" / file
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha, f"unexpected checkpoint {path}"
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True)["model"], strict=True)
    for layer in [*model.relation_model.layers, *model.entity_model.layers]:
        layer.use_triton = False
    return model.eval()


def step(layer, h, boundary, rel, adj):
    """One entity layer: DistMult messages, sum aggregation, boundary, linear, layer norm, ReLU, residual."""
    relations = layer.relation_projection(rel)[0]
    update = boundary
    for r, a in enumerate(adj):
        update = update + torch.sparse.mm(a, h) * relations[r]
    out = layer.linear(torch.cat([h, update], -1))
    if layer.layer_norm is not None:
        out = layer.layer_norm(out)
    if layer.activation is not None:
        out = layer.activation(out)
    return h + out


@torch.no_grad()
def frozen_view(model, graph, adj, name):
    """Relation representations and the first four entity layers, which are never trained."""
    rel_graph = graph.relation_hypergraph if name == "motif" else tasks.build_relation_graph(graph).relation_graph
    rel = model.relation_model(rel_graph, torch.zeros(1, dtype=torch.long))
    boundary = torch.zeros(graph.num_nodes, 64)
    boundary[0] = rel[0, 0]  # the query relation is membership
    h = boundary
    for layer in model.entity_model.layers[:C.FROZEN_LAYERS]:
        h = step(layer, h, boundary, rel, adj)
    return dict(h=h, rel=rel)


class Ranker(nn.Module):
    """Backbone with the last two entity layers and the scoring head trainable ('partial'), or the head only."""

    def __init__(self, backbone="motif", seed=11, scope="partial"):
        super().__init__()
        torch.manual_seed(seed)
        self.model = load_backbone(backbone)
        trainable = [self.model.entity_model.mlp]
        if scope == "partial":
            trainable += list(self.model.entity_model.layers[C.FROZEN_LAYERS:])
        for p in self.model.parameters():
            p.requires_grad_(False)
        for module in trainable:
            for p in module.parameters():
                p.requires_grad_(True)

    def forward(self, row, backbone="motif"):
        view, adj = row["views"][backbone], row["adj"]
        boundary = torch.zeros_like(view["h"])
        boundary[0] = view["rel"][0, 0]
        h = view["h"]
        for layer in self.model.entity_model.layers[C.FROZEN_LAYERS:]:
            h = step(layer, h, boundary, view["rel"], adj)
        h = h[1 + C.N_CLUES:1 + C.N_CLUES + len(row["pool"])]  # candidate nodes
        return self.model.entity_model.mlp(torch.cat([h, view["rel"][0, 0].expand(len(h), -1)], -1)).squeeze(-1)


def pairwise_loss(score, row):
    """Every retrieved recorded member above every unrecorded candidate (unrecorded is not a confirmed negative)."""
    positive = torch.tensor(row["target"])
    negative = torch.tensor(row["visible"] & ~row["target"])
    if not positive.any() or not negative.any():
        return None
    return torch.nn.functional.softplus(score[negative][None, :] - score[positive][:, None]).mean()


def fine_tune(backbone, seed, rows_for_draw, scope="partial"):
    """One epoch per training draw; queries in a seeded order; AdamW with gradient clipping."""
    net = Ranker(backbone, seed, scope)
    params = [p for p in net.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=C.LR, weight_decay=C.WEIGHT_DECAY)
    rng = np.random.default_rng(seed)
    losses = []
    for draw in C.TRAIN_DRAWS:
        rows = rows_for_draw(draw)
        epoch = []
        for i in rng.permutation(len(rows)):
            row = rows[i]
            optimizer.zero_grad()
            loss = pairwise_loss(net(row, backbone), row)
            if loss is None:
                continue
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, C.CLIP)
            optimizer.step()
            epoch.append(float(loss.detach()))
        losses.append(float(np.mean(epoch)))
    return net.eval(), losses
