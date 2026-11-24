"""Software checks: leakage guards, query sampling, the sparse operator and which parameters train."""
import copy

import numpy as np
import pandas as pd
import pytest
import torch
from torch_geometric.data import Data

from pathway_completion import backbone as B, config as C, data, evidence, fusion, pipeline, retrieval


def test_comparison_requires_all_archived_rows_once(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "RECORDED", tmp_path)
    rows = pd.DataFrame({"arm": ["motif", "motif"], "seed": [11, 11],
                         "path": [1, 2], "draw": [20, 20], "hits": [3, 4]})
    rows.to_csv(tmp_path / "check_rows.csv.gz", index=False)
    assert pipeline.compare("check", rows).hit_mismatches.sum() == 0
    with pytest.raises(ValueError, match="missing 1 archived"):
        pipeline.compare("check", rows.iloc[:1])
    with pytest.raises(pd.errors.MergeError):
        pipeline.compare("check", pd.concat([rows, rows.iloc[:1]]))
    with pytest.raises(ValueError, match="Missing comparison columns"):
        pipeline.compare("check", rows.drop(columns="draw"))
    extra = pd.concat([rows, rows.iloc[:1].assign(arm="extra")])
    assert pipeline.compare("check", extra).rows.sum() == len(rows)


@pytest.fixture(scope="module")
def kg():
    return data.load()


@pytest.fixture(scope="module")
def row(kg):
    u = int(sorted(kg.train)[0])
    return pipeline.build_row(kg, {"motif": B.load_backbone("motif")}, u, C.TRAIN_DRAWS[0], "hard")


def test_splits_are_disjoint_by_overlap_group(kg):
    assert (len(kg.train), len(kg.dev), len(kg.reserved)) == (746, 134, 125)
    groups = [set(kg.groups[s]) for s in (kg.train, kg.dev, kg.reserved)]
    assert not groups[0] & groups[1] and not groups[2] & (groups[0] | groups[1])
    assert set(kg.folds) == set(int(u) for u in kg.train)
    by_group = {}
    for u, f in kg.folds.items():
        by_group.setdefault(int(kg.groups[u]), set()).add(f)
    assert all(len(f) == 1 for f in by_group.values())


def test_group_mask_removes_the_whole_overlap_group(kg):
    u = next(int(u) for u in kg.train if (kg.groups[kg.train] == kg.groups[u]).sum() > 1)
    m = kg.masked_membership(u)
    same = kg.groups[kg.train] == kg.groups[u]
    assert same.sum() > 1 and m[same].nnz == 0 and m[~same].nnz == kg.mem_train[~same].nnz


def test_strict_mask_also_removes_held_out_folds(kg):
    u = int(sorted(kg.train)[0])
    held = ((kg.folds[u] + 1) % C.FOLDS,)
    m = kg.masked_membership(u, held)
    gone = (kg.groups[kg.train] == kg.groups[u]) | np.isin(kg.train_fold, held)
    assert C.STRICT and m[gone].nnz == 0 and m[~gone].nnz == kg.mem_train[~gone].nnz


def test_wide_list_is_the_rule_ordering_cut_at_a_fixed_length(kg):
    u = int(sorted(kg.train)[0])
    q = data.make_query(kg, u, C.TRAIN_DRAWS[0])
    r = retrieval.retrieve(kg, q.clues, kg.masked_membership(u))
    wide = retrieval.wide_pool(kg, r, q.excluded)
    assert len(wide) == C.WIDE_LIST and not set(wide) & set(q.excluded)
    assert set(np.setdiff1d(r["pool"], q.excluded)) <= set(wide)


def test_path_evidence_uses_only_the_membership_it_is_given(kg):
    u = int(sorted(kg.train)[0])
    q = data.make_query(kg, u, C.TRAIN_DRAWS[0])
    cands = np.setdiff1d(np.arange(200), q.excluded)
    m = kg.masked_membership(u)
    full, none = evidence.counts(kg, q.clues, cands, m), evidence.counts(kg, q.clues, cands, m * 0)
    pathway = [evidence.KINDS.index(k) for k in ("M", "PM", "MP")]
    assert full.shape == (len(cands), C.N_CLUES, len(evidence.KINDS)) and (full >= 0).all() and full[..., pathway].any()
    assert not none[..., pathway].any() and np.array_equal(np.delete(full, pathway, -1), np.delete(none, pathway, -1))


def test_hard_query_substitutes_one_non_member(kg):
    u = int(kg.dev[0])
    hard, clean = data.make_query(kg, u, 110), data.make_query(kg, u, 110, "clean")
    members = set(hard.truth)
    assert hard.clues[hard.replaced] not in members and all(c in members for i, c in enumerate(hard.clues) if i != hard.replaced)
    assert set(clean.clues) <= members and set(hard.clues) <= set(hard.excluded) and set(clean.clues) <= set(hard.excluded)


def test_row_never_scores_inputs(row):
    assert not set(row["clues"]) & set(row["pool"])
    assert not row["target"][~row["visible"]].any() and row["den"] >= row["target"].sum()


def test_sparse_layer_equals_explicit_messages():
    layer = copy.deepcopy(B.load_backbone("motif").entity_model.layers[4])
    g = Data(edge_index=torch.tensor([[0, 0, 1, 2, 2], [1, 1, 2, 0, 1]]), edge_type=torch.tensor([0, 0, 1, 2, 0]), num_nodes=3)
    torch.manual_seed(101)
    h, boundary, rel = torch.randn(3, 64), torch.randn(3, 64), torch.randn(1, 6, 64)
    got = B.step(layer, h, boundary, rel, B.adjacencies(g))
    messages = h[g.edge_index[1]] * layer.relation_projection(rel)[0][g.edge_type]
    update = boundary.clone().index_add(0, g.edge_index[0], messages)
    expected = h + layer.activation(layer.layer_norm(layer.linear(torch.cat([h, update], -1))))
    assert torch.allclose(got, expected, atol=2e-6)


@pytest.mark.parametrize("scope,expected", [("partial", 20), ("head", 4)])
def test_only_declared_parameters_train(row, scope, expected):
    net = B.Ranker("motif", 11, scope)
    B.pairwise_loss(net(row), row).backward()
    trained = [n for n, p in net.named_parameters() if p.grad is not None]
    assert len(trained) == expected and all(p.requires_grad for n, p in net.named_parameters() if n in trained)
    assert all(".mlp." in n or (scope == "partial" and (".layers.4." in n or ".layers.5." in n)) for n in trained)


def test_combiner_learns_to_rank():
    rng = np.random.default_rng(0)
    blocks = []
    for _ in range(640):
        y = np.zeros(30, bool)
        y[:5] = True
        x = rng.normal(size=(30, 2)) + y[:, None] * [1.5, 0.0]
        blocks.append((x, y))
    combiner = fusion.fit(blocks, seed=11, hidden=0)
    x, y = blocks[0]
    assert combiner(x)[y].mean() > combiner(x)[~y].mean()
