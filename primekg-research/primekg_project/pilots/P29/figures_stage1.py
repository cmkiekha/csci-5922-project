"""Figure for the P29 stage-1 results note. Reads only results/stage1/contrasts.csv.  Usage: python figures_stage1.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
ROWS = [("shared", "baseline", "Shared-record network minus current best (primary)"), ("summary", "baseline", "Summary model minus current best"),
        ("shared", "summary", "Shared-record network minus summary model")]

c = pd.read_csv(P / "results" / "stage1" / "contrasts.csv").set_index(["input", "left", "right"])
fig, ax = plt.subplots(figsize=(9.2, 4.3))
y, ticks, lo, hi = 0.0, [], 0.0, 0.0
for kind, heading in (("hard", "Hard input (one supplied protein is not a member)"), ("clean", "Clean input (five recorded members)")):
    ax.text(-0.02, y + 0.15, heading, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9.5, fontweight="bold", color=INK)
    y -= 1.0
    for left, right, label in ROWS:
        r = c.loc[(kind, left, right)]
        d, a, b = 100 * r.difference, 100 * r.low, 100 * r.high
        ax.plot([a, b], [y, y], color=BLUE, linewidth=2.2, solid_capstyle="round", zorder=3)
        ax.plot([d], [y], marker="o", markersize=8, color=BLUE, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
        spans = a < 0 < b
        ax.text(1.0, y, f"{d:+.2f}  [{a:{'+' if spans else ''}.2f}, {b:{'+' if spans else ''}.2f}]".replace("-", "−"), transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9.5, color=INK)
        ticks.append((y, label.replace("(primary)", "(safeguard)") if kind == "clean" else label))
        lo, hi = min(lo, a), max(hi, b)
        y -= 1.0
    y -= 0.5
span = hi - lo
ax.axvline(0, color=MUTED, linewidth=1.3, zorder=2)
ax.set_xlim(lo - 0.08 * span, hi + 0.75 * span)
ax.set_xticks([t for t in ax.get_xticks() if lo - 0.08 * span <= t <= hi + 0.05 * span])
ax.set_yticks([t for t, _ in ticks], [label for _, label in ticks])
ax.set_ylim(y + 0.9, 0.7)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
ax.tick_params(length=0)
ax.tick_params(axis="x", colors=MUTED, labelsize=9)
ax.tick_params(axis="y", colors=INK, labelsize=9.5)
ax.xaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.set_xlabel("Paired difference in Recall@20 (percentage points). Lines are 95% intervals.", color=INK2, fontsize=9.5)
ax.xaxis.set_label_coords(0.3, -0.11)
fig.text(0.015, 0.97, "P29 stage 1: the shared-record network against the current best system", fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.015, 0.915, "746 training pathways, held-out folds, three seeds, reduced training budget (amendment 1). Reserved pathways not read.", fontsize=9, color=INK2, va="top", ha="left")
fig.subplots_adjust(top=0.84, left=0.47, right=0.985, bottom=0.15)
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures" / "fig1_stage1.png", dpi=200)
fig.savefig(P / "figures" / "fig1_stage1.svg")
print("figure written")
