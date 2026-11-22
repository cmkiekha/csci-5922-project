"""Figure for the P30 results note. Reads only results/summary.csv.  Usage: python figures.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE, ORANGE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})

s = pd.read_csv(P / "results" / "summary.csv")
fig, (left, right) = plt.subplots(1, 2, figsize=(9.8, 4.4), gridspec_kw=dict(width_ratios=[1.15, 1]))

# Left: hidden members on the list, by list size, rule list against the learned retriever (evidence by clue)
for name, label, color, dy in (("rule", "Rule list (today's method)", ORANGE, 9), ("learned_by_clue", "Learned retriever", BLUE, -15)):
    t = s[(s.retriever == name) & (s["size"] != "128")].sort_values("mean_list_size")  # 128 sits on top of today's size; it is in the table
    left.plot(t.mean_list_size, 100 * t.coverage, color=color, linewidth=2, marker="o", markersize=8, markeredgecolor=SURFACE, markeredgewidth=2, zorder=3, label=label)
    for x, y in zip(t.mean_list_size, 100 * t.coverage):
        left.annotate(f"{y:.1f}%", (x, y), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=9, color=INK)
left.set_xscale("log")
sizes = [int(round(s[(s.retriever == "rule") & (s["size"] == "matched")].mean_list_size.iloc[0])), 256, 512]
left.set_xticks(sizes, [str(v) for v in sizes])
left.minorticks_off()
left.set_xlim(sizes[0] * 0.8, sizes[-1] * 1.25)
left.legend(frameon=False, loc="upper left", fontsize=9.5, handlelength=1.6)
left.set_xlabel("Candidates on the list (the first point is today's size)", color=INK2)
left.set_title("Hidden members that reach the candidate list (%)", fontsize=10.5, color=INK, loc="left", pad=10)
left.margins(y=0.25)

# Right: final Recall@20 when the frozen ranker is given each list (clue draw 20)
c = s[s.retriever.str.startswith("stage C")].set_index("retriever")
bars = [("stage C: today", "Today's list", ORANGE), ("stage C: learned_matched", "Learned list, same size", BLUE), ("stage C: rule_256", "Rule list, 256", ORANGE), ("stage C: learned_256", "Learned list, 256", BLUE)]
for i, (key, label, color) in enumerate(bars):
    y = len(bars) - 1 - i - (0.35 if i >= 2 else 0)
    v = 100 * c.loc[key, "final_recall"]
    right.barh(y, v, height=0.6, color=color, zorder=3)
    right.text(v + 0.8, y, f"{v:.1f}%", va="center", ha="left", fontsize=9.5, fontweight="bold", color=INK)
    right.text(-1.0, y, label, va="center", ha="right", fontsize=9.5, color=INK)
right.set_yticks([])
right.set_xlim(0, 62)
right.set_xlabel("Recall@20 (%)", color=INK2)
right.set_title("Final Recall@20, ranker unchanged (%)", fontsize=10.5, color=INK, loc="left", pad=10)
for ax in (left, right):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", colors=MUTED, labelsize=9)
    ax.set_axisbelow(True)
left.tick_params(axis="y", colors=MUTED, labelsize=9)
left.yaxis.grid(True, color=GRID, linewidth=1)
right.xaxis.grid(True, color=GRID, linewidth=1)
fig.text(0.015, 0.975, "P30: a learned retriever against the rule list", fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.015, 0.925, "746 training pathways, held-out folds, strict evidence policy, hard input. Reserved pathways not read.", fontsize=9, color=INK2, va="top", ha="left")
fig.subplots_adjust(top=0.78, left=0.06, right=0.985, bottom=0.14, wspace=0.62)
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures" / "fig1_retrieval.png", dpi=200)
fig.savefig(P / "figures" / "fig1_retrieval.svg")
print("figure written")
