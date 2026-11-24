"""Figure for the P28 results note. Reads only results/contrasts.csv.  Usage: python figures.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
ROWS = [("cited", "Cited records", BLUE), ("weight", "Weight-only records", BLUE), ("matched_cited", "Matched records, other paths", MUTED), ("off_cited", "Matched records, off the paths", MUTED)]
PANELS = [("drop", 1.0, "Fall in the candidate's lead\n(units of the query's score spread)"), ("exit", 100.0, "Candidates leaving the top 20 (%)")]

c = pd.read_csv(P / "results" / "contrasts.csv").fillna("")
c = c[(c.test == "full") & (c.right == "")].set_index(["measure", "k", "left"])
fig, axes = plt.subplots(1, 2, figsize=(9.6, 5.4), sharey=True)
positions, labels, y = {}, [], 0.0
for k in (1, 3, 10):
    for name, label, _ in ROWS:
        positions[(k, name)] = y
        labels.append((y, label))
        y -= 1.0
    y -= 0.9
for ax, (measure, scale, xlabel) in zip(axes, PANELS):
    for (k, name), ypos in positions.items():
        r, color = c.loc[(measure, k, name)], dict((n, col) for n, _, col in ROWS)[name]
        ax.plot([r.low * scale, r.high * scale], [ypos, ypos], color=color, linewidth=2.2, solid_capstyle="round", zorder=3)
        ax.plot([r.estimate * scale], [ypos], marker="o", markersize=8, color=color, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
        ax.text(1.0, ypos, (f"{r.estimate * scale:.2f}" if measure == "drop" else f"{r.estimate * scale:.0f}%").replace("-", "\u2212"), transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9, color=INK)
    ax.axvline(0, color=AXIS, linewidth=1.4, zorder=1)
    lo, hi = ax.get_xlim()
    ax.set_xlim(min(lo, -0.04 * hi), hi * 1.22)
    ax.set_xlabel(xlabel, color=INK2, fontsize=9.5)
    if measure == "exit":
        ax.set_xticks(range(0, 101, 20))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", colors=MUTED, labelsize=9)
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
axes[0].set_yticks([p for p, _ in labels], [t for _, t in labels])
axes[0].tick_params(axis="y", colors=INK, labelsize=9.5)
for k in (1, 3, 10):
    axes[0].text(-0.02, positions[(k, "cited")] + 0.85, f"{k} record{'s' if k > 1 else ''} deleted", transform=axes[0].get_yaxis_transform(), ha="right", va="center", fontsize=9.5, fontweight="bold", color=INK)
axes[0].set_ylim(y + 0.5, 1.4)
title = fig.text(0.015, 0.975, "Deleting the named records undoes a prediction; deleting matched records does not", fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.015, 0.93, "Full rescoring with candidates fixed. Proteins that path evidence promoted into the top 20. Lines are 95% intervals.", fontsize=9, color=INK2, va="top", ha="left")
fig.canvas.draw()
assert title.get_window_extent().x1 < fig.bbox.x1 * 0.99, "title runs past the right edge"
fig.subplots_adjust(top=0.86, left=0.27, right=0.985, bottom=0.14, wspace=0.08)
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures" / "fig1_evidence_deletion.png", dpi=200)
fig.savefig(P / "figures" / "fig1_evidence_deletion.svg")
print("figure written")
