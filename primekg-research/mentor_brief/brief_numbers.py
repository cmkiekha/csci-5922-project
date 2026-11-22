"""Derive every number quoted in the brief from the result tables in tables/.

Prints one line per number with the table and row it comes from, and writes numbers.tex, which PrimeKG_Findings_Brief.tex
reads, so the text cannot drift from the tables. Inside the repository it also confirms that each file in
tables/ is an exact copy of the experiment's own result file.

Needs only Python with pandas.  Usage: python brief_numbers.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TABLES = HERE / "tables"
PILOTS = HERE.parent / "primekg_project" / "pilots"
SOURCES = {"p26_strict_summary.csv": "P26/results_strict/summary.csv", "p26_strict_contrasts.csv": "P26/results_strict/contrasts.csv",
           "p26_strict_decision.json": "P26/results_strict/decision.json", "p27a_summary.csv": "P27a/results/summary.csv",
           "p27a_contrasts.csv": "P27a/results/contrasts.csv", "p27a_addendum1_contrasts.csv": "P27a/results/addendum1_contrasts.csv",
           "p27b_summary.csv": "P27b/results/summary.csv", "p27b_contrasts.csv": "P27b/results/contrasts.csv"}

# (macro, table, arm, input): Recall@20 in percent
RECALLS = [("recallRules", "p26_strict_summary.csv", "rules_only", None), ("recallNetwork", "p26_strict_summary.csv", "motif_alone", None),
           ("recallBaseline", "p27a_summary.csv", "baseline", "hard"), ("recallEvidence", "p27a_summary.csv", "evidence_by_clue", "hard"),
           ("recallBaselineClean", "p27a_summary.csv", "baseline", "clean"), ("recallEvidenceClean", "p27a_summary.csv", "evidence_by_clue", "clean"),
           ("recallJointNone", "p27b_summary.csv", "joint_none", "hard"), ("recallJointLate", "p27b_summary.csv", "joint_late", "hard"),
           ("recallJointInside", "p27b_summary.csv", "joint_inside", "hard"), ("recallJointScrambled", "p27b_summary.csv", "joint_scrambled", "hard")]

# (macro, table, left, right, input, flipped): paired difference left minus right, in points, with its 95% interval
CONTRASTS = [("gainNetworkOverRules", "p26_strict_contrasts.csv", "motif_rules", "rules_only", None, False),
             ("gainRulesOverNetwork", "p26_strict_contrasts.csv", "motif_rules", "motif_alone", None, False),
             ("gainNetworkAlone", "p26_strict_contrasts.csv", "rules_only", "motif_alone", None, True),
             ("gainMotifOverUltra", "p26_strict_contrasts.csv", "motif_rules", "ultra_rules", None, False),
             ("gainEvidence", "p27a_contrasts.csv", "evidence_by_clue", "baseline", "hard", False),
             ("gainEvidenceClean", "p27a_contrasts.csv", "evidence_by_clue", "baseline", "clean", False),
             ("gainScrambled", "p27a_contrasts.csv", "evidence_scrambled", "baseline", "hard", False),
             ("gainSummed", "p27a_contrasts.csv", "evidence_summed", "baseline", "hard", False),
             ("gainByClueOverSummed", "p27a_contrasts.csv", "evidence_by_clue", "evidence_summed", "hard", False),
             ("gainMolecular", "p27a_addendum1_contrasts.csv", "evidence_molecular", "baseline", "hard", False),
             ("gainPathway", "p27a_addendum1_contrasts.csv", "evidence_pathway", "baseline", "hard", False),
             ("gainUntyped", "p27a_addendum1_contrasts.csv", "evidence_untyped", "baseline", "hard", False),
             ("gainFullOverMolecular", "p27a_addendum1_contrasts.csv", "evidence_by_clue", "evidence_molecular", "hard", False),
             ("gainFullOverUntyped", "p27a_addendum1_contrasts.csv", "evidence_by_clue", "evidence_untyped", "hard", False),
             ("insideMinusLate", "p27b_contrasts.csv", "joint_inside", "joint_late", "hard", False),
             ("insideMinusLateClean", "p27b_contrasts.csv", "joint_inside", "joint_late", "clean", False),
             ("insideMinusScrambled", "p27b_contrasts.csv", "joint_inside", "joint_scrambled", "hard", False),
             ("lateMinusNone", "p27b_contrasts.csv", "joint_late", "joint_none", "hard", False),
             ("insideMinusNone", "p27b_contrasts.csv", "joint_inside", "joint_none", "hard", False),
             ("jointLateMinusFrozen", "p27b_contrasts.csv", "joint_late", "evidence_by_clue", "hard", False),
             ("jointInsideMinusFrozen", "p27b_contrasts.csv", "joint_inside", "evidence_by_clue", "hard", False)]


def signed(x: float, force: bool) -> str:
    return ("-" if x < 0 else "+" if force else "") + f"{abs(x):.2f}"


def recall(table: str, arm: str, kind: str | None) -> float:
    t = pd.read_csv(TABLES / table)
    row = t[(t.arm == arm) & ((t.input == kind) if kind else True)]
    assert len(row) == 1, (table, arm, kind)
    return 100 * float(row.recall.iloc[0])


def contrast(table: str, left: str, right: str, kind: str | None, flipped: bool) -> tuple[float, float, float]:
    t = pd.read_csv(TABLES / table)
    row = t[(t.left == left) & (t.right == right) & ((t.input == kind) if kind else True)]
    assert len(row) == 1, (table, left, right, kind)
    d, lo, hi = (100 * float(row[k].iloc[0]) for k in ("difference", "low", "high"))
    return (-d, -hi, -lo) if flipped else (d, lo, hi)


def as_text(d: float, lo: float, hi: float) -> str:
    spans_zero = lo < 0 < hi
    return f"{signed(d, True)} [{signed(lo, spans_zero)}, {signed(hi, spans_zero)}]"


if PILOTS.exists():
    for copy, source in SOURCES.items():
        assert (TABLES / copy).read_bytes() == (PILOTS / source).read_bytes(), f"{copy} differs from {source}"
    print(f"All {len(SOURCES)} files in tables/ are exact copies of the experiments' result files.\n")

lines, macros = [], {}
for macro, table, arm, kind in RECALLS:
    macros[macro] = f"{recall(table, arm, kind):.2f}"
    lines.append((macros[macro] + "%", f"Recall@20 of {arm}" + (f", {kind} input" if kind else ""), SOURCES[table]))
for macro, table, left, right, kind, flipped in CONTRASTS:
    d, lo, hi = contrast(table, left, right, kind, flipped)
    macros[macro] = as_text(d, lo, hi)
    macros[macro + "Est"] = signed(d, True)
    name = f"{right} minus {left}" if flipped else f"{left} minus {right}"
    lines.append((macros[macro], name + (f", {kind} input" if kind else ""), SOURCES[table]))
lists = json.loads((TABLES / "p26_strict_decision.json").read_text())["candidate_list"]
macros["ceiling"], macros["coverage"] = f"{100 * lists['ceiling_strict']:.2f}", f"{100 * lists['coverage_strict']:.2f}"
lines += [(macros["ceiling"] + "%", "best Recall@20 any reordering of the candidate lists could reach", SOURCES["p26_strict_decision.json"]),
          (macros["coverage"] + "%", "share of hidden members that are on the candidate list", SOURCES["p26_strict_decision.json"])]
headroom = float(macros["ceiling"]) - float(macros["recallBaseline"])
macros["headroom"] = f"{headroom:.2f}"
macros["headroomShare"] = f"{100 * (float(macros['recallEvidence']) - float(macros['recallBaseline'])) / headroom:.0f}"
lines.append((macros["headroomShare"] + "%", f"share of the {macros['headroom']}-point gap between network + rules and the ceiling closed by path evidence", "computed from the rows above"))

for value, what, source in lines:
    print(f"{value:>22}  {what}  <-  {source}")
tex = "".join(f"\\newcommand{{\\{m}}}{{{v.replace('-', chr(92) + 'textminus{}')}}}\n" for m, v in macros.items())
(HERE / "numbers.tex").write_text("% Written by brief_numbers.py from tables/. Do not edit by hand.\n" + tex)
print(f"\n{len(lines)} numbers derived; numbers.tex written.")
