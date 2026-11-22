"""Figure for the P31 results note. Reads only results/contrasts.csv.  Usage: python figures.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
SURFACE, INK, INK2, MUTED, GRID, AXIS, BLUE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})
ROWS = [("C", "B", "Refitted scorer minus original scorer, both on 256 (primary)"), ("B", "A", "256-candidate list minus today's list, original scorer"),
        ("C", "A", "256 with refitted scorer minus today's system")]

c = pd.read_csv(P / "results" / "contrasts.csv").rename(columns={"estimate": "difference"}).set_index(["input", "left", "right"])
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
        ticks.append((y, label.replace(" (primary)", "") if kind == "clean" else label))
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
fig.text(0.015, 0.97, "P31: a wider candidate list, with and without a refitted final scorer", fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.015, 0.915, "746 training pathways, held-out folds, four clue draws, three seeds. Network weights unchanged. Reserved pathways not read.", fontsize=9, color=INK2, va="top", ha="left")
fig.subplots_adjust(top=0.84, left=0.5, right=0.985, bottom=0.15)
(P / "figures").mkdir(exist_ok=True)
fig.savefig(P / "figures" / "fig1_wider_list.png", dpi=200)
fig.savefig(P / "figures" / "fig1_wider_list.svg")
print("figure written")

# Figure 2 (descriptive): where the gain of the wider list comes from, hard input. Reads results/descriptive.json.
import json  # noqa: E402

ORANGE = "#eb6834"
d = json.loads((P / "results" / "descriptive.json").read_text())["hard"]
fig, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.5), gridspec_kw=dict(width_ratios=[1, 1.25]))
gained, lost = d["b_hits_from_newly_listed_members"], d["a_hits_not_kept_by_b"]
for x, value, colour, label in ((0, gained, BLUE, "Recovered from the\nnewly listed members"), (1, -lost, ORANGE, "Net change among members\nalready on today's list")):
    left.bar(x, value, width=0.42, color=colour, zorder=3)
    left.text(x, value + (90 if value > 0 else -90), f"{value:+,}".replace("-", "−"), ha="center", va="bottom" if value > 0 else "top", fontsize=10.5, fontweight="bold", color=INK)
    left.text(x, -150 if value > 0 else 150, label, ha="center", va="top" if value > 0 else "bottom", fontsize=9, color=INK2)
left.axhline(0, color=AXIS, linewidth=1.2, zorder=2)
left.set_xlim(-0.6, 1.6)
left.set_ylim(-2900, 3300)
left.set_xticks([])
left.set_yticks([])
for side in ("top", "right", "left", "bottom"):
    left.spines[side].set_visible(False)
left.set_title(f"Hidden members in the top 20: net {gained - lost:+,}\nof {d['a_hits']:,} recovered today", fontsize=10, color=INK, loc="left", pad=10)

f = [d["share_of_newly_listed_members_in_b_top20"], d["share_of_newly_listed_members_in_b_top50"], d["share_of_newly_listed_members_in_b_top100"], 1.0]
shares = [f[0], f[1] - f[0], f[2] - f[1], f[3] - f[2]]
start = 0.0
for share, colour, name, dark in zip(shares, ("#1c5fb0", "#5b9be3", "#a9c9f0", "#dbe8f8"), ("Top 20\n(reported)", "21 to 50", "51 to 100", "101 to 256"), (True, False, False, False)):
    right.barh(0, 100 * share - 0.5, left=100 * start + 0.25, height=0.42, color=colour, zorder=3)
    right.text(100 * (start + share / 2), 0, f"{100 * share:.0f}%", ha="center", va="center", fontsize=10.5, fontweight="bold", color=SURFACE if dark else INK)
    right.text(100 * (start + share / 2), -0.34, name, ha="center", va="top", fontsize=9, color=INK2)
    start += share
right.set_xlim(0, 100)
right.set_ylim(-0.95, 0.5)
right.axis("off")
right.set_title(f"Where the {d['members_newly_listed']:,} newly listed members finish\nin the ranking of 256", fontsize=10, color=INK, loc="left", pad=10)
fig.text(0.015, 0.97, "P31: the wider list adds members, but few of them reach the reported 20", fontsize=12, fontweight="bold", color=INK, va="top", ha="left")
fig.text(0.015, 0.9, "Hard input. Counts summed over 746 pathways, four clue draws and three seeds. Descriptive; computed after the declared results.", fontsize=9, color=INK2, va="top", ha="left")
fig.subplots_adjust(top=0.68, left=0.03, right=0.985, bottom=0.04, wspace=0.12)
fig.savefig(P / "figures" / "fig2_where_gain.png", dpi=200)
fig.savefig(P / "figures" / "fig2_where_gain.svg")
print("figure 2 written")
