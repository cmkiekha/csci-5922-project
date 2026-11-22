"""Independent recheck of P28. Written before the deletion results exist; imports nothing from p28.py or p27a.py.

(1) The frozen system. Recomputes every final score of the baseline and of frozen P27a for the clue-draw-20
    queries from the saved weights, with a forward pass, feature construction and evidence scaling written here.
    Must agree with the saved scores within 1e-4 and give the same top 20. Re-derives every selected prediction,
    its ranks and its lead from those scores.
(2) The declared contrasts. Recomputes drops, averages matched draws within a prediction and seeds within a
    pathway, and bootstraps overlap groups with its own code (different seed, 20,000 resamples). Re-derives the
    verdict of amendment 1.
Not rechecked: the rescoring after deletion itself. A second implementation of the rule scores and the network
does not exist here; that part rests on the zero-deletion check enforced for every query and on the self-test.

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

RES, SEEDS, TOP = HERE / "results", (11, 17, 31), 20
out: dict = {}


def order_of(score: np.ndarray, tie: np.ndarray) -> np.ndarray:
    return np.array(sorted(range(len(score)), key=lambda i: (-float(score[i]), tie[i])))


def base_features(q: dict, k: int, vis: np.ndarray, tie: np.ndarray) -> np.ndarray:
    cols = []
    for v in (q["motif"][k][vis], q["vote"][vis], q["walk"][vis]):
        v = v.astype(np.float64)
        position = np.empty(len(v))
        position[order_of(v, tie)] = np.arange(len(v))
        cols += [(v - v.mean()) / v.std() if v.std() > 0 else np.zeros(len(v)), position / len(v)]
    return np.column_stack(cols)


def relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(x, 0.0)


def baseline_forward(f: dict, x: np.ndarray) -> np.ndarray:
    w = {k: v.numpy().astype(np.float64) for k, v in f["state"].items()}
    h = relu(((x - f["mu"]) / f["sd"]) @ w["0.weight"].T + w["0.bias"])
    return (h @ w["2.weight"].T + w["2.bias"]).ravel()


def evidence_forward(f: dict, x: np.ndarray, raw: np.ndarray) -> np.ndarray:
    w = {k: v.numpy().astype(np.float64) for k, v in f["state"].items()}
    raw = raw.astype(np.float64)
    mean = raw.reshape(-1, raw.shape[-1]).mean(0)
    table = (np.arcsinh(raw / np.where(mean > 0, mean, 1.0)).astype(np.float32) - f["emu"]) / f["esd"]
    h = relu(table @ w["phi.0.weight"].T + w["phi.0.bias"])
    joined = np.concatenate([(x - f["mu"]) / f["sd"], h.mean(1), h.max(1)], axis=1)
    return (relu(joined @ w["rho.0.weight"].T + w["rho.0.bias"]) @ w["rho.2.weight"].T + w["rho.2.bias"]).ravel()


# (1) the frozen system
frozen = torch.load(RES / "frozen_system.pt", weights_only=False)
saved = np.load(RES / "frozen_scores.npz")
queries = torch.load(BASE / "p28_cache" / "queries.pt", weights_only=False)
selected = pd.read_csv(RES / "selected.csv").set_index(["path", "seed"])
gap, same_top, mine = 0.0, 0, []
for q in queries:
    vis = np.flatnonzero(q["visible"])
    tie = pk.tie[q["pool"][vis]]
    assert np.array_equal(saved[f"{q['path']}_candidates"], q["pool"][vis])
    for k, seed in enumerate(SEEDS):
        x = base_features(q, k, vis, tie)
        f = frozen[(q["fold"], seed)]
        sb, se = baseline_forward(f["baseline"], x), evidence_forward(f["evidence"], x, q["evidence"])
        gap = max(gap, float(np.abs(sb - saved[f"{q['path']}_{seed}_baseline"]).max()), float(np.abs(se - saved[f"{q['path']}_{seed}_evidence_by_clue"]).max()))
        ob, oe = order_of(sb, tie), order_of(se, tie)
        same_top += int(set(oe[:TOP]) == set(order_of(saved[f"{q['path']}_{seed}_evidence_by_clue"], tie)[:TOP]) and set(ob[:TOP]) == set(order_of(saved[f"{q['path']}_{seed}_baseline"], tie)[:TOP]))
        rank_b, rank_e = np.argsort(ob), np.argsort(oe)
        promoted = [j for j in oe[:TOP] if rank_b[j] >= TOP]
        if promoted and len(vis) > TOP:
            j = sorted(promoted, key=lambda i: (-(rank_b[i] - rank_e[i]), tie[i]))[0]
            cut = np.sort(np.delete(se, j))[-TOP]
            mine.append(dict(path=q["path"], seed=seed, position=int(j), rank_baseline=int(rank_b[j]), rank_p27a=int(rank_e[j]), lead_raw=float(se[j] - cut), score_sd=float(se.std())))
mine = pd.DataFrame(mine).set_index(["path", "seed"])
out["frozen_system"] = dict(queries=len(queries), score_arrays=len(queries) * 6, largest_score_difference=gap, same_top20=same_top, of=len(queries) * 3,
                            selections_recheck=len(mine), selections_saved=len(selected),
                            same_selection=bool(mine.index.equals(selected.index) and (mine.position == selected.position).all() and (mine.rank_baseline == selected.rank_baseline).all() and (mine.rank_p27a == selected.rank_p27a).all()),
                            largest_lead_difference=float((mine.lead_raw - selected.lead_raw).abs().max()) if mine.index.equals(selected.index) else None)
out["frozen_system"]["passed"] = bool(gap < 1e-4 and same_top == len(queries) * 3 and out["frozen_system"]["same_selection"] and out["frozen_system"]["largest_lead_difference"] < 1e-4)

# (2) the declared contrasts
if (RES / "deletions.csv.gz").exists():
    d = pd.read_csv(RES / "deletions.csv.gz")
    key = pd.MultiIndex.from_frame(d[["path", "seed"]])
    out["leads"] = dict(rows=len(d), largest_difference_from_saved_selection=float(np.abs(d.lead_before.values - (selected.lead_raw / selected.score_sd).reindex(key).values).max()))
    d["fall"] = d.lead_before - d.lead_after

    def value(test: str, k: int, left: str, right: str | None) -> tuple[np.ndarray, np.ndarray, int]:
        t = d[(d.test == test) & (d.k == k)].groupby(["path", "group", "seed", "cond"]).fall.mean().unstack("cond")
        t = t[[left] + ([right] if right else [])].dropna()
        v = (t[left] - (t[right] if right else 0.0)).groupby(level=["path", "group"]).mean()
        return v.values, v.index.get_level_values("group").values, len(t)

    def boot(v: np.ndarray, g: np.ndarray, n: int = 20000, seed: int = 4242) -> list[float]:
        ids = np.unique(g)
        sums, counts = np.array([v[g == i].sum() for i in ids]), np.array([(g == i).sum() for i in ids])
        pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
        means = sums[pick].sum(1) / counts[pick].sum(1)
        return [float(v.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]

    theirs = pd.read_csv(RES / "contrasts.csv").fillna("")
    theirs = theirs[theirs.measure == "drop"].set_index(["test", "k", "left", "right"])
    agree, mine_c = {}, {}
    for test in ("full", "evidence"):
        for left, right in (("cited", "matched_cited"), ("cited", None), ("weight", "matched_weight"), ("weight", None), ("cited", "weight")):
            v, g, n_pred = value(test, 3, left, right)
            m, row = boot(v, g), theirs.loc[(test, 3, left, right or "")]
            mine_c[(test, left, right)] = m
            agree[f"{test}: {left}" + (f" minus {right}" if right else "")] = dict(recheck=[round(x, 4) for x in m], analysis=[round(float(row[c]), 4) for c in ("estimate", "low", "high")],
                                                                              predictions_match=bool(n_pred == int(row.predictions)), estimate_matches=bool(abs(m[0] - float(row.estimate)) < 1e-9),
                                                                              interval_within_0_01=bool(abs(m[1] - float(row.low)) < 0.01 and abs(m[2] - float(row.high)) < 0.01))
    out["contrasts"] = agree
    beats = lambda test, name: mine_c[(test, name, "matched_" + name)][1] > 0 and mine_c[(test, name, None)][1] > 0  # noqa: E731
    cited, weight, versus = beats("full", "cited"), beats("full", "weight"), mine_c[("full", "cited", "weight")]
    row_ = 1 if cited and not weight else 2 if cited and weight and versus[1] > 0 else 3 if cited and weight else 5 if weight else 4
    words = {1: "the cited-record method is carried forward", 2: "the evidence favours the cited-record method", 3: "either is reasonable", 4: "neither method is shown", 5: "only the weight-only method"}
    decision = json.loads((RES / "decision.json").read_text())
    out["decision"] = dict(row_from_recheck=row_, cited_beats_control=bool(cited), weight_only_beats_control=bool(weight), verdict_in_analysis=decision["verdict"], same_verdict=bool(words[row_] in decision["verdict"]),
                           limited_to_added_scorer_recheck=bool(beats("evidence", "cited") and not cited), scope_in_analysis=decision["scope"])
    out["passed"] = bool(out["frozen_system"]["passed"] and out["leads"]["largest_difference_from_saved_selection"] < 1e-6 and out["decision"]["same_verdict"]
                         and all(a["estimate_matches"] and a["interval_within_0_01"] and a["predictions_match"] for a in agree.values()))
else:
    out["passed_so_far"] = out["frozen_system"]["passed"]
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
