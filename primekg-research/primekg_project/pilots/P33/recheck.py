"""P33 recheck, written after the analysis and independent of it: recompute the declared contrasts from
results/query_rows.csv.gz with separate code and compare with results/contrasts.csv.  Usage: python recheck.py"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent / "results"
rows = pd.read_csv(HERE / "query_rows.csv.gz")
saved = pd.read_csv(HERE / "contrasts.csv")
worst, out = 0.0, []
for _, c in saved.iterrows():
    g = rows[rows.condition == c.condition]
    value = {arm: g[g.arm == arm].groupby("path").recall.mean() for arm in (c.left, c.right)}
    d = (value[c.left] - value[c.right]) * 100
    group = g.drop_duplicates("path").set_index("path").group.reindex(d.index)
    ids = np.unique(group.to_numpy())
    total = np.array([d[group == i].sum() for i in ids])
    count = np.array([(group == i).sum() for i in ids])
    pick = np.random.default_rng(20261119).integers(len(ids), size=(5000, len(ids)))
    boot = total[pick].sum(1) / count[pick].sum(1)
    mine = (d.mean(), np.quantile(boot, 0.025), np.quantile(boot, 0.975))
    worst = max(worst, abs(mine[0] - c.estimate), abs(mine[1] - c.low), abs(mine[2] - c.high))
    out.append(dict(condition=c.condition, left=c.left, right=c.right, estimate=round(mine[0], 3), low=round(mine[1], 3), high=round(mine[2], 3)))
counts = rows.groupby(["condition", "arm"]).size()
report = dict(contrasts_rechecked=len(out), largest_difference_from_saved_points=round(worst, 4),
              rows_per_arm_and_input=sorted(set(int(v) for v in counts)), pathways=int(rows.path.nunique()), groups=int(rows.group.nunique()))
json.dump(report, open(HERE / "recheck.json", "w"), indent=1)
print(json.dumps(report))
