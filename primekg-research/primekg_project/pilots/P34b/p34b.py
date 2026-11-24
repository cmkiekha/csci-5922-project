"""P34b: source preservation under matched training, with no selection. Protocol in EXPERIMENT_PLAN.md.

    python p34b.py <package directory> gate
    python p34b.py <package directory> run <fold> [<fold> ...]
    python p34b.py <package directory> analyse

Every arm is fitted by P34's `fit`, unchanged, for 15 passes; the test fold is scored after 5, 10 and 15.
For folds P34 has not run, P34's declared models (separate at 15, merged at 5, nongraph at 5) are written in
P34's format from these checkpoints. Scratch files go to <package>/cache/p34b; results to ./results.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "P34"))
import p34  # noqa: E402
from p34 import ARMS, C, PASSES, P, assert_masked, data, summarize  # noqa: E402

OUT, WORK = HERE / "results", p34.p33.PACKAGE / "cache" / "p34b"
DECLARED = dict(separate=15, merged=5, nongraph=5)  # P34's lengths, ../P34/results/selection.json


def fit_recorded(arm: str, seed: int, train: list, test: list, keep_corrections: bool = False) -> dict:
    """P34's fit for 15 passes. Its own scoring of `test` at passes 5, 10 and 15 is captured, nothing else changes."""
    captured, original, t0 = [], p34.evaluate, time.time()

    def recording(model, records, seed_, arm_):
        out = original(model, records, seed_, arm_)
        with torch.no_grad():
            captured.append((out, [model(r).numpy().copy() for r in records] if keep_corrections else None))
        return out

    p34.evaluate = recording
    try:
        _, trace = p34.fit(arm, train, seed, max(PASSES), test)
    finally:
        p34.evaluate = original
    assert len(captured) == len(PASSES)
    return dict(arm=arm, seed=seed, trace=trace, seconds=round(time.time() - t0, 1),
                rows=[dict(r, passes=p) for p, ((rows, _), _) in zip(PASSES, captured) for r in rows],
                tops=[(a, p, s, path, draw, ids) for p, ((_, tops), _) in zip(PASSES, captured) for a, s, path, draw, ids in tops],
                corrections={p: c for p, (_, c) in zip(PASSES, captured)})


def _fit(job: tuple) -> dict:
    out = fit_recorded(job[0], job[1], p34.S["train"], p34.S["test"])
    out.pop("corrections")
    return out


def run(folds: list) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    for outer in folds:
        dest, t0 = WORK / f"fold{outer}.pt", time.time()
        if dest.exists():
            continue
        p34.S["train"], p34.S["test"] = p34.build(outer)
        built, base_rows, base_tops = time.time() - t0, [], []
        for s in C.SEEDS:
            rows, tops = p34.evaluate(None, p34.S["test"], s, "base")
            base_rows, base_tops = base_rows + rows, base_tops + tops
        with mp.get_context("fork").Pool(2) as pool:
            fits = list(pool.imap_unordered(_fit, [(arm, s) for arm in ARMS for s in C.SEEDS]))
        counts = dict(fallbacks=int(sum(r["fallback"] for r in p34.S["test"] if r["kind"] == "near")),
                      near=int(sum(r["kind"] == "near" for r in p34.S["test"])), build_seconds=round(built))
        torch.save(dict(rows=[dict(r, passes=0) for r in base_rows] + [r for f in fits for r in f["rows"]],
                        tops=[(a, 0, s, path, draw, ids) for a, s, path, draw, ids in base_tops] + [t for f in fits for t in f["tops"]],
                        fits=[dict(arm=f["arm"], seed=f["seed"], seconds=f["seconds"], trace=f["trace"]) for f in fits], **counts), dest)
        p34_dest = p34.WORK / f"fold{outer}.pt"
        if not p34_dest.exists():  # P34's declared models are checkpoints of these fits
            keep = lambda r: r["passes"] == DECLARED[r["arm"]]  # noqa: E731
            torch.save(dict(rows=base_rows + [{k: v for k, v in r.items() if k != "passes"} for f in fits for r in f["rows"] if keep(r)],
                            tops=base_tops + [(a, s, path, draw, ids) for f in fits for a, p, s, path, draw, ids in f["tops"] if p == DECLARED[a]],
                            fits=[dict(arm=f["arm"], seed=f["seed"], seconds=None,
                                       trace={k: v for k, v in f["trace"].items() if k.startswith("loss") and int(k[4:]) <= DECLARED[f["arm"]]})
                                  for f in fits], source="checkpoints of P34b fits", **counts), p34_dest)
        print(f"fold {outer}: {len(p34.S['train'])} training and {len(p34.S['test'])} test records, built in {built:.0f}s, total {time.time() - t0:.0f}s", flush=True)


