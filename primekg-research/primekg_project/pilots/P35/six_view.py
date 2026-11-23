"""Full and leave-one-clue-out views with shared, context-conditioned graph propagation."""
import torch
from torch import nn


class SixViewCorrection(nn.Module):
    def __init__(self, readout, width=16, relations=6):
        super().__init__()
        if readout not in {'full', 'uniform', 'learned'}:
            raise ValueError(readout)
        self.readout = readout
        self.relations = relations
        self.start = nn.Parameter(torch.randn(width) * 0.5)
        self.source_rel = nn.Parameter(torch.randn(relations, width) / relations ** 0.5)
        self.context_gate = nn.Linear(width, relations)
        self.view_rel = nn.Parameter(torch.randn(relations, width, width) / (relations * width) ** 0.5)
        self.self_layer = nn.Linear(width, width)
        self.candidate_head = nn.Sequential(nn.Linear(2 * width, width), nn.Tanh(), nn.Linear(width, 1))
        self.view_head = nn.Sequential(nn.Linear(width, width), nn.Tanh(), nn.Linear(width, 1))
        nn.init.zeros_(self.candidate_head[-1].weight)
        nn.init.zeros_(self.candidate_head[-1].bias)

    def views(self, r):
        n, k = r['n'], len(r['clues'])
        if k < 1:
            raise ValueError('At least one supplied protein is required.')
        width = self.start.numel()
        graph = torch.sparse_coo_tensor(torch.as_tensor(r['op_idx'], dtype=torch.long),
                                        torch.as_tensor(r['op_val']), (self.relations * n, n), is_coalesced=True)
        pos = torch.arange(k)
        source = torch.zeros(n, k, dtype=self.start.dtype)
        source[1+pos, pos] = 1
        # Keep each source separate while sending the first messages.
        first = torch.sparse.mm(graph, source).reshape(self.relations, n, k)
        states = torch.relu(source[..., None] * self.start + torch.einsum('rnk,rd->nkd', first, self.source_rel))
        included = torch.ones(1, k, dtype=states.dtype)
        if self.readout != 'full' and k > 1:
            included = torch.cat([included, 1 - torch.eye(k, dtype=states.dtype)])
        included = included / included.sum(1, keepdim=True)
        # The source-subset mean is defined at every node. The context summarizes it at the included clues.
        h = torch.einsum('nkd,vk->nvd', states, included)
        context = torch.einsum('kvd,vk->vd', h[1:1+k], included)
        gates = 2 * torch.sigmoid(self.context_gate(context))
        messages = torch.sparse.mm(graph, h.reshape(n, -1)).reshape(self.relations, n, len(included), width)
        messages = torch.einsum('rnvd,rdf,vr->nvf', messages, self.view_rel, gates)
        at = torch.as_tensor(r['nodes'], dtype=torch.long)
        propagated = h[at] + torch.relu(self.self_layer(h[at]) + messages[at])
        scores = torch.tanh(self.candidate_head(torch.cat([h[at], propagated], dim=-1))).squeeze(-1)
        if self.readout == 'learned':
            weights = self.view_head(context).flatten().softmax(0)
        else:
            weights = torch.full((len(included),), 1 / len(included), dtype=scores.dtype)
        return scores, weights

    def forward(self, r):
        scores, weights = self.views(r)
        return scores @ weights
