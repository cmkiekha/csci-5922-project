"""Build the package's recorded strict-rule rows from the tables committed with the original experiments.

P26 amendment 1 (seven arms, hard input), P27a (MOTIF + rules on clean input; the evidence scorer on hard and
clean input) and P31 system B (the evidence scorer on the 256-candidate list). Arms are renamed to the package's.
Usage: python build_recorded_strict_rows.py PILOTS_DIR OUT.csv.gz
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

pilots, out = Path(sys.argv[1]), Path(sys.argv[2])
COLUMNS = ["arm", "seed", "fold", "condition", "path", "group", "draw", "hits", "recall"]
P26 = {"motif_alone": "motif_alone", "ultra_alone": "ultra_alone", "rules_only": "rules_only", "motif_rules": "motif_rules", "ultra_rules": "ultra_rules",
       "loss_pairwise": "motif_rules_linear_pairwise", "loss_pointwise": "motif_rules_linear_pointwise"}

a = pd.read_csv(pilots / "P26" / "results_strict" / "scores.csv.gz")
a = a[a.arm.isin(P26)].assign(arm=lambda t: t.arm.map(P26), condition="hard")
b = pd.read_csv(pilots / "P27a" / "results" / "scores.csv.gz").rename(columns={"input": "condition"})
b = b[((b.arm == "baseline") & (b.condition == "clean")) | (b.arm == "evidence_by_clue")].assign(arm=lambda t: t.arm.map({"baseline": "motif_rules", "evidence_by_clue": "motif_rules_evidence"}))
c = pd.read_csv(pilots / "P31" / "results" / "query_scores.csv.gz").rename(columns={"input": "condition"})
c = c[c.system == "B"].assign(arm="motif_rules_evidence_256")
rows = pd.concat([a[COLUMNS], b[COLUMNS], c[COLUMNS]], ignore_index=True)
assert not rows.duplicated(["arm", "seed", "condition", "path", "draw"]).any()
rows.to_csv(out, index=False)
print(rows.groupby(["condition", "arm"]).agg(rows=("hits", "size"), recall=("recall", lambda v: round(100 * v.groupby(rows.loc[v.index, "path"]).mean().mean(), 2))).to_string())
print(len(rows), "rows written to", out)
