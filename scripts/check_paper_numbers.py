"""Check the manuscript's numbers against the single results record PC-STRICT-V1.

    python scripts/check_paper_numbers.py <package directory> [<manuscript LaTeX directory>]

1. Compares the base system's paired differences in the recorded rows with each pilot's own file (stored copies).
2. With a manuscript directory (main.tex, tables/, figures/), confirms that every recorded number and interval
   appears there as printed.
"""
from __future__ import annotations

import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd

PACKAGE = Path(sys.argv[1])
SOURCES = PACKAGE / "results/paper/PC-STRICT-V1/sources"
record = pd.read_csv(PACKAGE / "results/paper/PC-STRICT-V1/paper_numbers.csv")
rows = pd.read_csv(PACKAGE / "results/recorded/crossval_strict_rows.csv.gz")
failures = 0

# 1. the base system: the recorded rows against the pilots' own contrast files
checks = [("motif_rules", "rules_only", "P26/results_strict/contrasts.csv", dict(left="motif_rules", right="rules_only")),
          ("motif_rules", "motif_alone", "P26/results_strict/contrasts.csv", dict(left="motif_rules", right="motif_alone")),
          ("motif_rules", "ultra_rules", "P26/results_strict/contrasts.csv", dict(left="motif_rules", right="ultra_rules")),
          ("motif_rules_evidence", "motif_rules", "P27a/results/contrasts.csv", dict(input="hard", left="evidence_by_clue", right="baseline")),
          ("motif_rules_evidence_256", "motif_rules_evidence", "P31/results/contrasts.csv", dict(input="hard", left="B", right="A"))]
hard = rows[rows.condition == "hard"].groupby(["arm", "path", "group"]).recall.mean().mul(100).unstack("arm").reset_index()
print("Base system, one input wrong: the recorded rows against each pilot's own file")
for left, right, file, where in checks:
    d, groups = hard[left] - hard[right], hard["group"]
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    low, high = np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975])
    table = pd.read_csv(SOURCES / file.replace("/", "__"))
    for column, value in where.items():
        table = table[table[column].astype(str) == value]
    estimate = "difference" if "difference" in table else "estimate"  # the pilots name this column differently
    other = 100 * table.iloc[0][[estimate, "low", "high"]].astype(float)
    ok = abs(other.iloc[0] - d.mean()) < 0.005
    failures += not ok
    print(f"  {'ok ' if ok else 'BAD'} {left} minus {right}: rows {d.mean():+.2f} [{low:+.2f}, {high:+.2f}] | {file} {other.iloc[0]:+.2f} [{other.iloc[1]:+.2f}, {other.iloc[2]:+.2f}]")

# 2. every recorded number appears in the manuscript as printed
if len(sys.argv) < 3:
    print("\nNo manuscript directory given: the check against the printed numbers was skipped")
    sys.exit(1 if failures else 0)
tex = Path(sys.argv[2])
text = "\n".join(p.read_text() for p in [tex / "main.tex", *sorted((tex / "tables").glob("*.tex")), *sorted((tex / "figures").glob("*.tex"))])


def printed(v: float) -> set[str]:
    forms = set()
    for places in ("0.01", "0.1", "1"):
        forms.add(str(abs(Decimal(repr(float(v))).quantize(Decimal(places), rounding=ROUND_HALF_UP))))
        forms.add(str(abs(Decimal(repr(float(v))).quantize(Decimal(places)))))
    return forms


missing = [r for r in record.itertuples() if not any(form in text for form in printed(r.estimate))]
failures += len(missing)
print(f"\n{len(record) - len(missing)} of {len(record)} recorded numbers found in the manuscript as printed")
for r in missing:
    print(f"  MISSING {r.location} | {r.item} | {r.estimate}")
intervals = record[record.low.notna()]
unprinted = [r for r in intervals.itertuples() if not all(any(form in text for form in printed(end)) for end in (r.low, r.high))]
failures += len(unprinted)
print(f"{len(intervals) - len(unprinted)} of {len(intervals)} recorded intervals found in the manuscript as printed")
for r in unprinted:
    print(f"  MISSING {r.location} | {r.item} | [{r.low}, {r.high}]")
sys.exit(1 if failures else 0)
