"""Independent recheck of a P29 stage. Written before the stage's results exist; imports no project code.

(1) Recomputes every top-20 hit count from the saved score arrays, with labels and tie-breaks read from the
    prepared cache and a ranking written here.
(2) Confirms that the `baseline` rows equal P27a's committed hit counts for frozen evidence_by_clue.
(3) Recomputes Recall@20 by arm and every declared contrast with its own bootstrap (different seed, 20,000
    resamples of overlap groups) and re-derives the stage decision.
Not rechecked: the fitting itself. The models were trained once.

Usage: python recheck_stage1.py --cache /path/to/p29_cache/stage1 --stage 1
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = Path(sys.argv[sys.argv.index("--cache") + 1])
STAGE = int(sys.argv[sys.argv.index("--stage") + 1])
RES = HERE / "results" / f"stage{STAGE}"

rows = pd.read_csv(RES / "query_scores.csv.gz")
mismatch = checked = 0
mine = []
for (fold, seed), part in rows.groupby(["fold", "seed"]):
    scores, labels = np.load(RES / "scores" / f"fold{fold}_seed{seed}.npz"), np.load(CACHE / f"fold{fold}" / "labels.npz")
    for r in part.itertuples():
        name = f"{r.input}_{r.path}_{r.draw}"
        s, y = scores[f"{r.arm}|{r.input}|{r.path}|{r.draw}"], labels[name]
        tie = np.load(CACHE / f"fold{fold}" / f"{name}.npz")["tie"]
        top = sorted(range(len(s)), key=lambda i: (-float(s[i]), tie[i]))[:20]
        hits = int(sum(bool(y[i]) for i in top))
        mismatch += hits != r.hits
        checked += 1
        mine.append((r.arm, r.input, r.seed, r.path, r.group, r.draw, hits / r.hidden))
out = dict(stage=STAGE, hit_counts_recomputed=checked, hit_mismatches=int(mismatch))

old = pd.read_csv(HERE.parent / "P27a" / "results" / "scores.csv.gz")
old = old[old.arm == "evidence_by_clue"].rename(columns={"hits": "committed"})[["input", "seed", "path", "draw", "committed"]]
base = rows[rows.arm == "baseline"].merge(old, on=["input", "seed", "path", "draw"])
out["baseline_rows_against_committed_p27a"] = dict(rows=len(base), expected=int((rows.arm == "baseline").sum()), mismatches=int((base.hits != base.committed).sum()))

t = pd.DataFrame(mine, columns=["arm", "input", "seed", "path", "group", "draw", "recall"])
wide = t.pivot(index=["input", "seed", "path", "group", "draw"], columns="arm", values="recall")


def contrast(kind: str, a: str, b: str) -> list[float]:
    v = (wide.xs(kind, level="input")[a] - wide.xs(kind, level="input")[b]).groupby(level=["path", "group"]).mean()
    g = v.index.get_level_values("group").values
    ids = np.unique(g)
    sums, counts = np.array([v.values[g == i].sum() for i in ids]), np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(9292).integers(0, len(ids), size=(20000, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return [float(v.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


theirs = pd.read_csv(RES / "contrasts.csv").set_index(["input", "left", "right"])
agree = {}
for (kind, a, b), row in theirs.iterrows():
    m = contrast(kind, a, b)
    agree[f"{kind}: {a} minus {b}"] = dict(recheck=[round(100 * x, 3) for x in m], analysis=[round(100 * float(row[c]), 3) for c in ("difference", "low", "high")],
                                          estimate_matches=bool(abs(m[0] - row.difference) < 1e-12), interval_within_0_05_points=bool(abs(m[1] - row.low) < 5e-4 and abs(m[2] - row.high) < 5e-4))
out["contrasts"] = agree
summary = pd.read_csv(RES / "summary.csv")
recall = {(kind, a): float(wide.xs(kind, level="input")[a].groupby(level="path").mean().mean()) for kind in ("hard", "clean") for a in wide.columns}
out["recall_by_arm_matches"] = bool(all(abs(recall[(r.input, r.arm)] - r.recall) < 1e-12 for r in summary.itertuples()))
decision = json.loads((RES / "decision.json").read_text())
primary, clean = contrast("hard", "shared", "baseline")[1] > 0, contrast("clean", "shared", "baseline")[1] > -0.005
out["decision"] = dict(primary_passed_recheck=bool(primary), clean_safeguard_passed_recheck=bool(clean), primary_passed_analysis=decision["primary_passed"],
                       clean_safeguard_passed_analysis=decision["clean_safeguard_passed"], same=bool(primary == decision["primary_passed"] and clean == decision["clean_safeguard_passed"]))
out["passed"] = bool(mismatch == 0 and out["baseline_rows_against_committed_p27a"]["mismatches"] == 0 and out["baseline_rows_against_committed_p27a"]["rows"] == out["baseline_rows_against_committed_p27a"]["expected"]
                     and out["recall_by_arm_matches"] and out["decision"]["same"] and all(a["estimate_matches"] and a["interval_within_0_05_points"] for a in agree.values()))
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
