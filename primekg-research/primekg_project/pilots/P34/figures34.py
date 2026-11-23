"""Figures for the P34 note. Reads results/*.csv and results/*.json.  Usage: python figures34.py "<title 1>" "<title 2>" """
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, MUTED, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
c = pd.read_csv(P / "results" / "contrasts.csv").set_index(["condition", "left", "right"])
levels = pd.read_csv(P / "results" / "summary.csv").set_index(["condition", "arm"])
(P / "figures").mkdir(exist_ok=True)
title1 = sys.argv[1] if len(sys.argv) > 1 else "P34: a trained graph correction on the 256-candidate list"
title2 = sys.argv[2] if len(sys.argv) > 2 else "P34: the current system on three kinds of input"


def style(ax, grid="x"):
    ax.set_facecolor(SURFACE)
    ax.grid(axis=grid, color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


INPUT = dict(hard="one input wrong", clean="all inputs genuine", near="graph-near substitute")
rows = [("Separate minus merged, one input wrong", "hard", "separate", "merged", INK)]
for arm, label, color in (("separate", "Five separate signals", BLUE), ("merged", "One merged signal", ORANGE), ("nongraph", "No graph, same size", MUTED)):
    rows += [(f"{label}, {INPUT[k]}", k, arm, "base", color) for k in ("hard", "clean", "near")]
fig, ax = plt.subplots(figsize=(9.6, 5.0), facecolor=SURFACE)
style(ax)
for i, (label, kind, left, right, color) in enumerate(rows):
    r, y = c.loc[(kind, left, right)], len(rows) - 1 - i - (0.5 if i else 0)
    ax.plot([r.low, r.high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
    ax.scatter([r.estimate], [y], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
    ax.text(0.86, y, f"{r.estimate:+.2f}  [{r.low:+.2f}, {r.high:+.2f}]".replace("-", "−"), va="center", ha="left", fontsize=8.6, color=INK2)
ax.set_yticks([len(rows) - 1 - i - (0.5 if i else 0) for i in range(len(rows))], [r[0] for r in rows])
ax.axvline(0, color=INK, linewidth=1, zorder=1)
ax.axvline(-0.5, color=INK, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
ax.set_xlim(-0.8, 1.5)
ax.set_ylim(-1.0, len(rows) - 0.4)
ax.text(-0.5, len(rows) - 0.45, "clean-input limit", fontsize=8.2, color=INK2, ha="center", va="bottom")
ax.set_xlabel("Change in Recall@20 (points), 95% interval. First row: against the merged network. Other rows: against the current system.", color=INK2, fontsize=8.8)
fig.subplots_adjust(top=0.84, left=0.33, right=0.985, bottom=0.11)
fig.text(0.012, 0.975, title1, fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.925, "746 training pathways, out of fold, strict rule, 256 candidates. The current system is frozen; only the correction is trained.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig1_declared_comparisons.png", dpi=200)
fig.savefig(P / "figures" / "fig1_declared_comparisons.svg")

fig, ax = plt.subplots(figsize=(6.6, 3.5), facecolor=SURFACE)
style(ax, "y")
names = [("clean", "All five genuine"), ("hard", "One random substitute"), ("near", "One graph-near substitute")]
values = [levels.loc[(k, "base")].estimate for k, _ in names]
ax.bar(range(3), values, width=0.52, color=[MUTED, BLUE, ORANGE], zorder=3)
for i, v in enumerate(values):
    ax.text(i, v + 0.5, f"{v:.2f}%", ha="center", va="bottom", fontsize=9.5, color=INK)
ax.set_xticks(range(3), [n for _, n in names])
ax.set_ylim(0, 60)
ax.set_ylabel("Recall@20 of the current system (%)", color=INK2)
fig.subplots_adjust(top=0.78, left=0.12, right=0.985, bottom=0.12)
fig.text(0.012, 0.975, title2, fontsize=11.5, fontweight="bold", va="top", ha="left")
near = json.load(open(P / "results" / "near_detection.json")) if (P / "results" / "near_detection.json").exists() else None
fig.text(0.012, 0.9, "The four genuine inputs are the same in the last two bars; only the substitute differs.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig2_three_inputs.png", dpi=200)
fig.savefig(P / "figures" / "fig2_three_inputs.svg")
print("figures written")
