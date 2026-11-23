"""Figures for the P33 note. Reads results/*.csv.  Usage: python figures.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, MUTED, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
c = pd.read_csv(P / "results" / "contrasts.csv").set_index(["condition", "left", "right"])
pr = pd.read_csv(P / "results" / "probabilities.csv.gz")
(P / "figures").mkdir(exist_ok=True)


def style(ax, grid="x"):
    ax.set_facecolor(SURFACE)
    ax.grid(axis=grid, color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


def forest(ax, rows, colors, label_x):
    """rows: (label, condition, left). One dot and interval per row, top to bottom."""
    for y, ((label, kind, left), color) in enumerate(zip(rows, colors)):
        r = c.loc[(kind, left, "base")]
        yy = len(rows) - 1 - y
        ax.plot([r.low, r.high], [yy, yy], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([r.estimate], [yy], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(label_x, yy, f"{r.estimate:+.2f}  [{r.low:+.2f}, {r.high:+.2f}]".replace("-", "\u2212"), va="center", ha="left", fontsize=8.6, color=INK2)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)


# Figure 1: where the substituted input does its damage, and how well it can be detected
fig, (a, b) = plt.subplots(1, 2, figsize=(10.2, 3.5), facecolor=SURFACE, gridspec_kw=dict(width_ratios=[1.15, 1]))
style(a)
forest(a, [("Ignored everywhere", "hard", "oracle_all"), ("By the two rules only", "hard", "oracle_rules"),
           ("By the graph network only", "hard", "oracle_graph"), ("By the path evidence only", "hard", "oracle_evidence")], [BLUE] * 4, 1.5)
a.set_xlim(-0.15, 2.45)
a.set_xlabel("Change in Recall@20 when the wrong protein is ignored (points)", color=INK2)
style(b, "y")
bins = np.linspace(0, 1, 21)
hard = pr[pr.input == "hard"]
for values, color, label in ((hard[hard.genuine == 0].probability, ORANGE, "substituted protein"), (hard[hard.genuine == 1].probability, BLUE, "genuine member")):
    b.hist(values, bins=bins, weights=np.full(len(values), 100 / len(values)), histtype="step", linewidth=2, color=color, label=label, zorder=3)
b.set_xlabel("Estimated probability of being genuine", color=INK2)
b.set_ylabel("Share of proteins (%)", color=INK2)
b.legend(frameon=False, loc="upper left", fontsize=8.8)
fig.subplots_adjust(top=0.80, left=0.215, right=0.985, bottom=0.16, wspace=0.22)
fig.text(0.012, 0.975, "P33: ignoring the wrong protein is worth 1.1 points, and any one stage recovers most of it", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.905, "Left: upper bounds that use the answer, hard input, 95% intervals. Right: the estimator's output on hard queries (each curve sums to 100%).",
         fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig1_damage_and_detection.png", dpi=200)
fig.savefig(P / "figures" / "fig1_damage_and_detection.svg")

# Figure 2: the declared comparisons
fig, ax = plt.subplots(figsize=(9.2, 3.9), facecolor=SURFACE)
style(ax)
rows = [("Learned weights, one input wrong", "hard", "learned"), ("Learned weights, all inputs genuine", "clean", "learned"),
        ("Weights on the wrong inputs, one input wrong", "hard", "shuffled"), ("Weights on the wrong inputs, all genuine", "clean", "shuffled"),
        ("Remove the least likely input, one input wrong", "hard", "removal"), ("Remove the least likely input, all genuine", "clean", "removal"),
        ("Perfect knowledge of the wrong input (bound)", "hard", "oracle_all")]
forest(ax, rows, [BLUE, BLUE, MUTED, MUTED, ORANGE, ORANGE, INK2], 1.55)
ax.axvline(-0.5, color=INK, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
ax.set_xlim(-1.25, 2.6)
ax.text(-0.5, len(rows) - 0.45, "clean-input limit", fontsize=8.2, color=INK2, ha="center", va="bottom")
ax.set_xlabel("Change in Recall@20 against the current system (points), 95% interval", color=INK2)
fig.subplots_adjust(top=0.80, left=0.37, right=0.985, bottom=0.14)
fig.text(0.012, 0.975, "P33: learned reliability weights lowered recall on both kinds of input", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.905, "746 training pathways, out of fold, strict rule, 256 candidates. Nothing in the network or scorer was retrained.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig2_declared_comparisons.png", dpi=200)
fig.savefig(P / "figures" / "fig2_declared_comparisons.svg")
# Figure 3 (exploratory): detectability against damage
import json
e = json.load(open(P / "results" / "exploratory_breakdown.json"))["learned_hard_by_substitute_probability"]
labels = ["0 to 0.25", "0.25 to 0.5", "0.5 to 0.75", "0.75 to 0.9", "0.9 to 1"]
fig, ax = plt.subplots(figsize=(7.6, 3.7), facecolor=SURFACE)
style(ax, "y")
x = np.arange(len(e))
ax.bar(x, [r["oracle_all_minus_base"] for r in e], width=0.56, color=BLUE, zorder=3)
for i, r in enumerate(e):
    ax.text(i, r["oracle_all_minus_base"] + 0.06, f"{r['oracle_all_minus_base']:+.2f}", ha="center", va="bottom", fontsize=9, color=INK)
    ax.text(i, -0.42, f"{r['queries']:,} queries", ha="center", va="top", fontsize=8.4, color=INK2)
ax.set_xticks(x, labels)
ax.set_ylim(0, 3.2)
ax.set_xlabel("Estimated probability that the substituted protein is genuine", color=INK2, labelpad=18)
ax.set_ylabel("Gain from ignoring it (points)", color=INK2)
fig.subplots_adjust(top=0.78, left=0.1, right=0.985, bottom=0.25)
fig.text(0.012, 0.975, "P33: the substitutes that are easy to detect do little damage", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.9, "Hard input, per-query average over three seeds. Exploratory: this breakdown was not declared in the plan.", fontsize=8.8, color=INK2, va="top", ha="left")
fig.savefig(P / "figures" / "fig3_detectability_and_damage.png", dpi=200)
fig.savefig(P / "figures" / "fig3_detectability_and_damage.svg")
print("figures written")
