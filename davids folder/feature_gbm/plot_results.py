"""Plot the multi-fold boosting results saved by run_multifold.py.

Reads results/multi/summary_multifold.json and writes results/multi/boosting_results.png:
  left:  Recall@20 per held-out fold (3 seeds averaged) for the GNN baseline, boosting, and the decoy oracle
  right: boosting minus baseline per fold, with 95% confidence intervals

Run from the feature_gbm folder:  python plot_results.py
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results" / "multi" / "summary_multifold.json"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name("boosting_results.png")
d = json.loads(src.read_text())

ARMS = {"GNN score alone (BASELINE)": "GNN baseline", "Boosting: all features": "Boosting (mine)",
        "ORACLE: all features + true decoy": "Oracle (knows decoy)"}
COLORS = {"GNN baseline": "#94A3B8", "Boosting (mine)": "#0F766E", "Oracle (knows decoy)": "#E07A1F"}


def block(key):
    return d[key] if key in d else d["runs"][key]


def level(b, arm):
    return next(x for x in b["levels"] if x["arm"] == arm)


def gain(b):
    return next(x for x in b["differences"] if x["left"].startswith("Boosting") and "BASELINE" in x["right"])


keys = [f"fold{f}_all_seeds" for f in d["folds"]] + ["pooled_all"]
labels = [f"Fold {f}" for f in d["folds"]] + ["All folds"]

fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.5, 1]})
w = 0.27
for i, (arm, name) in enumerate(ARMS.items()):
    vals = [level(block(k), arm)["estimate"] for k in keys]
    xs = [j + (i - 1) * w for j in range(len(keys))]
    a1.bar(xs, vals, w, label=name, color=COLORS[name])
    if name != "Oracle (knows decoy)":
        for x, v in zip(xs, vals):
            a1.text(x, v + 0.3, f"{v:.1f}", ha="center", va="bottom", fontsize=8)
a1.set_xticks(range(len(keys)), labels)
a1.set_ylim(35, 53)
a1.set_ylabel("Recall@20 (%)")
a1.set_title("Recall@20 on held-out pathways (3 seeds averaged)")
a1.legend(frameon=False, ncol=3, loc="upper left", fontsize=9)

g = [gain(block(k)) for k in keys]
ys = list(range(len(keys)))[::-1]
for y, x, lab in zip(ys, g, labels):
    c = "#1F2A2E" if lab == "All folds" else "#0F766E"
    a2.errorbar(x["estimate"], y, xerr=[[x["estimate"] - x["low"]], [x["high"] - x["estimate"]]],
                fmt="o", color=c, capsize=4, ms=7)
    a2.text(x["high"] + 0.12, y, f"+{x['estimate']:.2f}", va="center", fontsize=9)
a2.axvline(0, color="#64748B", lw=1, ls="--")
a2.set_yticks(ys, labels)
a2.set_xlim(-0.5, 5.3)
a2.set_xlabel("Boosting minus baseline (points, 95% CI)")
a2.set_title(f"Boosting beat the baseline in {d['runs_with_gain']} of {len(d['gains_points'])} runs")
for ax in (a1, a2):
    ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(out, dpi=200)
print("saved", out)
