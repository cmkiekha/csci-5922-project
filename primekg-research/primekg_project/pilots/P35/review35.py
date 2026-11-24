"""Review check for P35, by Claude: recompute its contrasts from the per-pathway table and draw one figure.

    python review35.py

Reads results/per_pathway.csv and results/contrasts.csv. Writes results_check/recheck.json and figures/.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
PAIRS = [("separate_paired", "separate_ordinary"), ("nongraph_paired", "nongraph_ordinary"),
         ("separate_ordinary", "base_frozen"), ("separate_paired", "base_frozen"),
         ("nongraph_ordinary", "base_frozen"), ("nongraph_paired", "base_frozen"),
         ("separate_ordinary", "nongraph_ordinary")]


def interval(d: pd.Series, groups: pd.Series) -> tuple[float, float, float]:
    """Paired difference with a 95% interval from 5,000 resamples of overlap groups."""
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return float(d.mean()), *map(float, np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))


table = pd.read_csv(P / "results/per_pathway.csv")
published = pd.read_csv(P / "results/contrasts.csv").query("passes == 'mean'").set_index(["condition", "left", "right"])
found, largest_gap = {}, 0.0
for condition, part in table.groupby("condition"):
    part = part.reset_index(drop=True)
    found[condition] = dict(pathways=int(part.path.nunique()), groups=int(part.group.nunique()),
                            levels={c: round(float(part[c].mean()), 3) for c in part.columns[3:]}, contrasts={})
    for left, right in PAIRS:
        values = interval(part[left] - part[right], part.group)
        found[condition]["contrasts"][f"{left} minus {right}"] = [round(v, 3) for v in values]
        if (condition, left, right) in published.index:
            row = published.loc[(condition, left, right)]
            largest_gap = max(largest_gap, *(abs(a - b) for a, b in zip(values, (row.estimate, row.low, row.high))))
found["largest_difference_from_published_contrasts"] = largest_gap

six = pd.read_csv(P / "results/six_view/ordinary_predictions.csv.gz")
wide = six.assign(recall=100 * six.hits / six.den).groupby(["condition", "path", "group", "readout"]).recall.mean().unstack("readout")
for condition in ("hard", "clean"):
    part = wide.loc[condition].reset_index()
    found[condition]["six_view"] = dict(levels={c: round(float(part[c].mean()), 3) for c in ("full", "uniform", "learned")},
                                        learned_minus_full=[round(v, 3) for v in interval(part.learned - part.full, part.group)],
                                        queries_where_learned_and_uniform_hits_differ=int((six[(six.condition == condition) & (six.readout == "learned")].hits.to_numpy()
                                                                                           != six[(six.condition == condition) & (six.readout == "uniform")].hits.to_numpy()).sum()))
omitted = pd.read_csv(P / "results/omission/predictions.csv.gz")
found["missing_inputs"] = {f"{clues} supplied": {readout: dict(recall=round(float(part.recall.mean()), 2), removed_recovered=int(part.omitted_hits.sum()),
                                                               removed=int(part.deliberately_omitted.sum()))
                                                 for readout, part in rows.groupby("readout")} for clues, rows in omitted.groupby("clues")}
(P / "results_check").mkdir(exist_ok=True)
(P / "results_check/recheck.json").write_text(json.dumps(found, indent=2) + "\n")
print(json.dumps(found, indent=1))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731
rows = [("Graph correction, ordinary training", "separate_ordinary", BLUE, True),
        ("Graph correction, paired training", "separate_paired", BLUE, False),
        ("Correction without graph steps, ordinary training", "nongraph_ordinary", ORANGE, True),
        ("Correction without graph steps, paired training", "nongraph_paired", ORANGE, False)]
fig, axes = plt.subplots(1, 2, figsize=(10.6, 3.2), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    for i, (label, arm, color, filled) in enumerate(rows):
        est, low, high = found[kind]["contrasts"][f"{arm} minus base_frozen"]
        y = len(rows) - 1 - i
        ax.plot([low, high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([est], [y], s=62, color=color if filled else SURFACE, edgecolor=color, linewidth=1.8, zorder=3)
        ax.text(0.75, y, f"{minus(est)}  [{minus(low)}, {minus(high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-3.0, 3.9)
    ax.set_xticks([-2, -1, 0])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
fig.subplots_adjust(top=0.72, left=0.335, right=0.985, bottom=0.19, wspace=0.07)
fig.text(0.66, 0.035, "Change in Recall@20 against the frozen reference (points)", color=INK2, ha="center", va="bottom")
fig.text(0.012, 0.97, "P35: no correction beat the frozen reference; the one without graph steps lost recall", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.885, "One fold: 132 pathways in 88 groups; corrections trained on half of the fold (48 or 84 pathways). Three seeds, three training lengths. 95% intervals.",
         fontsize=8.6, color=INK2, va="top", ha="left")
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures/fig1_corrections_against_reference.png", dpi=200)
fig.savefig(P / "figures/fig1_corrections_against_reference.svg")
