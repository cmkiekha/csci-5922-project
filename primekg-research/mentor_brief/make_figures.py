"""Draw the three data figures of the brief from the result tables in tables/.

Writes vector PDF (used by PrimeKG_Findings_Brief.tex) and PNG into figures/.  Usage: python make_figures.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402

HERE = Path(__file__).resolve().parent
TABLES, FIGURES = HERE / "tables", HERE / "figures"
INK, INK2, MUTED, GRID, AXIS, BLUE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "figure.facecolor": "white", "axes.facecolor": "white", "pdf.fonttype": 42})
WIDTH = 6.7  # inches: the text width of the brief


def style(ax: Axes, xlabel: str) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", colors=MUTED, labelsize=8)
    ax.tick_params(axis="y", colors=INK, labelsize=8.5)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel, color=INK2, fontsize=8.5)


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIGURES / f"{name}.pdf")
    fig.savefig(FIGURES / f"{name}.png", dpi=200)
    plt.close(fig)


def forest(name: str, tables: list[str], rows: list[tuple[str, str, str] | str], height: float, left: float) -> None:
    """One row per paired difference on hard input: point estimate, 95% interval, and the numbers written out.
    A plain string in `rows` is a group heading."""
    t = pd.concat([pd.read_csv(TABLES / table) for table in tables])
    t = t[t.input == "hard"].set_index(["left", "right"])[["difference", "low", "high"]] * 100
    fig, ax = plt.subplots(figsize=(WIDTH, height))
    labels, y = [], len(rows) - 1
    drawn = [t.loc[(r[1], r[2])] for r in rows if not isinstance(r, str)]
    lo, hi = min(r.low for r in drawn), max(r.high for r in drawn)
    for row in rows:
        if isinstance(row, str):
            ax.text(-0.02, y - 0.12, row, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=8.5, fontweight="bold", color=INK)
            labels.append("")
        else:
            r = t.loc[(row[1], row[2])]
            ax.plot([r.low, r.high], [y, y], color=BLUE, linewidth=2, solid_capstyle="round", zorder=3)
            ax.plot([r.difference], [y], marker="o", markersize=7.5, color=BLUE, markeredgecolor="white", markeredgewidth=1.6, linestyle="none", zorder=4)
            spans = r.low < 0 < r.high
            ax.text(1.0, y, f"{r.difference:+.2f}  [{r.low:{'+' if spans else ''}.2f}, {r.high:{'+' if spans else ''}.2f}]".replace("-", "\u2212"),
                    transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=8.5, color=INK)
            labels.append(row[0])
        y -= 1
    ax.axvline(0, color=MUTED, linewidth=1.2, zorder=2)
    ax.set_yticks(range(len(rows) - 1, -1, -1), labels)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlim(lo - 0.08 * (hi - lo), hi + 0.85 * (hi - lo))  # the right part of the axes holds the written numbers
    ax.set_xticks([x for x in ax.get_xticks() if lo - 0.08 * (hi - lo) <= x <= hi + 0.04 * (hi - lo)])
    style(ax, "Paired difference in Recall@20 (percentage points)")
    ax.xaxis.set_label_coords(0.29, -0.2 / (height - 0.36))
    fig.subplots_adjust(left=left, right=0.985, top=0.99, bottom=0.36 / height)
    save(fig, name)


FIGURES.mkdir(exist_ok=True)

# Figure 2: what each part adds. Bars start at zero; the dashed line is the most any reordering could reach.
p26 = pd.read_csv(TABLES / "p26_strict_summary.csv").set_index("arm").recall * 100
p27a = pd.read_csv(TABLES / "p27a_summary.csv").query("input == 'hard'").set_index("arm").recall * 100
ceiling = 100 * json.loads((TABLES / "p26_strict_decision.json").read_text())["candidate_list"]["ceiling_strict"]
steps = [("Learned rules alone", p26["rules_only"]), ("Graph network alone (MOTIF)", p26["motif_alone"]),
         ("Graph network + rules", p27a["baseline"]), ("Graph network + rules + path evidence", p27a["evidence_by_clue"])]
fig, ax = plt.subplots(figsize=(WIDTH, 1.95))
for i, (label, value) in enumerate(steps):
    y = len(steps) - 1 - i
    ax.barh(y, value, height=0.58, color=BLUE, zorder=3)
    ax.text(value + 0.7, y, f"{value:.1f}%", ha="left", va="center", fontsize=9, fontweight="bold", color=INK)
    if i:
        ax.text(value - 0.8, y, f"+{value - steps[i - 1][1]:.2f} on the row above", ha="right", va="center", fontsize=8.5, color="white", zorder=4)
ax.axvline(ceiling, color=INK2, linewidth=1.2, linestyle=(0, (4, 3)), zorder=2)
ax.text(ceiling + 1.0, len(steps) - 0.62, f"{ceiling:.1f}%: the most any\nreordering of these\ncandidate lists\ncould reach", ha="left", va="top", fontsize=8, color=INK2, linespacing=1.25)
ax.set_yticks(range(len(steps) - 1, -1, -1), [s[0] for s in steps])
ax.set_xlim(0, 80)
ax.set_xticks(range(0, 61, 10))
ax.set_ylim(-0.55, len(steps) - 0.45)
style(ax, "Recall@20 (%)")
ax.xaxis.set_label_coords(0.375, -0.16)
fig.subplots_adjust(left=0.39, right=0.985, top=0.99, bottom=0.2)
save(fig, "what_each_part_adds")

# Figure 3: the evidence has to be the right evidence. Every row is a gain over graph network + rules.
forest("evidence", ["p27a_contrasts.csv", "p27a_addendum1_contrasts.csv"],
       ["The full model and its controls",
        ("Path evidence, kept apart by clue (full model)", "evidence_by_clue", "baseline"),
        ("Same design, evidence summed over the clues", "evidence_summed", "baseline"),
        ("Same design, evidence swapped among candidates", "evidence_scrambled", "baseline"),
        "Which evidence carries the gain",
        ("Molecular paths only (interaction, function)", "evidence_molecular", "baseline"),
        ("Pathway-membership paths only", "evidence_pathway", "baseline"),
        ("All eight path types merged into one number", "evidence_untyped", "baseline")], height=2.5, left=0.47)

# Figure 4: evidence inside the network against evidence added at the end
forest("inside_or_late", ["p27b_contrasts.csv"],
       [("Inside the network minus at the end (primary)", "joint_inside", "joint_late"),
        ("Inside: own evidence minus another candidate's", "joint_inside", "joint_scrambled"),
        ("Added at the end minus no evidence", "joint_late", "joint_none"),
        ("Inside the network minus no evidence", "joint_inside", "joint_none"),
        ("Joint training, at the end, minus frozen system", "joint_late", "evidence_by_clue"),
        ("Joint training, inside, minus frozen system", "joint_inside", "evidence_by_clue")], height=2.05, left=0.47)
print("figures written:", sorted(p.name for p in FIGURES.glob("*.pdf")))
