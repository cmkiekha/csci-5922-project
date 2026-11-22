"""Independent recheck of P31. Written before the results exist; imports no pilot code.

(1) Recomputes every top-20 hit count of systems B and C from the saved score arrays, with candidates and labels read
    from the saved label arrays, tie-breaks from the data module, and a ranking written here.
(2) Takes system A from P27a's committed rows.
(3) Recomputes Recall@20 and the declared contrasts with its own bootstrap (different seed, 20,000 resamples of
    overlap groups) and re-derives the decision.
Not rechecked: the rebuilt features and the refitted scorers. Each was computed once.

Usage: python recheck.py --base /path/to/motif_stage3
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

RES, SEEDS = HERE / "results", (11, 17, 31)
rows = pd.read_csv(RES / "query_scores.csv.gz")
mine, mismatch = [], 0
for fold in range(5):
    labels = np.load(RES / "scores" / f"fold{fold}_seed11.npz")
    for seed in SEEDS:
        scores = np.load(RES / "scores" / f"fold{fold}_seed{seed}.npz")
        for r in rows[(rows.fold == fold) & (rows.seed == seed)].itertuples():
            ids, y = labels[f"labels|{r.input}|{r.path}|{r.draw}"]
            s = scores[f"{r.system}|{r.input}|{r.path}|{r.draw}"]
            top = sorted(range(len(s)), key=lambda i: (-float(s[i]), pk.tie[ids[i]]))[:20]
            hits = int(sum(y[i] for i in top))
            mismatch += int(hits != r.hits or int(y.sum()) != r.on_list)
            mine.append((r.system, r.input, r.seed, r.path, r.group, r.draw, hits / r.hidden))
out = dict(hit_counts_recomputed=len(mine), hit_mismatches=mismatch)
t = pd.DataFrame(mine, columns=["system", "input", "seed", "path", "group", "draw", "recall"])
old = pd.read_csv(HERE.parent / "P27a" / "results" / "scores.csv.gz")
old = old[old.arm == "evidence_by_clue"][["input", "seed", "path", "draw", "hits"]]
key = rows[rows.system == "B"][["input", "seed", "path", "draw", "group", "hidden"]]
a = old.merge(key, on=["input", "seed", "path", "draw"])
out["system_a_rows_from_committed_p27a"] = dict(rows=len(a), expected=len(key))
t = pd.concat([t, pd.DataFrame(dict(system="A", input=a.input, seed=a.seed, path=a.path, group=a.group, draw=a.draw, recall=a.hits / a.hidden))], ignore_index=True)


def contrast(kind: str, left: str, right: str) -> list[float]:
    val = lambda s: t[(t.system == s) & (t.input == kind)].groupby(["path", "group"]).recall.mean()  # noqa: E731
    v = val(left) - val(right)
    g = v.index.get_level_values("group").values
    ids = np.unique(g)
    sums, counts = np.array([v.values[g == k].sum() for k in ids]), np.array([(g == k).sum() for k in ids])
    pick = np.random.default_rng(1313).integers(0, len(ids), size=(20000, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return [float(v.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


theirs = pd.read_csv(RES / "contrasts.csv")
agree, got = {}, {}
for r in theirs.itertuples():
    m = got[(r.input, r.left, r.right)] = contrast(r.input, r.left, r.right)
    agree[f"{r.input}: {r.left} minus {r.right}"] = dict(recheck=[round(100 * x, 3) for x in m], analysis=[round(100 * x, 3) for x in (r.estimate, r.low, r.high)],
                                                        estimate_matches=bool(abs(m[0] - r.estimate) < 1e-12), interval_within_0_05_points=bool(abs(m[1] - r.low) < 5e-4 and abs(m[2] - r.high) < 5e-4))
out["contrasts"] = agree
c_ok = got[("hard", "C", "B")][1] > 0 and got[("clean", "C", "A")][1] > -0.005
b_ok = got[("hard", "B", "A")][1] > 0 and got[("clean", "B", "A")][1] > -0.005
row = "carry C forward" if c_ok else "keep the wider list with the original frozen scorer" if b_ok else "keep the original reference"
decision = json.loads((RES / "decision.json").read_text())
out["decision"] = dict(from_recheck=row, verdict_in_analysis=decision["verdict"], same=bool(row in decision["verdict"]))
out["passed"] = bool(mismatch == 0 and len(a) == len(key) and out["decision"]["same"] and all(v["estimate_matches"] and v["interval_within_0_05_points"] for v in agree.values()))
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
