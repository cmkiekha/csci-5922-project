"""Figures for P39b, from results/contrasts.csv and the per-query files.  Usage: python figures39b.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent
BLUE, ORANGE, SURFACE, INK, INK2, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731
contrasts = pd.read_csv(P / "results/contrasts.csv").set_index(["condition", "left", "right"])
(P / "figures").mkdir(exist_ok=True)


def style(ax: plt.Axes) -> None:
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


def interval(d: pd.Series, groups: pd.Series) -> tuple[float, float, float]:
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return float(d.mean()), *map(float, np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))


rows = [("Network with real messages", "real", BLUE), ("Same network, trained with messages off", "off", ORANGE),
        ("Same network, trained with random neighbours", "random", ORANGE)]
fig, axes = plt.subplots(1, 2, figsize=(10.8, 2.9), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    style(ax)
    for i, (label, arm, color) in enumerate(rows):
        r, y = contrasts.loc[(kind, arm, "current")], len(rows) - 1 - i
        ax.plot([r.low, r.high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([r.estimate], [y], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(1.3, y, f"{minus(r.estimate)}  [{minus(r.low)}, {minus(r.high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-0.6, 2.9)
    ax.set_xticks([-0.5, 0, 0.5, 1])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
fig.subplots_adjust(top=0.67, left=0.335, right=0.985, bottom=0.22, wspace=0.07)
fig.text(0.012, 0.965, "P39b: the candidate-message network on all five folds", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.865, "Against the recorded current system (seed 11). 746 pathways in 436 groups, three ranker seeds. 95% intervals.", fontsize=8.6, color=INK2, va="top", ha="left")
fig.text(0.66, 0.03, "Change in Recall@20 against the current system (points)", color=INK2, ha="center", va="bottom")
fig.savefig(P / "figures/fig1_messages_five_folds.png", dpi=200)
fig.savefig(P / "figures/fig1_messages_five_folds.svg")

table = pd.concat([pd.read_csv(P / f"results/queries_outer{f}.csv.gz") for f in range(5)], ignore_index=True)
table = table[table.condition == "hard"].assign(recall=lambda t: 100 * t.hits / t.den)
wide = table.groupby(["fold", "path", "group", "arm"]).recall.mean().unstack("arm").reset_index()
fig, ax = plt.subplots(figsize=(8.6, 3.2), facecolor=SURFACE)
style(ax)
for fold in range(5):
    part = wide[wide.fold == fold]
    est, low, high = interval(part["real"] - part["current"], part["group"])
    y = 4 - fold
    ax.plot([low, high], [y, y], color=BLUE, linewidth=2, solid_capstyle="round", zorder=2)
    ax.scatter([est], [y], s=62, color=BLUE, edgecolor=SURFACE, linewidth=1.5, zorder=3)
    ax.text(2.35, y, f"{minus(est)}  [{minus(low)}, {minus(high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
ax.axvline(0, color=INK, linewidth=1, zorder=1)
ax.set_xlim(-1.2, 3.9)
ax.set_xticks([-1, 0, 1, 2])
ax.set_ylim(-0.6, 4.6)
ax.set_yticks(range(5)[::-1], [f"Fold {f} ({int((wide.fold == f).sum())} pathways)" for f in range(5)])
ax.set_xlabel("Real messages minus current system, Recall@20 with one input wrong (points)", color=INK2)
fig.subplots_adjust(top=0.78, left=0.24, right=0.985, bottom=0.2)
fig.text(0.012, 0.97, "P39b: the gain fold by fold", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.885, "Each fold is held out in turn. Folds 2 and 3 are the ones the external pilots P39 and P40 tested. 95% intervals.", fontsize=8.6, color=INK2, va="top", ha="left")
fig.savefig(P / "figures/fig2_by_fold.png", dpi=200)
fig.savefig(P / "figures/fig2_by_fold.svg")