def gate() -> None:
    """Gate 1: a 5-pass fit by P34's code equals the 5-pass checkpoint of a 15-pass fit with scoring in between."""
    p34._init()
    kg, held = p34.S["kg"], (0,)
    p34.S["nets"] = {held: {s: P.load_net("motif", "partial", held, s) for s in C.SEEDS}}
    records = []
    for u, draw in [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == 0][:112]:
        m = kg.masked_membership(u, held)
        assert_masked(kg, m, u, held)
        records.append(p34.prepare(kg, data.make_query(kg, u, draw, "hard"), m, held, 0, "hard", u, draw))
    train, test, report = records[:96], records[96:], {}
    for arm in ARMS:
        model, _ = p34.fit(arm, train, C.SEEDS[0], PASSES[0])
        with torch.no_grad():
            direct = [model(r).numpy() for r in test]
        via = fit_recorded(arm, C.SEEDS[0], train, test, keep_corrections=True)["corrections"]
        report[arm] = dict(identical_at_5_passes=bool(all(np.array_equal(a, b) for a, b in zip(direct, via[PASSES[0]]))),
                           largest_difference=float(max(np.abs(a - b).max() for a, b in zip(direct, via[PASSES[0]]))),
                           correction_changes_after_5=bool(any(not np.array_equal(a, b) for a, b in zip(via[PASSES[0]], via[PASSES[-1]]))))
    report["passed"] = bool(all(v["identical_at_5_passes"] and v["correction_changes_after_5"] for v in report.values()))
    json.dump(report, open(OUT / "gate.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


def contrast(rows: pd.DataFrame, pairs: list) -> pd.DataFrame:
    return summarize(rows, pairs, by=("condition",))[1]


def analyse() -> None:
    parts = [torch.load(f, weights_only=False) for f in sorted(WORK.glob("fold*.pt"))]
    rows = pd.DataFrame([r for p in parts for r in p["rows"]])
    rows.to_csv(OUT / "query_rows.csv.gz", index=False)
    complete = len(parts) == C.FOLDS and rows.path.nunique() == 746
    keys = ["condition", "path", "draw", "seed"]

    same = []  # gate 2: P34's own saved rows (folds it ran itself) equal the checkpoints here
    for f in sorted(p34.WORK.glob("fold*.pt")):
        old = torch.load(f, weights_only=False)
        if "source" in old:
            continue
        old = pd.DataFrame(old["rows"])
        for arm, length in DECLARED.items():
            new = rows[(rows.arm == arm) & (rows.passes == length)]
            both = old[old.arm == arm].merge(new[keys + ["hits"]], on=keys, suffixes=("", "_p34b"))
            same.append(dict(file=f.name, arm=arm, passes=length, rows=len(both), equal=int((both.hits == both.hits_p34b).sum())))
    pd.DataFrame(same).to_csv(OUT / "gate2_equal_to_p34.csv", index=False)

    fitted = rows[rows.arm != "base"]
    mean = fitted.groupby(["arm", "seed", "fold", "condition", "path", "group", "draw"], as_index=False).recall.mean().assign(hits=0)
    pairs = [("separate", "merged"), ("separate", "nongraph"), ("merged", "nongraph")]
    averaged = contrast(mean, pairs).assign(passes="mean of 5, 10, 15")
    matched = pd.concat([contrast(fitted[fitted.passes == p], pairs).assign(passes=p) for p in PASSES])
    pd.concat([averaged, matched]).to_csv(OUT / "contrasts_matched.csv", index=False)

    base = rows[rows.arm == "base"]
    against = pd.concat([contrast(pd.concat([fitted[fitted.passes == p], base]), [(a, "base") for a in ARMS]).assign(passes=p) for p in PASSES])
    against.to_csv(OUT / "contrasts_against_current.csv", index=False)
    levels = pd.concat([summarize(pd.concat([fitted[fitted.passes == p], base]), [(ARMS[0], "base")], by=("condition",))[0].assign(passes=p) for p in PASSES])
    levels.to_csv(OUT / "summary.csv", index=False)

    hard = fitted[fitted.condition == "hard"]
    grid = []
    for p in PASSES:
        for q in PASSES:
            t = pd.concat([hard[(hard.arm == "separate") & (hard.passes == p)], hard[(hard.arm == "merged") & (hard.passes == q)]])
            r = contrast(t, [("separate", "merged")]).iloc[0]
            grid.append(dict(separate_passes=p, merged_passes=q, estimate=r.estimate, low=r.low, high=r.high))
    grid = pd.DataFrame(grid)
    grid.to_csv(OUT / "grid_separate_minus_merged_hard.csv", index=False)

    by_seed = []
    for (kind, seed), g in mean.groupby(["condition", "seed"]):
        wide = pd.DataFrame({arm: a.groupby("path").recall.mean() for arm, a in g.groupby("arm")})
        by_seed += [dict(condition=kind, seed=seed, left=a, right=b, estimate=round(100 * (wide[a] - wide[b]).mean(), 3)) for a, b in pairs]
    pd.DataFrame(by_seed).to_csv(OUT / "by_seed.csv", index=False)

    hits = {(a, p, s, path, draw): ids for part in parts for a, p, s, path, draw, ids in part["tops"]}
    kept = lost = gained = 0
    for (a, p, s, path, draw), ref in hits.items():
        if a == "base":
            new = hits[("separate", PASSES[-1], s, path, draw)]
            kept, lost, gained = kept + len(ref & new), lost + len(ref - new), gained + len(new - ref)
    audit = dict(reference="base", compared="separate after 15 passes", input="hard", reference_hits=kept + lost, kept=kept, lost=lost, gained=gained, net=gained - lost)
    cost = pd.DataFrame([dict(arm=f["arm"], seconds=f["seconds"]) for p in parts for f in p["fits"]]).groupby("arm").seconds.mean().round(1).to_dict()

    c = averaged.set_index(["condition", "left", "right"])
    primary = c.loc[("hard", "separate", "merged")]
    at = matched[(matched.condition == "hard") & (matched.left == "separate") & (matched.right == "merged")].set_index("passes")
    decision = dict(
        complete=bool(complete), folds=len(parts), pathways=int(rows.path.nunique()),
        gate2_rows_equal_to_p34=[int(sum(s["equal"] for s in same)), int(sum(s["rows"] for s in same))],
        primary=dict(contrast="separate minus merged, hard input, mean of three matched lengths", estimate=primary.estimate, low=primary.low,
                     high=primary.high, supported=bool(primary.low > 0) if complete else None),
        matched_lengths_hard={str(p): [at.loc[p].estimate, at.loc[p].low, at.loc[p].high] for p in PASSES},
        grid_hard=dict(smallest=float(grid.estimate.min()), largest=float(grid.estimate.max()), intervals_above_zero=int((grid.low > 0).sum()), of=len(grid)),
        identity_audit=audit, mean_fit_seconds_15_passes=cost)
    json.dump(decision, open(OUT / "decision.json", "w"), indent=1)

    print(pd.DataFrame(same).to_string(index=False))
    print(pd.concat([averaged, matched]).to_string(index=False))
    print(against.to_string(index=False))
    print(grid.to_string(index=False))
    print(pd.DataFrame(by_seed).query("left == 'separate' and right == 'merged'").to_string(index=False))
    print(json.dumps(decision, indent=1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    step = sys.argv[2]
    if step == "run":
        run([int(f) for f in sys.argv[3:]])
    else:
        dict(gate=gate, analyse=analyse)[step]()
