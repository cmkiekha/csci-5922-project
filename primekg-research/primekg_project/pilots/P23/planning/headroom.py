"""P23 planning diagnostic: how much retrieval headroom do the fixed rules leave?

TRAINING pathways only. Development and reserved pathways are never queried.
Every query masks its whole pathway-overlap group before any score is computed,
exactly as motif_core.masked_membership and stage2.fixed_scores do. No model is
fitted and no neural network is involved.

Usage: python headroom.py /path/to/primekg-research/motif_stage3 OUT_DIR
"""
import sys
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy import sparse

BASE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path[:0] = [str(BASE), str(BASE / "data" / "pilot")]
import common as pk  # noqa: E402  (project module: graph, splits, sampling)
from walk_common import episode, clue_wise_walks, geometric_mean  # noqa: E402

DRAWS = (20, 21, 22, 23)            # the project's training clue draws
KS = (16, 32, 64, 128, 256, 512, 1024)
N = len(pk.cand)
INTERACTIONS = (pk.P > 0).astype(float)
FUNCTIONS = (pk.G > 0).astype(float)
TRAIN_SET = set(int(x) for x in pk.train)


def masked_membership(u):
    """Same rule as motif_core.masked_membership(u, 'train')."""
    allowed = pk.groups[pk.train] != pk.groups[u]
    m = pk.mem_train.multiply(allowed[:, None]).tocsr()
    m.eliminate_zeros()
    assert m[~allowed].nnz == 0
    return m, int((~allowed).sum())


def rank(score, allowed):
    ids = np.asarray(allowed)
    return ids[np.lexsort((pk.tie[ids], -score[ids]))]


def fixed_scores(clues, m):
    """Same arithmetic as stage2.fixed_scores for the intact 'hard' condition."""
    overlap = np.asarray(m[:, clues].sum(1)).ravel()
    weights = (overlap / np.maximum(1, pk.sizes[pk.train] + len(clues) - overlap)) ** 2
    vote = np.asarray(m.T @ weights).ravel()
    a = sparse.bmat([[INTERACTIONS, m.T, FUNCTIONS], [m, None, None], [FUNCTIONS.T, None, None]], format="csr")
    links = np.asarray(a.sum(0)).ravel()
    transition = (a @ sparse.diags(1 / np.maximum(links, 1))).tocsr()
    walk = geometric_mean(clue_wise_walks(transition, links, N, clues))
    allowed = np.setdiff1d(np.arange(N), clues)
    vr = rank(vote, allowed)
    wr = rank(walk, allowed)
    rv = np.full(N, N)
    rw = rv.copy()
    rv[vr] = np.arange(len(vr))
    rw[wr] = np.arange(len(wr))
    return vote, walk, rv, rw


