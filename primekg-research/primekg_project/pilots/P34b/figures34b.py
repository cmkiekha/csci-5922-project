"""Figures for the P34b note. Reads results/*.csv.  Usage: python figures34b.py "<title 1>" "<title 2>" "<title 3>" """
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, MUTED, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2})
levels = pd.read_csv(P / "results" / "summary.csv").set_index(["condition", "arm", "passes"])
matched = pd.read_csv(P / "results" / "contrasts_matched.csv")
grid = pd.read_csv(P / "results" / "grid_separate_minus_merged_hard.csv")
(P / "figures").mkdir(exist_ok=True)
titles = sys.argv[1:] + ["P34b: recall by training length", "P34b: separate minus merged at matched training", "P34b: every combination of training lengths"][len(sys.argv) - 1:]
PASSES = (5, 10, 15)
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731


def style(ax, grid_axis="y"):
    ax.set_facecolor(SURFACE)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


# Figure 1: Recall@20 on the test folds after 5, 10 and 15 passes, hard and clean input
fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.9), facecolor=SURFACE)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    style(ax)
    base = levels.loc[(kind, "base", PASSES[0])].estimate
    ax.axhline(base, color=INK2, linewidth=1.2, linestyle=(0, (4, 3)), zorder=2)
    ax.text(17.5, base, "current system", va="bottom", ha="right", fontsize=8.4, color=INK2)
    for arm, color, label in (("separate", BLUE, "five separate signals"), ("merged", ORANGE, "one merged signal"), ("nongraph", MUTED, "no graph")):
        y = [levels.loc[(kind, arm, p)].estimate for p in PASSES]
        ax.plot(PASSES, y, color=color, linewidth=2, marker="o", markersize=6.5, markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3, label=label)
    ax.set_xticks(PASSES)
    ax.set_xlim(4, 17.6)
    ax.set_xlabel("Passes through the training queries", color=INK2)
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.1))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.1f"))
    ax.set_ylim(base - 0.2, base + 0.42)
axes[0].set_ylabel("Recall@20 (%)", color=INK2)
axes[0].legend(frameon=False, fontsize=8.6, loc="best")
fig.subplots_adjust(top=0.76, left=0.075, right=0.955, bottom=0.14, wspace=0.26)
fig.text(0.012, 0.975, titles[0], fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.905, "Every model trained identically for 15 passes and scored on the held-out fold after 5, 10 and 15. Note the scale: each panel spans 0.6 points.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig1_recall_by_training_length.png", dpi=200)
fig.savefig(P / "figures" / "fig1_recall_by_training_length.svg")

# Figure 2: separate minus merged at matched training
rows = [("Mean of three lengths (primary)", "mean of 5, 10, 15", INK)] + [(f"After {p} passes", str(p), BLUE) for p in PASSES]
fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.1), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    style(ax, "x")
    m = matched[(matched.condition == kind) & (matched.left == "separate") & (matched.right == "merged")].astype({"passes": str}).set_index("passes")
    for i, (label, key, color) in enumerate(rows):
        r, y = m.loc[key], len(rows) - 1 - i
        ax.plot([r.low, r.high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([r.estimate], [y], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(0.62, y, f"{minus(r.estimate)}  [{minus(r.low)}, {minus(r.high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-0.35, 1.2)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.tick_params(axis="y", labelcolor=INK)
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
    ax.set_xlabel("Separate minus merged, Recall@20 (points)", color=INK2)
fig.subplots_adjust(top=0.72, left=0.245, right=0.985, bottom=0.17, wspace=0.08)
fig.text(0.012, 0.97, titles[1], fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.885, "Same network, same number of weights, same training; the only difference is whether the five inputs' signals are kept apart. 95% intervals.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig2_matched_training.png", dpi=200)
fig.savefig(P / "figures" / "fig2_matched_training.svg")

# Figure 3: every combination of lengths, hard input
fig, ax = plt.subplots(figsize=(7.4, 3.9), facecolor=SURFACE)
ax.set_facecolor(SURFACE)
g = grid.set_index(["separate_passes", "merged_passes"])
top = max(abs(grid.estimate).max(), 0.01)
for i, p in enumerate(PASSES):
    for j, q in enumerate(PASSES):
        r = g.loc[(p, q)]
        shade = min(abs(r.estimate) / top, 1) * 0.55
        ax.add_patch(plt.Rectangle((j, 2 - i), 0.96, 0.96, color=BLUE if r.estimate >= 0 else ORANGE, alpha=0.12 + shade, linewidth=0))
        if (p, q) == (15, 5):
            ax.add_patch(plt.Rectangle((j, 2 - i), 0.96, 0.96, fill=False, edgecolor=INK, linewidth=1.6))
        ax.text(j + 0.48, 2 - i + 0.58, minus(r.estimate), ha="center", va="center", fontsize=11, color=INK, fontweight="bold")
        ax.text(j + 0.48, 2 - i + 0.28, f"[{minus(r.low)}, {minus(r.high)}]", ha="center", va="center", fontsize=8.2, color=INK2)
ax.set_xlim(0, 3)
ax.set_ylim(0, 3)
ax.set_xticks([0.48, 1.48, 2.48], [f"{q} passes" for q in PASSES])
ax.set_yticks([2.48, 1.48, 0.48], [f"{p} passes" for p in PASSES])
ax.tick_params(length=0, labelcolor=INK)
for side in ax.spines.values():
    side.set_visible(False)
ax.set_xlabel("Merged network trained for", color=INK2)
ax.set_ylabel("Separate network trained for", color=INK2)
fig.subplots_adjust(top=0.76, left=0.2, right=0.97, bottom=0.14)
fig.text(0.012, 0.975, titles[2], fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.905, "Separate minus merged, one input wrong, points. Outlined: the pair of lengths P34 used.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig3_all_length_pairs.png", dpi=200)
fig.savefig(P / "figures" / "fig3_all_length_pairs.svg")
print("figures written")
