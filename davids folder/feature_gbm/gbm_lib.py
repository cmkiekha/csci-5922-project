"""Helpers for run_gbm.py: hand-built features for every (query, candidate) pair, read by gradient boosting.

Every feature is computed from the query's masked membership matrix (the same one the baseline's query graph
uses), the protein interactions and the molecular-function links. No hidden answer is ever an input, except in
the one arm marked ORACLE, which is told which clue is the decoy (a diagnostic, not a usable method).
"""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "baseline_gnn"))
from baseline_lib import B, C, data, log  # noqa: E402,F401  (team package and baseline helpers, unchanged)
import baseline_lib as L  # noqa: E402,F401
from pathway_completion import evidence, fusion  # noqa: E402

KINDS = evidence.KINDS  # P PP F M PF FP PM MP (see evidence.counts)
GROUPS = {}  # feature name -> feature group, filled by names()


def names():
    out = []

    def add(group, *cols):
        for c in cols:
            GROUPS[c] = group
            out.append(c)

    add("GNN (fine-tuned MOTIF)", "motif_z", "motif_rank")
    add("fixed rules", "vote_z", "vote_rank", "walk_z", "walk_rank")
    for stat in ("mean", "max", "min", "n_clues"):
        add("paths to the clues", *[f"{k}_{stat}" for k in KINDS])
    add("decoy-aware (estimated decoy)", *[f"{k}_without_suspect" for k in KINDS], *[f"{k}_to_suspect" for k in KINDS])
    add("protein itself", "log_degree", "log_functions", "log_pathways")
    add("candidate-to-candidate", "pool_ppi", "pool_ppi_top", "pool_ppi_rule_weighted", "pool_shared_functions",
        "pool_shared_pathways")
    add("query context", "pool_size", "clue_coherence", "suspect_gap")
    return out


ORACLE_COLS = [f"{k}_without_decoy" for k in KINDS] + [f"{k}_to_decoy" for k in KINDS]


def clue_agreement(kg, clues, m):
    """How strongly each clue is linked to the other four (sum of scaled path counts). The decoy should be lowest."""
    e = evidence.scale(evidence.counts(kg, clues, clues, m))  # [clue, clue, kind]
    s = e.sum(-1)
    np.fill_diagonal(s, 0.0)
    return s.sum(1) / (len(clues) - 1)


def query_features(kg, row, motif_score, held):
    """Feature matrix for the visible candidates of one query; also the oracle-decoy columns separately."""
    u = int(np.flatnonzero(kg.ids == row["path"])[0])
    m = kg.masked_membership(u, held)
    vis = np.flatnonzero(row["visible"])
    pool = row["pool"][vis]
    clues = row["clues"]
    tie = kg.tie[pool]
    ev = evidence.scale(evidence.counts(kg, clues, pool, m))  # [candidate, clue, kind]

    agree = clue_agreement(kg, clues, m)
    suspect = int(np.argmin(agree))
    decoy = data.make_query(kg, u, row["draw"], "hard").replaced
    keep = np.arange(len(clues)) != suspect
    keep_true = np.arange(len(clues)) != decoy

    base = fusion.features({"motif": motif_score[vis], "vote": row["vote"][vis], "walk": row["walk"][vis]},
                           ("motif", "vote", "walk"), tie)
    P = (kg.P[pool][:, pool] > 0).astype(float)
    G = (kg.G[pool] > 0).astype(float)
    M = (m[:, pool] > 0).astype(float)
    rrf = row["rrf"][vis]
    top = np.zeros(len(pool))
    top[np.argsort(-rrf)[:20]] = 1.0
    pathways = np.asarray(M.sum(0)).ravel()
    n = len(pool)
    cols = [base,
            ev.mean(1), ev.max(1), ev.min(1), (ev > 0).sum(1),
            ev[:, keep].mean(1), ev[:, suspect],
            np.column_stack([np.log1p(kg.degree[row["pool"][vis]]), np.log1p(kg.n_functions[row["pool"][vis]]),
                             np.log1p(pathways)]),
            np.column_stack([np.asarray(P.sum(1)).ravel(), P @ top, P @ (rrf / rrf.max()),
                             np.asarray(((G @ G.T) > 0).sum(1)).ravel() / n,
                             np.asarray(((M.T @ M) > 0).sum(1)).ravel() / n]),
            np.column_stack([np.full(n, n), np.full(n, agree.mean()), np.full(n, np.sort(agree)[1] - agree.min())])]
    x = np.column_stack(cols).astype(np.float32)
    oracle = np.column_stack([ev[:, keep_true].mean(1), ev[:, decoy]]).astype(np.float32)
    return dict(x=x, oracle=oracle, y=row["target"][vis], tie=tie, den=row["den"], path=row["path"],
                group=row["group"], draw=row["draw"], suspect_is_decoy=suspect == decoy)


@torch.no_grad()
def motif_scores(net, rows):
    return [net(r).numpy() for r in rows]
