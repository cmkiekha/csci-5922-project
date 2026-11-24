"""Review check, by Claude: recompute the pilot's Recall@20 contrasts from its per-pathway table and draw one figure.

    python recheck.py

Reads received/results/per_pathway.csv.gz and contrasts.csv. Writes results_check/recheck.json and figures/.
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
CONFIG = {
    "P38": dict(title="P38: a student taught by a better-informed teacher did not beat the current system",
                note="One fold: 150 pathways in 87 groups, three student seeds. 95% intervals.",
                rows=[("Student taught by the genuine teacher", "genuine"), ("Student taught by labels only", "labels"),
                      ("Student taught by the substitute teacher", "substitute"), ("Pooled list, frozen ranker", "union")]),
    "P39": dict(title="P39: letting the 256 candidates inform one another gained about 0.7 points on one fold",
                note="One fold: 118 pathways in 87 groups, three seeds. 95% intervals.",
                rows=[("Plain: every neighbour counts equally", "disabled"), ("Neighbours weighted once by their rank", "once"),
                      ("Neighbours weighted by their updated rank", "joint"), ("Same model, weights shuffled at test", "shuffled")]),
    "P40": dict(title="P40: pretraining on hidden members did not help; the plain P39 ranker repeated its gain",
                note="One fold: 136 pathways in 87 groups, three seeds. 95% intervals.",
                rows=[("P39 plain, no encoder, 21 passes", "static21"), ("Encoder, ranking only, 15 passes", "ordinary15"),
                      ("Encoder, ranking only, 21 passes", "ordinary21"), ("Encoder pretrained on hidden members", "genuine"),
                      ("Encoder pretrained on swapped sets", "shuffled")]),
}[P.name]


def interval(d: pd.Series, groups: pd.Series) -> list[float]:
    """Paired difference with a 95% interval from 5,000 resamples of overlap groups."""
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return [float(d.mean()), *map(float, np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))]


table = pd.read_csv(P / "received/results/per_pathway.csv.gz")
published = pd.read_csv(P / "received/results/contrasts.csv")
if "metric" in published:
    published = published[published.metric == "recall"]
wide = table.pivot_table(index=["condition", "path", "group"], columns="arm", values="recall")
largest = 0.0
for row in published.itertuples():
    part = wide.loc[row.condition].reset_index()
    largest = max(largest, *(abs(a - b) for a, b in zip(interval(part[row.arm] - part[row.ref], part["group"]), (row.delta, row.low, row.high))))
found = dict(pathways=int(table.path.nunique()), groups=int(table.group.nunique()), published_recall_contrasts_recomputed=len(published),
             largest_difference_from_published=largest)
for condition in sorted(table.condition.unique()):
    part = wide.loc[condition].reset_index()
    found[condition] = dict(recall={a: round(float(part[a].mean()), 2) for a in wide.columns},
                            against_current={a: [round(v, 2) for v in interval(part[a] - part["current"], part["group"])] for a in wide.columns if a != "current"})
(P / "results_check").mkdir(exist_ok=True)
(P / "results_check/recheck.json").write_text(json.dumps(found, indent=2) + "\n")
print(P.name, {k: v for k, v in found.items() if not isinstance(v, dict)}, found["hard"]["against_current"])

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731
rows = CONFIG["rows"]
fig, axes = plt.subplots(1, 2, figsize=(10.8, 1.25 + 0.5 * len(rows)), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    for i, (label, arm) in enumerate(rows):
        est, low, high = found[kind]["against_current"][arm]
        y = len(rows) - 1 - i
        ax.plot([low, high], [y, y], color=BLUE, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([est], [y], s=62, color=BLUE, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(1.75, y, f"{minus(est)}  [{minus(low)}, {minus(high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-2.2, 4.6)
    ax.set_xticks([-2, -1, 0, 1])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
top = 1 - 0.95 / fig.get_figheight()
fig.subplots_adjust(top=top, left=0.30, right=0.985, bottom=0.62 / fig.get_figheight(), wspace=0.07)
fig.text(0.012, 1 - 0.10 / fig.get_figheight(), CONFIG["title"], fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 1 - 0.40 / fig.get_figheight(), CONFIG["note"], fontsize=8.6, color=INK2, va="top", ha="left")
fig.text(0.64, 0.02, "Change in Recall@20 against the current system (points)", color=INK2, ha="center", va="bottom")
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures/fig1_against_current_system.png", dpi=200)
fig.savefig(P / "figures/fig1_against_current_system.svg")
