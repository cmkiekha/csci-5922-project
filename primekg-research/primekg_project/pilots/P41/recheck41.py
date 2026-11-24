"""Review check for P41, by Claude: recompute its contrasts from the per-pathway table and draw one figure.

    python recheck41.py

Reads received/results/pathway_metrics.csv.gz and contrasts.csv. Writes results_check/recheck.json and figures/.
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
BLUE, SURFACE, INK, INK2, GRID, AXIS = "#2a78d6", "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"


def interval(d: pd.Series, groups: pd.Series) -> tuple[float, float, float]:
    """Paired difference with a 95% interval from 5,000 resamples of overlap groups."""
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return float(d.mean()), *map(float, np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))


table = pd.read_csv(P / "received/results/pathway_metrics.csv.gz")
published = pd.read_csv(P / "received/results/contrasts.csv")
wide = table.pivot_table(index=["method", "condition", "path", "group"], columns="arm", values=["pair", "mrr", "top1"])
checked, largest = 0, 0.0
for row in published.itertuples():
    if row.ref == "chance":
        continue
    part = wide.loc[(row.method, row.condition)].reset_index()
    values = interval(part[row.endpoint][row.arm] - part[row.endpoint][row.ref], part["group"])
    largest = max(largest, *(abs(a - b) for a, b in zip(values, (row.delta, row.low, row.high))))
    checked += 1
ridge = {c: wide.loc[("ridge", c)].reset_index() for c in ("hard", "clean")}
arms = ["moving", "random", "fixed_shuffled", "clue_pca24", "fixed_noedges", "fixed", "fixed_plus_mean"]
found = dict(pathways=int(table.path.nunique()), groups=int(table.group.nunique()), published_contrasts_recomputed=checked,
             largest_difference_from_published=largest)
for c, part in ridge.items():
    found[c] = dict(pair_accuracy={a: round(float(part["pair"][a].mean()), 2) for a in arms + ["mean64", "moving_shuffled"]},
                    first_place_of_many={a: round(float(part["top1"][a].mean()), 2) for a in arms + ["mean64"]},
                    against_plain_average={a: [round(v, 2) for v in interval(part["pair"][a] - part["pair"]["mean64"], part["group"])] for a in arms},
                    moving_minus_untrained=[round(v, 2) for v in interval(part["pair"]["moving"] - part["pair"]["random"], part["group"])],
                    wrong_pairs_minus_untrained=[round(v, 2) for v in interval(part["pair"]["fixed_shuffled"] - part["pair"]["random"], part["group"])])
(P / "results_check").mkdir(exist_ok=True)
(P / "results_check/recheck.json").write_text(json.dumps(found, indent=2) + "\n")
print(json.dumps(found, indent=1))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
minus = lambda v: f"{v:+.1f}".replace("-", "−")  # noqa: E731
rows = [("Fixed-target network plus the plain average", "fixed_plus_mean"), ("Fixed-target network", "fixed"),
        ("Fixed-target network, links among inputs removed", "fixed_noedges"), ("Plain average squeezed to 24 numbers", "clue_pca24"),
        ("Fixed-target network trained on wrong pairings", "fixed_shuffled"), ("Untrained network", "random"),
        ("Moving-target network (P40 recipe)", "moving")]
fig, ax = plt.subplots(figsize=(9.6, 3.9), facecolor=SURFACE)
ax.set_facecolor(SURFACE)
ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
for i, (label, arm) in enumerate(rows):
    est, low, high = found["hard"]["against_plain_average"][arm]
    y = len(rows) - 1 - i
    ax.plot([low, high], [y, y], color=BLUE, linewidth=2, solid_capstyle="round", zorder=2)
    ax.scatter([est], [y], s=62, color=BLUE, edgecolor=SURFACE, linewidth=1.5, zorder=3)
    ax.text(5.2, y, f"{minus(est)}  [{minus(low)}, {minus(high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
ax.axvline(0, color=INK, linewidth=1, zorder=1)
ax.set_xlim(-27, 15)
ax.set_xticks([-25, -20, -15, -10, -5, 0])
ax.set_ylim(-0.6, len(rows) - 0.4)
ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
ax.set_xlabel("Pair accuracy against the plain average of the inputs' descriptions, 79.2% (points)", color=INK2)
fig.subplots_adjust(top=0.78, left=0.385, right=0.985, bottom=0.15)
fig.text(0.012, 0.97, "P41: no trained network beat a plain average of the inputs", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.90, "Choosing the true hidden set over a decoy, one input wrong. One fold: 210 pathways in 87 groups, three seeds. 95% intervals.",
         fontsize=8.6, color=INK2, va="top", ha="left")
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures/fig1_against_plain_average.png", dpi=200)
fig.savefig(P / "figures/fig1_against_plain_average.svg")
