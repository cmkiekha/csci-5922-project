"""Independent recheck of P30. Written before the results exist; imports no pilot code.

(1) Stages A and B: recomputes, from the saved candidate lists and hidden members, how many hidden members are on
    every list at every size, the coverage and the list ceiling, and compares them with the saved rows.
(2) Stage C: recomputes every top-20 hit count from the saved score arrays with a ranking written here, and confirms
    that the rows for today's list equal P27a's committed hit counts.
(3) Recomputes the declared contrasts with its own bootstrap (different seed, 20,000 resamples of overlap groups) and
    re-derives the decision.
Not rechecked: the features, the fitted retrievers and the frozen ranker's rescoring. Each was computed once.

Usage: python recheck.py --base /path/to/motif_stage3
"""
from __future__ import annotations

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

RES, TOP = HERE / "results", 20
infos = torch.load(BASE / "p30_cache" / "lists.pt", weights_only=False)
rows = pd.read_csv(RES / "retrieval.csv.gz").set_index(["path", "draw", "retriever", "seed", "size"])
mine, mismatch = [], 0
for i in infos:
    path, group, hidden = int(pk.ids[i["u"]]), int(pk.groups[i["u"]]), set(i["hidden"].tolist())
    for (name, seed), order in i["lists"].items():
        for label, size in [("matched", len(i["today"])), ("128", 128), ("256", 256)] + ([("512", 512)] if name == "rule" else []):
            on = sum(1 for p in order[:size].tolist() if p in hidden)
            saved = rows.loc[(path, i["draw"], name, seed, label)]
            mismatch += int(on != saved.on_list or len(hidden) != saved.hidden or size != saved.list_size)
            mine.append((path, group, i["draw"], name, seed, label, on / len(hidden), min(TOP, on) / len(hidden)))
out = dict(retrieval_rows_recomputed=len(mine), retrieval_mismatches=mismatch)
t = pd.DataFrame(mine, columns=["path", "group", "draw", "retriever", "seed", "size", "coverage", "ceiling"])


def boot(v: pd.Series) -> list[float]:
    g = v.index.get_level_values("group").values
    ids = np.unique(g)
    sums, counts = np.array([v.values[g == k].sum() for k in ids]), np.array([(g == k).sum() for k in ids])
    pick = np.random.default_rng(3030).integers(0, len(ids), size=(20000, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return [float(v.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def retrieval_contrast(measure: str, size: str, a: str, b: str) -> list[float]:
    val = lambda name: t[(t.retriever == name) & (t["size"] == size)].groupby(["path", "group"])[measure].mean()  # noqa: E731
    return boot(val(a) - val(b))


scores = np.load(RES / "stage_c_scores.npz")
hidden_of = {int(pk.ids[i["u"]]): set(i["hidden"].tolist()) for i in infos if i["draw"] == 20}
sc = pd.read_csv(RES / "stage_c.csv.gz")
hit_mismatch, mine_c = 0, []
for r in sc.itertuples():
    pool, s = scores[f"{r.path}|{r.list}|{r.seed}"]
    pool = pool.astype(int)
    top = sorted(range(len(s)), key=lambda j: (-float(s[j]), pk.tie[pool[j]]))[:TOP]
    hits = sum(1 for j in top if int(pool[j]) in hidden_of[r.path])
    hit_mismatch += int(hits != r.hits)
    mine_c.append((r.path, r.group, r.seed, r.list, hits / len(hidden_of[r.path])))
out.update(stage_c_hit_counts_recomputed=len(mine_c), stage_c_hit_mismatches=hit_mismatch)
old = pd.read_csv(HERE.parent / "P27a" / "results" / "scores.csv.gz")
old = old[(old.arm == "evidence_by_clue") & (old.input == "hard") & (old.draw == 20)][["seed", "path", "hits"]].rename(columns={"hits": "committed"})
today = sc[sc.list == "today"].merge(old, on=["seed", "path"])
out["todays_list_against_committed_p27a"] = dict(rows=len(today), expected=int((sc.list == "today").sum()), mismatches=int((today.hits != today.committed).sum()))
c = pd.DataFrame(mine_c, columns=["path", "group", "seed", "list", "recall"])
final = lambda a, b: boot(c[c.list == a].groupby(["path", "group"]).recall.mean() - c[c.list == b].groupby(["path", "group"]).recall.mean())  # noqa: E731

theirs = pd.read_csv(RES / "contrasts.csv").fillna("")
agree = {}
for r in theirs.itertuples():
    if r.stage == "B" and not (r.size in ("matched", "256") and r.right in ("rule", "learned_rules", "learned_merged") and r.left == "learned_by_clue"):
        continue
    m = retrieval_contrast(r.measure, r.size, r.left, r.right) if r.stage == "B" else final(r.left, r.right)
    agree[f"{r.stage} {r.measure} {r.size}: {r.left} minus {r.right}".replace("  ", " ")] = dict(recheck=[round(100 * x, 3) for x in m], analysis=[round(100 * x, 3) for x in (r.estimate, r.low, r.high)],
                                                                                         estimate_matches=bool(abs(m[0] - r.estimate) < 1e-12), interval_within_0_05_points=bool(abs(m[1] - r.low) < 5e-4 and abs(m[2] - r.high) < 5e-4))
out["contrasts"] = agree
primary, end = retrieval_contrast("coverage", "matched", "learned_by_clue", "rule"), final("learned_matched", "today")
row = 1 if primary[1] > 0 and end[1] > 0 else 2 if primary[1] > 0 else 3
words = {1: "candidate complete procedure", 2: "refit the ranker", 3: "keep the rule retriever"}
decision = json.loads((RES / "decision.json").read_text())
out["decision"] = dict(row_from_recheck=row, verdict_in_analysis=decision["verdict"], same=bool(words[row] in decision["verdict"]))
out["passed"] = bool(mismatch == 0 and hit_mismatch == 0 and out["todays_list_against_committed_p27a"]["mismatches"] == 0 and out["todays_list_against_committed_p27a"]["rows"] == out["todays_list_against_committed_p27a"]["expected"]
                     and out["decision"]["same"] and all(a["estimate_matches"] and a["interval_within_0_05_points"] for a in agree.values()))
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
