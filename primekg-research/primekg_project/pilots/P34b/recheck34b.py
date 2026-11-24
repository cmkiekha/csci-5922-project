"""P34b recheck, independent of the analysis code: recompute the primary contrast and the matched-length
contrasts on hard input from results/query_rows.csv.gz.  Usage: python recheck34b.py"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent / "results"
rows = pd.read_csv(HERE / "query_rows.csv.gz")
saved = pd.read_csv(HERE / "contrasts_matched.csv").astype({"passes": str})
hard = rows[(rows.condition == "hard") & rows.arm.isin(["separate", "merged"])]
group = hard.drop_duplicates("path").set_index("path").group


def interval(d: pd.Series) -> tuple:
    g = group.reindex(d.index)
    ids = np.unique(g.to_numpy())
    total, count = np.array([d[g == i].sum() for i in ids]), np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(20261119).integers(len(ids), size=(5000, len(ids)))
    boot = total[pick].sum(1) / count[pick].sum(1)
    return float(d.mean()), float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


out, worst = {}, 0.0
for label, t in [("mean of 5, 10, 15", hard)] + [(str(p), hard[hard.passes == p]) for p in (5, 10, 15)]:
    wide = t.groupby(["path", "arm"]).recall.mean().unstack("arm") * 100
    mine = interval(wide.separate - wide.merged)
    ref = saved[(saved.condition == "hard") & (saved.left == "separate") & (saved.right == "merged") & (saved.passes == label)].iloc[0]
    worst = max(worst, abs(mine[0] - ref.estimate), abs(mine[1] - ref.low), abs(mine[2] - ref.high))
    out[label] = [round(v, 3) for v in mine]
report = dict(separate_minus_merged_hard=out, largest_difference_from_saved_points=round(worst, 4),
              rows=len(rows), pathways=int(rows.path.nunique()), groups=int(rows.group.nunique()),
              rows_per_fitted_arm_input_and_length=sorted(set(int(v) for v in rows[rows.arm != "base"].groupby(["arm", "condition", "passes"]).size())))
json.dump(report, open(HERE / "recheck.json", "w"), indent=1)
print(json.dumps(report))
