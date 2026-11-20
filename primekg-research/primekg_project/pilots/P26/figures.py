"""Figure for the P26 results note. Reads only the saved result tables.  Usage: python figures.py"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
R, F = P / "results", P / "figures"
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE, ORANGE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
s = pd.read_csv(R / "summary.csv").set_index("arm").recall * 100
c = pd.read_csv(R / "contrasts.csv").set_index(["left", "right"])
rows = [("No graph network", None, "rules_only"), ("ULTRA (older network)", "ultra_alone", "ultra_rules"), ("MOTIF", "motif_alone", "motif_rules")]
fig, ax = plt.subplots(figsize=(8.2, 3.9))
for i, (name, alone, fused) in enumerate(rows):
    y = len(rows) - 1 - i
    if alone:
        ax.plot([s[alone], s[fused]], [y, y], color=AXIS, linewidth=2, zorder=2)
        ax.plot([s[alone]], [y], marker="o", markersize=9, color=BLUE, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
        ax.text(s[alone] - 0.14, y + 0.24, f"{s[alone]:.1f}%", ha="right", va="center", fontsize=9, color=INK)
    ax.plot([s[fused]], [y], marker="D", markersize=8, color=ORANGE, markeredgecolor=SURFACE, markeredgewidth=2, linestyle="none", zorder=4)
    ax.text(s[fused] + 0.14, y + 0.24, f"{s[fused]:.1f}%", ha="left", va="center", fontsize=9, color=INK)
p = c.loc[("motif_rules", "rules_only")]
ax.annotate("", xy=(s["motif_rules"], 0.55), xytext=(s["rules_only"], 0.55), arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=1))
ax.plot([s["rules_only"], s["rules_only"]], [0.55, 2], color=GRID, linewidth=1, zorder=1)
ax.plot([s["motif_rules"], s["motif_rules"]], [0, 0.55], color=GRID, linewidth=1, zorder=1)
ax.text((s["rules_only"] + s["motif_rules"]) / 2, 0.68, f"what MOTIF adds to learned rules: +{100 * p.difference:.1f} points [{100 * p.low:.1f}, {100 * p.high:.1f}]", ha="center", va="bottom", fontsize=9, color=INK2)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
ax.set_ylim(-0.5, 2.55)
ax.set_xlim(38.6, 46.6)
ax.set_xlabel("Recall@20 on training pathways, scored out of fold (%)", color=INK2, fontsize=9.5)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
ax.tick_params(length=0)
ax.tick_params(axis="x", colors=MUTED, labelsize=9)
ax.tick_params(axis="y", colors=INK2, labelsize=10)
ax.xaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.plot([], [], marker="o", color=BLUE, markersize=8, linestyle="none", label="The network's own score")
ax.plot([], [], marker="D", color=ORANGE, markersize=7, linestyle="none", label="With the two rules, through a learned combiner")
fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.86), ncols=2, frameon=False, fontsize=9, labelcolor=INK2, columnspacing=2.0, handletextpad=0.4)
fig.text(0.02, 0.965, "A graph network is worth about six points; which network matters far less", fontsize=13, fontweight="bold", color=INK, va="top", ha="left")
fig.subplots_adjust(top=0.76, left=0.21, right=0.975, bottom=0.15)
F.mkdir(exist_ok=True)
fig.savefig(F / "fig1_what_the_network_adds.png", dpi=220)
fig.savefig(F / "fig1_what_the_network_adds.svg")
print("figure written")
