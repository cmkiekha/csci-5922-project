"""Figure for the CAL1 note. Reads results/calibration.csv and results/wider_levels.csv.  Usage: python figures.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, MUTED, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
c = pd.read_csv(P / "results" / "calibration.csv")
c = c[c.method == "percentile"].reset_index(drop=True)
w = pd.read_csv(P / "results" / "wider_levels.csv")
labels = ["Network over learned rules", "Path evidence", "Wider list, hard input", "Wider list, clean input", "Refitted scorer"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
fig, (a, b) = plt.subplots(1, 2, figsize=(9.6, 3.6), facecolor=SURFACE, gridspec_kw=dict(width_ratios=[1.25, 1]))
y = range(len(labels))[::-1]
for ax in (a, b):
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
a.axvline(95, color=INK, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
a.scatter(c.coverage, y, s=62, color=BLUE, edgecolor=SURFACE, linewidth=1.5, zorder=3, label="nominal 95% (used so far)")
a.scatter(w[w.nominal == 98].coverage, y, s=62, color=ORANGE, edgecolor=SURFACE, linewidth=1.5, zorder=3, label="nominal 98%")
for yy, v in zip(y, c.coverage):
    a.text(v - 0.16, yy + 0.24, f"{v:.1f}", ha="center", va="bottom", fontsize=8.5, color=INK2)
a.set_yticks(list(y), labels)
a.set_xlim(91.5, 98.5)
a.set_ylim(-0.6, len(labels) - 0.3)
a.set_xlabel("Intervals that contain the true value (%); target 95", color=INK2)
a.legend(frameon=False, loc="lower left", bbox_to_anchor=(-0.02, 0.99), ncol=2, fontsize=8.5, handletextpad=0.3, columnspacing=1.2)
b.axvline(2.5, color=INK, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
b.scatter(c.lower_end_above_truth, y, s=62, color=BLUE, edgecolor=SURFACE, linewidth=1.5, zorder=3)
for yy, v in zip(y, c.lower_end_above_truth):
    b.text(v, yy + 0.24, f"{v:.1f}", ha="center", va="bottom", fontsize=8.5, color=INK2)
b.set_yticks(list(y), [""] * len(labels))
b.set_xlim(0, 5)
b.set_ylim(-0.6, len(labels) - 0.3)
b.set_xlabel("Lower end above the true value (%); target 2.5", color=INK2)
fig.text(0.012, 0.975, "CAL1: the reported interval is slightly narrow; its lower end behaves as intended", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.905, "Percentile interval from resampling 436 overlap groups. 4,000 pretend studies per comparison; Monte Carlo error about 0.35 points.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.subplots_adjust(top=0.76, left=0.235, right=0.985, bottom=0.16, wspace=0.08)
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures" / "fig1_calibration.png", dpi=200)
fig.savefig(P / "figures" / "fig1_calibration.svg")
print("figure written")
