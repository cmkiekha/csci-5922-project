"""Figure for the P27a results note. Reads only the saved result tables.  Usage: python figures.py"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
R, F = P / "results", P / "figures"
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE, ORANGE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
TITLE = "Correctly assigned path evidence adds a point; scrambled evidence adds nothing"
SUBTITLE = "Gain in Recall@20 over MOTIF + rules, same queries and candidate lists. Lines are 95% paired bootstrap intervals."
c = pd.read_csv(R / "contrasts.csv").set_index(["input", "left", "right"]) * 100
rows = [("Path evidence, kept separate\nby supplied protein", "evidence_by_clue"), ("Path evidence, summed over\nsupplied proteins", "evidence_summed"),
        ("Control: evidence assigned\nto the wrong candidates", "evidence_scrambled"), ("Reference: degree and\nannotation counts", "baseline_desc")]
fig, ax = plt.subplots(figsize=(8.2, 4.4))
for i, (name, arm) in enumerate(rows):
    y = len(rows) - 1 - i
    for kind, color, marker, dy in (("hard", BLUE, "o", 0.16), ("clean", ORANGE, "D", -0.16)):
        r = c.loc[(kind, arm, "baseline")]
        ax.plot([r.low, r.high], [y + dy, y + dy], color=color, linewidth=2.2, solid_capstyle="round", zorder=3)
        ax.plot([r.difference], [y + dy], marker=marker, markersize=8.5 if marker == "o" else 7.5, color=color, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
        ax.text(r.high + 0.04, y + dy, f"{r.difference:+.2f}", ha="left", va="center", fontsize=9, color=INK)
ax.axvline(0, color=AXIS, linewidth=1.6, zorder=1)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
ax.set_ylim(-0.6, len(rows) - 0.4)
lo, hi = float(c.low.min()), float(c.high.max())
ax.set_xlim(min(lo, -0.3) - 0.15, hi + 0.45)
ax.set_xlabel("Gain over MOTIF + rules (percentage points)", color=INK2, fontsize=9.5)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
ax.tick_params(length=0)
ax.tick_params(axis="x", colors=MUTED, labelsize=9)
ax.tick_params(axis="y", colors=INK2, labelsize=9.5)
ax.xaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.plot([], [], marker="o", color=BLUE, markersize=8, linewidth=2.2, label="Hard input: four genuine clues and one impostor")
ax.plot([], [], marker="D", color=ORANGE, markersize=7, linewidth=2.2, label="Clean input: five genuine clues")
fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.865), ncols=2, frameon=False, fontsize=9, labelcolor=INK2, columnspacing=2.0, handletextpad=0.5)
title = fig.text(0.02, 0.972, TITLE, fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.02, 0.915, SUBTITLE, fontsize=9, color=INK2, va="top", ha="left")
fig.canvas.draw()
assert title.get_window_extent().x1 < fig.bbox.x1 * 0.99, "title runs past the right edge"
fig.subplots_adjust(top=0.78, left=0.3, right=0.975, bottom=0.13)
F.mkdir(exist_ok=True)
fig.savefig(F / "fig1_path_evidence.png", dpi=220)
fig.savefig(F / "fig1_path_evidence.svg")
print("figure written")
