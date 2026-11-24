"""Figure for the P26 amendment 1 results note. Reads only the saved result tables.  Usage: python figures_strict.py"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
R, F = P / "results_strict", P / "figures"
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
TITLE = "Every system loses about a point under the strict test; the network's lead holds"
s = pd.read_csv(R / "summary.csv").set_index("arm") * 100
c = pd.read_csv(R / "contrasts.csv").set_index(["left", "right"])
rows = [("Learned rules alone", "rules_only"), ("ULTRA alone", "ultra_alone"), ("MOTIF alone", "motif_alone"), ("ULTRA + rules", "ultra_rules"), ("MOTIF + rules", "motif_rules")]
fig, ax = plt.subplots(figsize=(8.2, 4.5))
for i, (name, arm) in enumerate(rows):
    y = len(rows) - 1 - i
    strict, lenient = s.loc[arm, "recall"], s.loc[arm, "recall_lenient"]
    ax.plot([strict, lenient], [y, y], color=AXIS, linewidth=2, zorder=2)
    ax.plot([lenient], [y], marker="o", markersize=8.5, markerfacecolor=SURFACE, markeredgecolor=MUTED, markeredgewidth=1.8, linestyle="none", zorder=3)
    ax.plot([strict], [y], marker="o", markersize=9.5, color=BLUE, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
    ax.text(strict - 0.16, y + 0.27, f"{strict:.1f}%", ha="right", va="center", fontsize=9, color=INK)
    ax.text(lenient + 0.16, y + 0.27, f"{lenient:.1f}%", ha="left", va="center", fontsize=9, color=MUTED)
p = c.loc[("motif_rules", "rules_only")]
lo, hi = s.loc["rules_only", "recall"], s.loc["motif_rules", "recall"]
ax.annotate("", xy=(hi, -0.62), xytext=(lo, -0.62), arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=1))
ax.plot([lo, lo], [-0.62, 4], color=GRID, linewidth=1, zorder=1)
ax.plot([hi, hi], [-0.62, 0], color=GRID, linewidth=1, zorder=1)
ax.text((lo + hi) / 2, -0.52, f"what MOTIF adds to learned rules under the strict policy: +{100 * p.difference:.1f} points [{100 * p.low:.1f}, {100 * p.high:.1f}]", ha="center", va="bottom", fontsize=9, color=INK2)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
ax.set_ylim(-0.95, 4.6)
ax.set_xlim(min(s.recall.min(), lo) - 1.0, s.recall_lenient.max() + 1.0)
ax.set_xlabel("Recall@20 on training pathways, scored out of fold (%)", color=INK2, fontsize=9.5)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
ax.tick_params(length=0)
ax.tick_params(axis="x", colors=MUTED, labelsize=9)
ax.tick_params(axis="y", colors=INK2, labelsize=10)
ax.xaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.plot([], [], marker="o", color=BLUE, markersize=8, linestyle="none", label="Strict: held-out memberships deleted before anything is computed")
ax.plot([], [], marker="o", markerfacecolor=SURFACE, markeredgecolor=MUTED, markeredgewidth=1.8, markersize=7.5, linestyle="none", label="As first run: held-out memberships still in the background")
fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.9), ncols=1, frameon=False, fontsize=9, labelcolor=INK2, handletextpad=0.4)
title = fig.text(0.02, 0.972, TITLE, fontsize=11.8, fontweight="bold", color=INK, va="top", ha="left")
fig.canvas.draw()
assert title.get_window_extent().x1 < fig.bbox.x1 * 0.99, "title runs past the right edge"
fig.subplots_adjust(top=0.74, left=0.2, right=0.975, bottom=0.13)
F.mkdir(exist_ok=True)
fig.savefig(F / "fig2_strict_evidence_policy.png", dpi=220)
fig.savefig(F / "fig2_strict_evidence_policy.svg")
print("figure written")
