"""P34 analysis: reference check, levels, declared contrasts, seeds, the near condition, identity audit, decision."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import torch

PAIRS = [("separate", "merged"), ("separate", "base"), ("merged", "base"), ("nongraph", "base"), ("separate", "nongraph"), ("merged", "nongraph")]


def analyse(work: Path, out: Path, C, summarize) -> None:
    parts = [torch.load(f, weights_only=False) for f in sorted(work.glob("fold*.pt"))]
    rows = pd.DataFrame([r for p in parts for r in p["rows"]])
    tops = [t for p in parts for t in p["tops"]]
    rows.to_csv(out / "query_rows.csv.gz", index=False)

    recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
    recorded = recorded[recorded.arm == "motif_rules_evidence_256"]
    keys = ["condition", "path", "draw", "seed"]
    mine = rows[(rows.arm == "base") & rows.condition.isin(["hard", "clean"])]
    both = mine.merge(recorded[keys + ["hits"]], on=keys, suffixes=("", "_recorded"), how="outer", indicator=True)
    check = dict(folds=len(parts), rows_recomputed=len(mine), rows_recorded=len(recorded), matched=int((both._merge == "both").sum()),
                 equal_hits=int((both.hits == both.hits_recorded).sum()), rows_per_arm_and_input=sorted(set(int(v) for v in rows.groupby(["arm", "condition"]).size())))
    json.dump(check, open(out / "base_check.json", "w"), indent=1)

    levels, contrasts = summarize(rows, PAIRS, by=("condition",))
    levels.to_csv(out / "summary.csv", index=False)
    contrasts.to_csv(out / "contrasts.csv", index=False)

    by_seed = []
    for (kind, seed), g in rows.groupby(["condition", "seed"]):
        wide = pd.DataFrame({arm: a.groupby("path").recall.mean() for arm, a in g.groupby("arm")})
        by_seed += [dict(condition=kind, seed=seed, left=a, right=b, estimate=round(100 * (wide[a] - wide[b]).mean(), 3)) for a, b in PAIRS]
    pd.DataFrame(by_seed).to_csv(out / "by_seed.csv", index=False)

    across = []  # the same arm on different inputs, paired by pathway
    for arm in ("base", "separate"):
        t = rows[rows.arm == arm].assign(arm=lambda x: x.condition, condition=arm)
        across.append(summarize(t, [("near", "hard"), ("clean", "hard"), ("clean", "near")], by=("condition",))[1].rename(columns={"condition": "arm"}))
    pd.concat(across).to_csv(out / "across_inputs.csv", index=False)

    hits = {(arm, seed, path, draw): ids for arm, seed, path, draw, ids in tops}
    kept = lost = gained = 0
    for (arm, seed, path, draw), a in hits.items():
        if arm == "base":
            b = hits[("separate", seed, path, draw)]
            kept, lost, gained = kept + len(a & b), lost + len(a - b), gained + len(b - a)
    audit = dict(reference="base", compared="separate", input="hard", reference_hits=kept + lost, kept=kept, lost=lost, gained=gained, net=gained - lost)
    json.dump(audit, open(out / "identity_audit.json", "w"), indent=1)

    fits = pd.DataFrame([dict(arm=f["arm"], seed=f["seed"], fold=i, seconds=f["seconds"], first_loss=f["trace"]["loss1"],
                              last_loss=f["trace"][max(f["trace"], key=lambda k: int(k[4:]))]) for i, p in enumerate(parts) for f in p["fits"]])
    fits.to_csv(out / "fits.csv", index=False)
    cost = fits.groupby("arm")[["seconds", "first_loss", "last_loss"]].mean().round(4)

    complete = len(parts) == C.FOLDS and check["equal_hits"] == check["rows_recorded"] == check["rows_recomputed"]
    verdict = lambda passed: bool(passed) if complete else None  # noqa: E731  no decision from incomplete folds
    c = contrasts.set_index(["condition", "left", "right"])
    claim, system, clean = c.loc[("hard", "separate", "merged")], c.loc[("hard", "separate", "base")], c.loc[("clean", "separate", "base")]
    decision = dict(
        architectural_claim=dict(contrast="separate minus merged, hard input", estimate=claim.estimate, low=claim.low, high=claim.high, supported=verdict(claim.low > 0)),
        system_hard=dict(contrast="separate minus base, hard input", estimate=system.estimate, low=system.low, high=system.high, passed=verdict(system.low > 0)),
        system_clean=dict(contrast="separate minus base, clean input", estimate=clean.estimate, low=clean.low, high=clean.high, passed=verdict(clean.low > -0.5)),
        complete=bool(complete), folds=len(parts),
        base_reproduces_record=bool(check["equal_hits"] == check["rows_recorded"] == check["rows_recomputed"]),
        folds_taken_from_p34b_checkpoints=[i for i, p in enumerate(parts) if "source" in p],
        near_fallbacks=[int(sum(p["fallbacks"] for p in parts)), int(sum(p["near"] for p in parts))],
        passes=json.load(open(out / "selection.json"))["passes"])
    json.dump(decision, open(out / "decision.json", "w"), indent=1)

    print(json.dumps(check))
    print(levels.to_string(index=False))
    print(contrasts.to_string(index=False))
    print(pd.concat(across).to_string(index=False))
    print(pd.DataFrame(by_seed).query("left == 'separate' and right != 'nongraph'").to_string(index=False))
    print(cost.to_string())
    print(json.dumps(audit))
    print(json.dumps(decision, indent=1))