def one(job):
    u, draw = job
    assert u in TRAIN_SET
    clues, _, excluded, truth = episode(pk, u, "hard", draw)
    m, masked_rows = masked_membership(u)
    vote, walk, rv, rw = fixed_scores(clues, m)
    hidden = np.setdiff1d(truth, excluded)          # scored hidden members
    den = len(truth) - 5                            # project denominator
    assert len(hidden) == den
    best = np.minimum(rv[hidden], rw[hidden])       # 0-based best rank under either rule
    rrf = 1 / (61 + rv) + 1 / (61 + rw)
    allowed = np.setdiff1d(np.arange(N), np.r_[clues])
    rrf_order = rank(rrf, allowed)
    rrf_rank = np.full(N, N)
    rrf_rank[rrf_order] = np.arange(len(rrf_order))
    rec = dict(path=int(pk.ids[u]), group=int(pk.groups[u]), draw=draw, den=den, masked_rows=masked_rows,
               size=int(pk.sizes[u]))
    for k in KS:
        in_pool = (rv[hidden] < k) | (rw[hidden] < k)
        pool_size = int(((rv < k) | (rw < k)).sum())
        got = int(in_pool.sum())
        rec[f"cov_union_{k}"] = got / den
        rec[f"pool_{k}"] = pool_size
        rec[f"ceil20_union_{k}"] = min(20, got) / den
        rec[f"cov_vote_{k}"] = float((rv[hidden] < k).sum()) / den
        rec[f"cov_walk_{k}"] = float((rw[hidden] < k).sum()) / den
        rec[f"cov_rrf_{k}"] = float((rrf_rank[hidden] < k).sum()) / den
    # What the current rules themselves place in the top 20 (reference, no model).
    rec["recall20_rrf"] = float((rrf_rank[hidden] < 20).sum()) / den
    rec["recall20_vote"] = float((rv[hidden] < 20).sum()) / den
    rec["recall20_walk"] = float((rw[hidden] < 20).sum()) / den
    # Describe the hidden members the standard pool (k=64) misses.
    miss = hidden[best >= 64]
    b = best[best >= 64]
    rec["missed"] = len(miss)
    for lo, hi in ((64, 128), (128, 256), (256, 512), (512, 1024), (1024, N + 1)):
        rec[f"missed_best_{lo}_{hi if hi <= 1024 else 'more'}"] = int(((b >= lo) & (b < hi)).sum())
    rec["missed_vote_zero"] = int((vote[miss] == 0).sum())
    rec["missed_no_ppi"] = int((pk.degree[miss] == 0).sum())
    rec["missed_no_function"] = int((pk.gn[miss] == 0).sum())
    rec["missed_no_other_pathway"] = int((np.asarray(m[:, miss].sum(0)).ravel() == 0).sum())
    hit = hidden[best < 64]
    rec["found_vote_zero"] = int((vote[hit] == 0).sum())
    rec["found_no_other_pathway"] = int((np.asarray(m[:, hit].sum(0)).ravel() == 0).sum())
    return rec


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert len(pk.train) == 746 and len(pk.valid) == 134 and len(pk.test) == 125, (len(pk.train), len(pk.valid), len(pk.test))
    jobs = [(int(u), d) for d in DRAWS for u in sorted(pk.train)]
    with ProcessPoolExecutor(max_workers=2) as ex:
        rows = list(ex.map(one, jobs, chunksize=16))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "headroom_training_queries.csv", index=False)
    per_path = df.groupby("path").mean(numeric_only=True)     # average draws within pathway first
    summary = {"queries": len(df), "pathways": int(df.path.nunique()), "proteins": int(N),
               "split_sizes": [len(pk.train), len(pk.valid), len(pk.test)],
               "valid_path_ids_sha": __import__("hashlib").sha256(",".join(map(str, sorted(int(x) for x in pk.ids[pk.valid]))).encode()).hexdigest()}
    table = []
    for k in KS:
        table.append(dict(k=k, pool_size=per_path[f"pool_{k}"].mean(), coverage_union=per_path[f"cov_union_{k}"].mean(),
                          ceiling20_union=per_path[f"ceil20_union_{k}"].mean(), coverage_vote=per_path[f"cov_vote_{k}"].mean(),
                          coverage_walk=per_path[f"cov_walk_{k}"].mean(), coverage_rrf_topk=per_path[f"cov_rrf_{k}"].mean()))
    summary["by_k"] = table
    summary["recall20_rules"] = {r: float(per_path[f"recall20_{r}"].mean()) for r in ("rrf", "vote", "walk")}
    tot_missed = int(df.missed.sum())
    tot_hidden = int(df.den.sum())
    summary["hidden_member_occurrences"] = tot_hidden
    summary["missed_at_k64"] = tot_missed
    summary["missed_share_micro"] = tot_missed / tot_hidden
    cols = [c for c in df.columns if c.startswith("missed_best_")]
    summary["missed_by_best_rank"] = {c.replace("missed_best_", ""): float(df[c].sum() / tot_missed) for c in cols}
    for c in ("missed_vote_zero", "missed_no_ppi", "missed_no_function", "missed_no_other_pathway"):
        summary[c + "_share"] = float(df[c].sum() / tot_missed)
    found = tot_hidden - tot_missed
    summary["found_vote_zero_share"] = float(df.found_vote_zero.sum() / found)
    summary["found_no_other_pathway_share"] = float(df.found_no_other_pathway.sum() / found)
    (OUT / "headroom_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
