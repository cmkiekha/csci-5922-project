"""Figures for the P25 results note. Reads only the saved result tables.

Usage: python figures.py        (writes PNG and SVG into figures/)
Palette: two categorical slots (blue, orange) validated for colour-vision deficiency; series also differ by marker shape.
"""
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

P = Path(__file__).resolve().parent
R, F = P / "results", P / "figures"
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE = "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": AXIS, "axes.linewidth": 1, "xtick.color": MUTED, "ytick.color": INK2,
                     "xtick.labelsize": 9, "ytick.labelsize": 10, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "svg.fonttype": "none"})


def frame(ax, title, subtitle, fig, top=0.80):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.965, title, fontsize=13, fontweight="bold", color=INK, va="top", ha="left")
    fig.text(0.02, 0.905, subtitle, fontsize=9.5, color=INK2, va="top", ha="left")
    fig.subplots_adjust(top=top)


def mark(ax, x, lo, hi, y, color, marker):
    ax.plot([lo, hi], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=3)
    ax.plot([x], [y], marker=marker, markersize=8.5, color=color, markeredgecolor=SURFACE, markeredgewidth=2, zorder=4, linestyle="none")


def save(fig, name):
    F.mkdir(exist_ok=True)
    fig.savefig(F / f"{name}.png", dpi=220)
    fig.savefig(F / f"{name}.svg")
    plt.close(fig)


def fusion_gain():
    train = pd.read_csv(R / "fusion_summary.csv")
    train = train[train.feature_set == "full"].set_index("method")
    dev = pd.read_csv(R / "dev_summary.csv")
    dev = dev[dev.condition == "hard"].set_index("arm")
    rows = [("Linear model", "linear_pointwise", "linear_pointwise"), ("Boosted trees", "gbdt_pointwise", "gbdt_pointwise"), None,
            ("Linear model", "linear_pairwise", "linear_pairwise"), ("Boosted trees", "gbdt_lambdarank", "gbdt_lambdarank"), ("Small network (selected)", "mlp_pairwise", "fusion")]
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    labels, ticks, y = [], [], 0.0
    for row in rows:
        if row is None:
            y -= 0.75
            continue
        name, tkey, dkey = row
        t, d = train.loc[tkey], dev.loc[dkey]
        mark(ax, 100 * t.gain_over_motif, 100 * t.gain_low, 100 * t.gain_high, y + 0.17, BLUE, "o")
        mark(ax, 100 * d.gain_over_motif, 100 * d.low, 100 * d.high, y - 0.17, ORANGE, "D")
        if dkey == "fusion":
            ax.text(100 * t.gain_high + 0.06, y + 0.17, f"+{100 * t.gain_over_motif:.2f}", color=INK, fontsize=9, va="center")
            ax.text(100 * d.high + 0.06, y - 0.17, f"+{100 * d.gain_over_motif:.2f}", color=INK, fontsize=9, va="center")
        labels.append(name)
        ticks.append(y)
        y -= 1.0
    ax.axvline(0, color=AXIS, linewidth=1.5, zorder=2)
    ax.set_yticks(ticks, labels)
    ax.set_xlim(-1.0, 2.45)
    ax.set_ylim(y + 0.45, 0.95)
    ax.set_xlabel("Gain in Recall@20 over MOTIF alone (percentage points)", color=INK2, fontsize=9.5)
    ax.text(-0.98, 0.62, "Judges each candidate on its own", color=MUTED, fontsize=9, style="italic")
    ax.text(-0.98, ticks[2] + 0.62, "Trained to put members above non-members", color=MUTED, fontsize=9, style="italic")
    ax.plot([], [], marker="o", color=BLUE, markersize=8, linewidth=2, label="Training pathways, scored out of fold (746)")
    ax.plot([], [], marker="D", color=ORANGE, markersize=7, linewidth=2, label="Development pathways (134)")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.865), ncols=2, frameon=False, fontsize=9, labelcolor=INK2, handlelength=2.2, columnspacing=2.0)
    frame(ax, "How the combiner is trained decides whether it helps", "Same inputs in every row. Lines are 95% paired bootstrap intervals over pathway groups; hard input.", fig, top=0.77)
    fig.subplots_adjust(left=0.235, right=0.975, bottom=0.13)
    save(fig, "fig1_fusion_gain")


