"""Review check for P39, by Claude: score the fitted rankers with the neighbour messages changed.

Evaluation-time interventions on the delivered models. No model is fitted, so this shows what the fitted
models depend on; it is not a model trained without messages.

    python message_ablation.py <package> <extracted P39 release directory holding inputs/2_*.pt>

Writes results_check/message_ablation.json.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
package, release = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(package))
from pathway_completion import data  # noqa: E402

# joint39.py imports two sibling modules that pull in the whole reference pipeline. Only its model class and
# batching function are needed here, so the siblings are replaced by empty stand-ins and the file is used unedited.
for name, attributes in (("context39", dict(INNER=(), MODELS=None, ref=None)), ("graphs39", dict(read_rows=None))):
    module = types.ModuleType(name)
    module.__dict__.update(attributes)
    sys.modules[name] = module
sys.path.insert(0, str(HERE / "received/code/pilots/P39"))
import joint39  # noqa: E402

SEEDS, ARMS = (11, 17, 31), ("disabled", "joint")


def interval(d: pd.Series, groups: pd.Series) -> list[float]:
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return [round(float(v), 2) for v in (d.mean(), *np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))]


def changed(row: dict, how: str) -> dict:
    """The same query with its neighbour lists left alone, emptied, or pointed at random other candidates."""
    if how == "real":
        return row
    if how == "off":
        return dict(row, w=np.zeros_like(row["w"]))
    rng = np.random.default_rng([3999, row["path"], row["draw"]])
    idx = rng.integers(1, 256, size=row["idx"].shape)
    idx = ((np.arange(256)[:, None, None] + idx) % 256).astype(row["idx"].dtype)  # never the candidate itself
    return dict(row, idx=idx)


torch.set_num_threads(2)
kg = data.load()
# the input files hold NumPy arrays; their pickles were inspected and call only array constructors
rows = [r for part in range(5) for r in torch.load(release / f"inputs/2_{part}.pt", weights_only=False)]
models = {}
for arm in ARMS:
    for seed in SEEDS:
        model = joint39.JointRanker()
        model.load_state_dict(torch.load(HERE / f"received/models/joint39_{arm}_{seed}.pt", weights_only=True)["state"])
        models[arm, seed] = model.eval()
records = []
with torch.no_grad():
    for start in range(0, len(rows), 16):
        chunk = rows[start:start + 16]
        scores = {("current", "real", 0): np.stack([r["base"] for r in chunk])}
        for how in ("real", "off", "random"):
            batch = joint39.collate([changed(r, how) for r in chunk])
            for (arm, seed), model in models.items():
                scores[arm, how, seed] = model(batch, arm).numpy()
        for (arm, how, seed), s in scores.items():
            for r, score in zip(chunk, s):
                pool = r["pool"].astype(int)
                order = np.lexsort((kg.tie[pool], -score.astype("float64")))
                records.append(dict(path=r["path"], group=r["group"], condition=r["condition"], draw=r["draw"],
                                    arm=arm, messages=how, seed=seed, recall=100 * r["y"][order[:20]].sum() / r["den"]))
table = pd.DataFrame(records)
wide = table.groupby(["condition", "path", "group", "arm", "messages"]).recall.mean().unstack(["arm", "messages"])
published = pd.read_csv(HERE / "received/results/per_pathway.csv.gz").pivot_table(index=["condition", "path", "group"], columns="arm", values="recall")
report = dict(queries=len(rows), pathways=int(table.path.nunique()),
              largest_difference_from_published_per_pathway={arm: float(np.abs(wide[arm, "real"] - published[arm]).max()) for arm in ("disabled", "joint")}
              | {"current": float(np.abs(wide["current", "real"] - published["current"]).max())})
for condition in ("hard", "clean"):
    part = wide.loc[condition]
    groups = part.index.get_level_values("group").to_series(index=part.index)
    report[condition] = dict(
        recall={f"{arm}, messages {how}": round(float(part[arm, how].mean()), 2) for arm in ("current",) + ARMS for how in (("real",) if arm == "current" else ("real", "off", "random"))},
        contrasts={f"{arm}, messages {how}, minus current": interval(part[arm, how] - part["current", "real"], groups) for arm in ARMS for how in ("real", "off", "random")}
        | {f"{arm}: real minus off": interval(part[arm, "real"] - part[arm, "off"], groups) for arm in ARMS}
        | {f"{arm}: real minus random": interval(part[arm, "real"] - part[arm, "random"], groups) for arm in ARMS})
(HERE / "results_check").mkdir(exist_ok=True)
(HERE / "results_check/message_ablation.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=1))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, SURFACE, INK, INK2, GRID, AXIS = "#2a78d6", "#eb6834", "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": AXIS, "text.color": INK, "xtick.color": INK2, "ytick.color": INK})
minus = lambda v: f"{v:+.2f}".replace("-", "−")  # noqa: E731
lines = [("Plain ranker as delivered", "disabled, messages real, minus current", BLUE),
         ("Same weights, neighbour messages switched off", "disabled, messages off, minus current", ORANGE),
         ("Same weights, neighbours replaced at random", "disabled, messages random, minus current", ORANGE)]
fig, axes = plt.subplots(1, 2, figsize=(10.8, 2.9), facecolor=SURFACE, sharey=True)
for ax, (kind, name) in zip(axes, (("hard", "One input wrong"), ("clean", "All inputs genuine"))):
    ax.set_facecolor(SURFACE)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    for i, (label, key, color) in enumerate(lines):
        est, low, high = report[kind]["contrasts"][key]
        y = len(lines) - 1 - i
        ax.plot([low, high], [y, y], color=color, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([est], [y], s=62, color=color, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.text(1.55, y, f"{minus(est)}  [{minus(low)}, {minus(high)}]", va="center", ha="left", fontsize=8.6, color=INK2)
    ax.axvline(0, color=INK, linewidth=1, zorder=1)
    ax.set_xlim(-1.2, 3.9)
    ax.set_xticks([-1, 0, 1])
    ax.set_ylim(-0.6, len(lines) - 0.4)
    ax.set_yticks(range(len(lines))[::-1], [r[0] for r in lines])
    ax.set_title(name, fontsize=9.8, color=INK, loc="left")
fig.subplots_adjust(top=0.67, left=0.335, right=0.985, bottom=0.22, wspace=0.07)
fig.text(0.012, 0.965, "P39: with one input wrong, the gain depends on messages from real neighbours", fontsize=11.5, fontweight="bold", va="top", ha="left")
fig.text(0.012, 0.865, "Delivered models scored here with their messages changed; nothing refitted. Fold 2: 118 pathways in 87 groups, three seeds. 95% intervals.",
         fontsize=8.6, color=INK2, va="top", ha="left")
fig.text(0.66, 0.03, "Change in Recall@20 against the current system (points)", color=INK2, ha="center", va="bottom")
(HERE / "figures").mkdir(exist_ok=True)
fig.savefig(HERE / "figures/fig2_messages_matter.png", dpi=200)
fig.savefig(HERE / "figures/fig2_messages_matter.svg")
