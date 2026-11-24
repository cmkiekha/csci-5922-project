"""Figures for the P37 review, drawn by Claude from the delivered tables.  Usage: python figures37.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, MUTED, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
c = pd.read_csv(P / "received" / "results" / "contrasts.csv")
c = c[c.metric == "recall"].set_index(["condition", "left", "right"])
d = pd.read_csv(P / "received" / "results" / "turnover_decomposition.csv", index_col=0).points
(P / "figures").mkdir(exist_ok=True)
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731


def style(ax):
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


rows = [("Learned retriever, set version", "set", BLUE), ("Learned retriever, additive version", "additive", ORANGE), ("Learned retriever, protected version", "protected", INK2), ("Co-occurrence retriever, not learned", "cooccurrence", MUTED)]
fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.3), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    style(ax)
    for i, (label, arm, color) in enumerate(rows):
        r, y = c.loc[(kind, arm, "current")], len(rows) - 1 - i
        ax.plot([r.low, r.high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([r.estimate], [y], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(0.55, y, f"{minus(r.estimate)}  [{minus(r.low)}, {minus(r.high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-3.8, 3.9)
    ax.set_xticks([-3, -2, -1, 0])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
    ax.set_xlabel("Change in Recall@20 against the rule list (points)", color=INK2)
fig.subplots_adjust(top=0.74, left=0.265, right=0.985, bottom=0.16, wspace=0.07)
fig.text(0.012, 0.97, "P37: no retriever that searches all proteins beat the current rule list", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.89, "One fold: 132 pathways in 88 groups, three seeds. Every list has 256 candidates and is ordered by the same frozen ranker. 95% intervals.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig1_retrievers_against_rule_list.png", dpi=200)
fig.savefig(P / "figures" / "fig1_retrievers_against_rule_list.svg")

parts = [("Hits from proteins newly on the list", d["new_from_outside"], BLUE), ("Hits lost with proteins dropped from the list", -d["removed_old_hits"], ORANGE),
         ("Change among proteins that stayed on the list", d["retained_net"], ORANGE), ("Total change in Recall@20", d["new_from_outside"] - d["removed_old_hits"] + d["retained_net"], INK)]
fig, ax = plt.subplots(figsize=(9.4, 3.0), facecolor=SURFACE)
style(ax)
for i, (label, value, color) in enumerate(parts):
    y = len(parts) - 1 - i
    ax.barh(y, value, height=0.5, color=color, zorder=3)
    ax.text(value + (0.03 if value >= 0 else -0.03), y, minus(value), va="center", ha="left" if value >= 0 else "right", fontsize=9.2, color=INK)
ax.axvline(0, color=INK, linewidth=1, zorder=4)
ax.set_yticks(range(len(parts))[::-1], [p[0] for p in parts])
ax.set_xlim(-0.95, 0.6)
ax.set_xlabel("Points of Recall@20", color=INK2)
fig.subplots_adjust(top=0.74, left=0.43, right=0.975, bottom=0.2)
fig.text(0.012, 0.97, "P37: the loss comes from proteins that stayed on the list", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.885, "Learned set retriever against the rule list, one input wrong. A changed list changes how the frozen ranker orders the proteins that remain.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig2_where_the_loss_comes_from.png", dpi=200)
fig.savefig(P / "figures" / "fig2_where_the_loss_comes_from.svg")
print("figures written")