def input_rules():
    s = pd.read_csv(R / "input_rule_summary.csv")
    names = [("oracle", "Remove the substituted protein\n(needs the answer; upper bound)"), ("gated_drop", "Gated removal"), ("learned_weights", "Learned weights"),
             ("drop_least_plausible", "Remove the least plausible input"), ("plausibility_weighted", "Plausibility-weighted average"), ("equal_average", "Equal average of five subsets"),
             ("shuffled_weights", "Control: weights on the wrong inputs"), ("minimum", "Minimum over five subsets")]
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    for i, (rule, _) in enumerate(names):
        y = -i
        for cond, color, marker, dy in (("hard", BLUE, "o", 0.17), ("all_genuine", ORANGE, "D", -0.17)):
            r = s[(s.rule == rule) & (s.condition == cond)]
            if len(r):
                r = r.iloc[0]
                mark(ax, 100 * r.change, 100 * r.low, 100 * r.high, y + dy, color, marker)
    ax.axvline(0, color=AXIS, linewidth=1.5, zorder=2)
    for x, text, ha in ((1.0, "needed with\none wrong input", "left"), (-0.5, "limit when\nnone is wrong", "right")):
        ax.plot([x, x], [-len(names) + 0.45, 0.62], color=MUTED, linewidth=1, zorder=1)
        ax.text(x + (0.07 if ha == "left" else -0.07), 0.98, text, color=MUTED, fontsize=8.5, ha=ha, va="center", linespacing=1.15)
    ax.set_yticks([-i for i in range(len(names))], [n for _, n in names])
    ax.set_xlim(-7.2, 2.9)
    ax.set_ylim(-len(names) + 0.45, 1.45)
    ax.set_xlabel("Change in Recall@20 against the five-input model (percentage points)", color=INK2, fontsize=9.5)
    ax.plot([], [], marker="o", color=BLUE, markersize=8, linewidth=2, label="One input is a substituted protein")
    ax.plot([], [], marker="D", color=ORANGE, markersize=7, linewidth=2, label="All five inputs are genuine")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.875), ncols=2, frameon=False, fontsize=9, labelcolor=INK2, handlelength=2.2, columnspacing=2.0)
    frame(ax, "Rules that help with a wrong input hurt when no input is wrong", "Training pathways, scored out of fold. Lines are 95% paired bootstrap intervals. No rule clears both marks.", fig, top=0.79)
    fig.subplots_adjust(left=0.36, right=0.975, bottom=0.12)
    save(fig, "fig2_input_rules")


def odd_one_out():
    d = json.loads((R / "exploratory_input_diagnostics.json").read_text())["change_when_dropping_input_by_plausibility_position"]["all_genuine"]
    labels = ["Least like\nthe others", "2nd", "3rd", "4th", "Most like\nthe others"]
    values = [d[str(i)] for i in range(5)]
    fig, ax = plt.subplots(figsize=(6.6, 4.1))
    ax.bar(range(5), values, width=0.34, color=BLUE, zorder=3)
    for i, v in enumerate(values):
        ax.text(i, v - 0.12, f"{v:.1f}".replace("-", "\u2212"), ha="center", va="top", color=INK, fontsize=9.5)
    ax.axhline(0, color=AXIS, linewidth=1.5, zorder=2)
    ax.set_xticks(range(5), labels)
    ax.set_ylim(-3.75, 0.25)
    ax.set_ylabel("Change in Recall@20 (points)", color=INK2, fontsize=9.5)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", colors=INK2)
    ax.tick_params(axis="y", colors=MUTED)
    ax.yaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.965, "Among genuine inputs, the odd one out is the most useful", fontsize=13, fontweight="bold", color=INK, va="top", ha="left")
    fig.text(0.02, 0.895, "Cost of removing one of five genuine inputs, by how typical it looks to the other four.\nTraining pathways, out of fold; exploratory analysis.", fontsize=9.5, color=INK2, va="top", ha="left", linespacing=1.3)
    fig.subplots_adjust(top=0.74, left=0.12, right=0.975, bottom=0.16)
    save(fig, "fig3_odd_one_out")


if __name__ == "__main__":
    fusion_gain()
    input_rules()
    odd_one_out()
    print("figures written to", F)
