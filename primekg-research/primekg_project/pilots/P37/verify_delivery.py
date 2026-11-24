"""P37 delivery check, written by Claude (Anthropic) on 23 November 2026, independent of the pilot's own code.

    python verify_delivery.py <package directory> <received directory>

Checks what can be checked from the delivered tables, rankings and the project's own package:
checksums; scores and intervals recomputed from the query table; every ranking list against the query it
belongs to; the `current` arm against the project's recorded P31-B rows and against a fresh recomputation of
the P31-B ordering. The pilot's own plan and code were not in the archive, so nothing here checks them.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "P33"))
RECEIVED = Path(sys.argv[2]).resolve()
import p33  # noqa: E402  (reads the package directory from sys.argv[1])
from p33 import C, ONES, data  # noqa: E402

out = {}
sha = json.load(open(RECEIVED / "SHA256.json"))
out["checksums"] = dict(listed=len(sha), matching=int(sum(hashlib.sha256((RECEIVED / k).read_bytes()).hexdigest() == v for k, v in sha.items())),
                        files_not_listed=sorted(set(str(p.relative_to(RECEIVED)) for p in RECEIVED.rglob("*") if p.is_file()) - set(sha) - {"SHA256.json"}))

q = pd.read_csv(RECEIVED / "results" / "queries.csv.gz")
rank = np.load(RECEIVED / "results" / "rankings.npz")["ranking"].astype(np.int64)
assert len(q) == len(rank)
kg = data.load()
index = {int(p): u for u, p in enumerate(kg.ids)}
out["scope"] = dict(rows=len(q), pathways=int(q.path.nunique()), groups=int(q.group.nunique()),
                    folds_of_the_pathways=sorted(set(int(kg.folds[index[int(p)]]) for p in q.path.unique())),
                    draws={k: sorted(int(d) for d in v) for k, v in q.groupby("condition").draw.unique().items()}, seeds=sorted(int(s) for s in q.seed.unique()))

# 1. Scores recomputed: pathway mean over draws and seeds, then mean over pathways
mine = (q.assign(recall_=100 * q.hits / q.den, coverage_=100 * q.retrieved / q.den).groupby(["condition", "arm", "path"])[["recall_", "coverage_"]].mean()
        .groupby(["condition", "arm"]).mean())
theirs = pd.read_csv(RECEIVED / "results" / "scores.csv").set_index(["condition", "arm"])
out["scores_recomputed"] = dict(largest_recall_difference=float((mine.recall_ - theirs.recall).abs().max()), largest_coverage_difference=float((mine.coverage_ - theirs.coverage).abs().max()))

# 2. Intervals recomputed with the project's procedure (5,000 resamples of overlap groups, seed 20261119)
per = q.assign(recall_=100 * q.hits / q.den).groupby(["condition", "arm", "path", "group"]).recall_.mean().reset_index()
saved, worst, redo = pd.read_csv(RECEIVED / "results" / "contrasts.csv"), 0.0, []
for _, c in saved[saved.metric == "recall"].iterrows():
    t = per[per.condition == c.condition].pivot_table(index=["path", "group"], columns="arm", values="recall_")
    d, g = (t[c.left] - t[c.right]).to_numpy(), t.index.get_level_values("group").to_numpy()
    ids = np.unique(g)
    total, count = np.array([d[g == i].sum() for i in ids]), np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(20261119).integers(len(ids), size=(5000, len(ids)))
    boot = total[pick].sum(1) / count[pick].sum(1)
    low, high = np.quantile(boot, [0.025, 0.975])
    worst = max(worst, abs(d.mean() - c.estimate), abs(low - c.low), abs(high - c.high))
    redo.append(dict(condition=c.condition, left=c.left, right=c.right, estimate=round(float(d.mean()), 3), low=round(float(low), 3), high=round(float(high), 3)))
pd.DataFrame(redo).to_csv(HERE / "results_check" / "recall_contrasts_recomputed.csv", index=False)
out["recall_contrasts_recomputed"] = dict(contrasts=len(redo), largest_difference_from_delivered=round(worst, 4))

# 3. Every list against its query. Hard and clean are the package's queries. The archive does not define the
#    reduced-input conditions; the reading that fits is: the first four (omit4) or three (omit3) of the clean
#    query's supplied proteins are supplied, and the omitted members return to the targets.
problems = dict(duplicates=0, supplied_or_excluded_in_list=0, den=0, retrieved=0, hits=0)
checked = {}
for kind, keep in (("hard", None), ("clean", None), ("omit4", 4), ("omit3", 3)):
    rows = q[q.condition == kind]
    for (path, draw), g in rows.groupby(["path", "draw"]):
        u = index[int(path)]
        base = data.make_query(kg, u, int(draw), "clean" if kind == "clean" else "hard")
        if keep is None:
            excluded, targets = base.excluded, np.setdiff1d(base.truth, base.excluded)
        else:
            excluded = data.make_query(kg, u, int(draw), "clean").clues[:keep]
            targets = np.setdiff1d(base.truth, excluded)
        for i, r in g.iterrows():
            lst = rank[i]
            problems["duplicates"] += int(len(np.unique(lst)) != len(lst))
            problems["supplied_or_excluded_in_list"] += int(np.isin(lst, excluded).any())
            problems["den"] += int(r.den != len(targets))
            problems["retrieved"] += int(r.retrieved != np.isin(lst, targets).sum())
            problems["hits"] += int(r.hits != np.isin(lst[:C.TOP_K], targets).sum())
    checked[kind] = len(rows)
out["lists_against_queries"] = dict(rows_checked=checked, mismatches=problems)

# 4. The `current` arm against the project's record and against a fresh recomputation of the P31-B ordering
recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
recorded = recorded[recorded.arm == "motif_rules_evidence_256"]
keys = ["condition", "path", "draw", "seed"]
cur = q[(q.arm == "current") & q.condition.isin(["hard", "clean"])]
both = cur.merge(recorded[keys + ["hits"]], on=keys, suffixes=("", "_recorded"))
out["current_against_record"] = dict(rows=len(both), equal_hits=int((both.hits == both.hits_recorded).sum()))
p33._init()
held = (0,)
p33._nets(held)
same = total = same_set = 0
top20, moved = [], []
for (path, draw, kind), g in cur.groupby(["path", "draw", "condition"]):
    u = index[int(path)]
    query, m = data.make_query(kg, u, int(draw), kind), kg.masked_membership(u, held)
    a = p33.answer(kg, query, m, held, ONES, ONES, ONES, {})
    for i, r in g.iterrows():
        order = a["cand"][np.lexsort((a["tie"], -a["final"][int(r.seed)].astype(np.float64)))]
        total += 1
        same += int(len(order) == rank.shape[1] and np.array_equal(order, rank[i]))
        same_set += int(set(order.tolist()) == set(rank[i].tolist()))
        top20.append(len(set(order[:C.TOP_K].tolist()) & set(rank[i][:C.TOP_K].tolist())))
        place = {int(p_): k for k, p_ in enumerate(order)}
        moved.append(max(abs(place[int(p_)] - k) for k, p_ in enumerate(rank[i])) if set(order.tolist()) == set(rank[i].tolist()) else -1)
out["current_order_recomputed"] = dict(lists=total, identical_order=same, identical_membership=same_set,
                                       mean_shared_top20=round(float(np.mean(top20)), 3), lists_with_identical_top20=int(np.sum(np.array(top20) == C.TOP_K)),
                                       median_largest_move_in_places=float(np.median(moved)), largest_move_in_places=int(np.max(moved)))
d = both[both.hits != both.hits_recorded]
out["current_against_record"].update(rows_differing_by_seed={int(k): int(v) for k, v in d.seed.value_counts().items()}, largest_difference_in_hits=int((d.hits - d.hits_recorded).abs().max()),
                                     macro_recall_delivered=round(float(100 * (both.hits / both.den).groupby(both.path).mean().mean()), 3),
                                     macro_recall_recorded=round(float(100 * (both.hits_recorded / both.den).groupby(both.path).mean().mean()), 3))

# 5. The teacher table: scores recomputed
t = pd.read_csv(RECEIVED / "results" / "teacher_queries.csv.gz")
ts = pd.read_csv(RECEIVED / "results" / "teacher_scores.csv").set_index(["metric", "arm"]).value
out["teacher_scores_recomputed"] = dict(largest_recall_difference=float(max(abs(t[t.arm == a].recall.mean() - ts[("recall", a)]) for a in t.arm.unique())),
                                        largest_cross_list_difference=float(max(abs(t[t.arm == a].cross_list_accuracy.mean() - ts[("cross_list_accuracy", a)]) for a in t.arm.unique())),
                                        pathways=int(t.path.nunique()), pathways_with_cross_list=int(t[t.arm == "five"].cross_list_accuracy.notna().sum()))

# 6. Weight files: trainable weights (the fixed edge-context table excluded)
import torch  # noqa: E402
counts = {}
for f in sorted((RECEIVED / "checkpoints").glob("*.pt")):
    w = torch.load(f, weights_only=True)["weights"]
    counts[f.stem] = int(sum(v.numel() for k, v in w.items() if k != "edge_context"))
out["trainable_weights_per_file"] = counts

json.dump(out, open(HERE / "results_check" / "verification.json", "w"), indent=1)
print(json.dumps(out, indent=1))
