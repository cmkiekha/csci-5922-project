"""Independent recheck of P27b. Written before the results and importing nothing from p27b.py.

(1) Recomputes every declared contrast from the saved per-row file with its own averaging and its own bootstrap
    (different seed, 20,000 resamples) and re-derives the verdict and the system carried forward.
(2) Recomputes every hit of the jointly trained arms from the saved score arrays, with a separately written top-20,
    against labels taken from files written by earlier experiments: the strict records of P26 amendment 1 for hard
    input and the P27a clean-input cache for clean input.
Not rechecked: the joint training itself. There is no independent refit; that part rests on the pipeline gate
(the new loop reproduces the committed MOTIF result when nothing is added) and on the self-test.

Usage: python recheck.py --base /path/to/motif_stage3
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

RES, STRICT, CLEAN, SCORES = HERE / "results", BASE / "p26_cache" / "strict", BASE / "p27a_cache", BASE / "p27b_cache" / "scores"
ARMS, SEEDS = ["joint_none", "joint_late", "joint_inside", "joint_scrambled"], (11, 17, 31)
d = pd.read_csv(RES / "scores.csv.gz")
out = {}
train, dev, reserved = (set(int(i) for i in pk.ids[s]) for s in (pk.train, pk.valid, pk.test))
out["pathways"] = dict(n=int(d.path.nunique()), all_training=set(d.path) <= train, any_development_or_reserved=bool(set(d.path) & (dev | reserved)))


def per_path(arm, kind):
    g = d[(d.arm == arm) & (d.input == kind)]
    return g.groupby("path").recall.mean(), g.groupby("path").group.first()


def boot(a, b, kind, n=20000, seed=7373):
    (x, groups), (y, _) = per_path(a, kind), per_path(b, kind)
    diff, g = (x - y).values, groups.values
    ids = np.unique(g)
    sums = np.array([diff[g == i].sum() for i in ids])
    counts = np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return [round(100 * float(diff.mean()), 3), round(100 * float(np.quantile(means, 0.025)), 3), round(100 * float(np.quantile(means, 0.975)), 3)]


saved = pd.read_csv(RES / "contrasts.csv").set_index(["input", "left", "right"])
agree = {}
for (kind, a, b), row in saved.iterrows():
    mine, theirs = boot(a, b, kind), [round(100 * float(row[k]), 3) for k in ("difference", "low", "high")]
    agree[f"{kind}: {a} minus {b}"] = dict(recheck=mine, analysis=theirs, estimate_matches=abs(mine[0] - theirs[0]) < 0.002, interval_within_a_tenth=bool(abs(mine[1] - theirs[1]) < 0.1 and abs(mine[2] - theirs[2]) < 0.1))
out["contrasts"] = agree
prim, ctrl, safe = (agree[k]["recheck"] for k in ("hard: joint_inside minus joint_late", "hard: joint_inside minus joint_scrambled", "clean: joint_inside minus joint_late"))
if prim[1] > 0:
    row_ = 1 if not ctrl[1] > 0 else (2 if not safe[1] > -0.5 else 3)
elif prim[2] < 0:
    row_ = 4
elif prim[1] > -0.5 and prim[2] < 0.5:
    row_ = 5
else:
    row_ = 6
words = {1: "not shown to depend", 2: "safeguard failed", 3: "adds value", 4: "late evidence is better", 5: "no advantage", 6: "unresolved"}
decision = json.loads((RES / "decision.json").read_text())
beats = {a: bool(agree[f"hard: {a} minus evidence_by_clue"]["recheck"][1] > 0) for a in ("joint_late", "joint_inside")}
carried = "joint_inside" if beats["joint_inside"] and prim[1] > 0 else ("joint_late" if beats["joint_late"] else "evidence_by_clue")
out["verdict"] = dict(decision_table_row_from_recheck=row_, analysis_verdict=decision["verdict"], consistent=words[row_] in decision["verdict"],
                      system_carried_forward_from_recheck=carried, analysis_system=decision["system_carried_forward"]["system"], system_consistent=decision["system_carried_forward"]["system"].startswith(carried))

labels = {}
for o in range(5):
    for rec in torch.load(STRICT / f"records_strict-v1_held{o}.pt", weights_only=False)["records"]:
        labels[("hard", int(rec["path"]), int(rec["draw"]))] = rec
    for rec in torch.load(CLEAN / f"clean_held{o}.pt", weights_only=False):
        labels[("clean", int(rec["path"]), int(rec["draw"]))] = rec
ref = d.set_index(["arm", "input", "seed", "path", "draw"]).hits
rows, wrong = 0, 0
for arm in ARMS:
    for o in range(5):
        for seed in SEEDS:
            for (kind, path, draw), score in torch.load(SCORES / f"{arm}_held{o}_seed{seed}.pt", weights_only=False).items():
                rec = labels[(kind, int(path), int(draw))]
                vis = [i for i in range(len(rec["pool"])) if rec["visible"][i]]
                assert len(vis) == len(score)
                best = sorted(range(len(vis)), key=lambda i: (-float(score[i]), float(pk.tie[rec["pool"][vis[i]]])))[:20]
                rows += 1
                wrong += int(sum(bool(rec["target"][vis[i]]) for i in best) != int(ref[(arm, kind, seed, int(path), int(draw))]))
out["hits_recomputed_from_saved_scores"] = dict(rows=rows, mismatches=wrong)
out["passed"] = bool(out["pathways"]["all_training"] and not out["pathways"]["any_development_or_reserved"] and all(v["estimate_matches"] and v["interval_within_a_tenth"] for v in agree.values())
                     and out["verdict"]["consistent"] and out["verdict"]["system_consistent"] and wrong == 0 and rows == 4 * 2 * 8952)
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
print(json.dumps(out, indent=2, default=str))
