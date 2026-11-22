"""Feasibility probe for the scheduled graph-retriever experiment (P32). Measures time only; no accuracy, no labels.

A generic query-conditioned message-passing network of the scheduled family (NBFNet-style: the five supplied proteins
are the boundary condition, messages are relation-specific, sums are taken over incoming edges) on the project's
whole graph: protein-protein edges, membership records of the 746 training pathways (an upper bound on size: the
strict policy removes some per query), GO links. Development and reserved pathways are not read. One training step = forward and backward
for one query. This is not P32's gate: P32's own architecture is not declared yet.
Usage: python p32_timing_probe.py /path/to/motif_stage3 out.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

BASE = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

torch.set_num_threads(2)
torch.manual_seed(0)
n_protein, n_path, n_term = len(pk.cand), pk.mem_train.shape[0], pk.G.shape[1]
pp_m, go_m, pw_m = pk.P.tocoo(), pk.G.tocoo(), pk.mem_train.tocoo()
keep = pp_m.row < pp_m.col  # each undirected protein-protein edge once
pp = np.stack([pp_m.row[keep], pp_m.col[keep]], 1)
pw = np.stack([pw_m.col, n_protein + pw_m.row], 1)
go = np.stack([go_m.row, n_protein + n_path + go_m.col], 1)
parts = [(pp, 0), (pw, 1), (go, 2)]
src = np.concatenate([np.r_[e[:, 0], e[:, 1]] for e, _ in parts])
dst = np.concatenate([np.r_[e[:, 1], e[:, 0]] for e, _ in parts])
rel = np.concatenate([np.r_[np.full(len(e), 2 * r), np.full(len(e), 2 * r + 1)] for e, r in parts])
src, dst, rel = torch.tensor(src), torch.tensor(dst), torch.tensor(rel)
nodes, out = n_protein + n_path + n_term, {}
for hidden, layers in ((32, 4), (32, 6), (64, 6)):
    rel_emb = torch.nn.Parameter(torch.randn(layers, 6, hidden) * 0.1)
    lin = torch.nn.ModuleList([torch.nn.Linear(2 * hidden, hidden) for _ in range(layers)])
    head = torch.nn.Linear(hidden, 1)
    query = torch.nn.Parameter(torch.randn(hidden) * 0.1)
    opt = torch.optim.AdamW([rel_emb, query, *lin.parameters(), *head.parameters()], lr=1e-3)
    times = []
    for step in range(6):
        clues = torch.randint(0, n_protein, (5,))
        start = time.monotonic()
        boundary = torch.zeros(nodes, hidden).index_add(0, clues, query.expand(5, hidden))
        h = boundary
        for k in range(layers):
            agg = torch.zeros(nodes, hidden).index_add(0, dst, h[src] * rel_emb[k][rel])
            h = torch.relu(lin[k](torch.cat([agg, boundary], 1))) + h
        score = head(h[:n_protein]).squeeze(1)
        loss = torch.nn.functional.softplus(score[torch.randint(0, n_protein, (64,))][None, :] - score[torch.randint(0, n_protein, (16,))][:, None]).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        times.append(time.monotonic() - start)
    out[f"hidden{hidden}_layers{layers}"] = dict(seconds_per_training_query=round(float(np.median(times[1:])), 3), weights=int(sum(p.numel() for p in [rel_emb, query, *lin.parameters(), *head.parameters()])))
result = dict(machine="2 CPU cores, no GPU", nodes=int(nodes), directed_edges=int(len(src)), edge_sets=[int(len(e)) for e, _ in parts], timings=out,
              note="Random supplied proteins and random targets; time only. Not P32's gate.")
Path(sys.argv[2]).write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
