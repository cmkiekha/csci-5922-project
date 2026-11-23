"""P33 analysis: levels, declared contrasts, seed and draw breakdowns, list coverage, identity audit, decision."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

PAIRS = [("learned", "base"), ("shuffled", "base"), ("removal", "base"), ("learned", "shuffled"), ("learned", "removal"),
         ("oracle_rules", "base"), ("oracle_graph", "base"), ("oracle_evidence", "base"), ("oracle_all", "base"),
         ("learned", "oracle_all")]


def pathway_mean(rows: pd.DataFrame, value: str = "recall") -> pd.Series:
    return rows.groupby(["path", "group"])[value].mean()


def identity(tops: list, left: str, right: str, kind: str) -> dict:
    """Recorded-member hits kept, lost and gained between two arms, by protein identity, summed over queries and seeds."""
    hits = {}
    for arm, seed, k, path, draw, ids, target in tops:
        if k == kind and arm in (left, right):
            hits[(arm, seed, path, draw)] = set(ids[target].tolist())
    kept = lost = gained = 0
    for (arm, seed, path, draw), a in hits.items():
        if arm == right:
            b = hits[(left, seed, path, draw)]
            kept, lost, gained = kept + len(a & b), lost + len(a - b), gained + len(b - a)
    return dict(reference=right, compared=left, input=kind, reference_hits=kept + lost, kept=kept, lost=lost, gained=gained,
                compared_hits=kept + gained, net=gained - lost)


def analyse(work: Path, out: Path, C) -> None:
    from pathway_completion.evaluate import summarize

    parts = [torch.load(f, weights_only=False) for f in sorted(work.glob("run_*.pt"))]
    rows = pd.DataFrame([r for p in parts for r in p["rows"]])
    tops = [t for p in parts for t in p["tops"]]
    rows.to_csv(out / "query_rows.csv.gz", index=False)

    recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
    recorded = recorded[recorded.arm == "motif_rules_evidence_256"]
    keys = ["condition", "path", "draw", "seed"]
    both = rows[rows.arm == "base"].merge(recorded[keys + ["hits"]], on=keys, suffixes=("", "_recorded"), how="outer", indicator=True)
    check = dict(rows_recomputed=int((rows.arm == "base").sum()), rows_recorded=len(recorded), matched=int((both._merge == "both").sum()),
                 equal_hits=int((both.hits == both.hits_recorded).sum()))
    json.dump(check, open(out / "base_check.json", "w"), indent=1)

    levels, contrasts = summarize(rows, PAIRS, by=("condition",))
    levels.to_csv(out / "summary.csv", index=False)
    contrasts.to_csv(out / "contrasts.csv", index=False)

    by_seed, by_draw = [], []
    for (kind, seed), g in rows.groupby(["condition", "seed"]):
        wide = pd.DataFrame({arm: pathway_mean(a) for arm, a in g.groupby("arm")})
        by_seed += [dict(condition=kind, seed=seed, left=a, right=b, estimate=round(100 * (wide[a] - wide[b]).mean(), 3))
                    for a, b in PAIRS if a in wide and b in wide]
    for (kind, draw), g in rows.groupby(["condition", "draw"]):
        wide = pd.DataFrame({arm: pathway_mean(a) for arm, a in g.groupby("arm")})
        by_draw += [dict(condition=kind, draw=draw, left=a, right=b, estimate=round(100 * (wide[a] - wide[b]).mean(), 3))
                    for a, b in PAIRS[:2] + PAIRS[8:9] if a in wide and b in wide]
    pd.DataFrame(by_seed).to_csv(out / "by_seed.csv", index=False)
    pd.DataFrame(by_draw).to_csv(out / "by_draw.csv", index=False)

    one = rows[rows.seed == C.SEEDS[0]].assign(coverage=lambda t: t.on_list / t.den, ceiling=lambda t: np.minimum(C.TOP_K, t.on_list) / t.den)
    cover = [dict(condition=kind, arm=arm, coverage=round(100 * pathway_mean(g, "coverage").mean(), 2),
                  list_ceiling=round(100 * pathway_mean(g, "ceiling").mean(), 2))
             for (kind, arm), g in one.groupby(["condition", "arm"])]
    pd.DataFrame(cover).to_csv(out / "coverage.csv", index=False)

    audits = [identity(tops, "learned", "base", "hard"), identity(tops, "learned", "base", "clean"), identity(tops, "oracle_all", "base", "hard")]
    json.dump(audits, open(out / "identity_audit.json", "w"), indent=1)

    c = contrasts.set_index(["condition", "left", "right"])
    primary, clean = c.loc[("hard", "learned", "base")], c.loc[("clean", "learned", "base")]
    room = c.loc[("hard", "oracle_all", "base")]
    decision = dict(
        primary=dict(contrast="learned minus base, hard input", estimate=primary.estimate, low=primary.low, high=primary.high,
                     passed=bool(primary.low > 0)),
        clean_safeguard=dict(contrast="learned minus base, clean input", estimate=clean.estimate, low=clean.low, high=clean.high,
                             passed=bool(clean.low > -0.5)),
        oracle_room=dict(estimate=room.estimate, low=room.low, high=room.high),
        share_of_oracle_gain_attained=round(float(primary.estimate / room.estimate), 3) if room.estimate else None,
        base_reproduces_record=bool(check["equal_hits"] == check["rows_recorded"] == check["rows_recomputed"]))
    json.dump(decision, open(out / "decision.json", "w"), indent=1)

    reliability = torch.load(work / "reliability.pt", weights_only=False)
    pd.DataFrame([dict(pathway_index=u, draw=d, input=kind, position=i, probability=round(float(v["p"].mean(0)[i]), 5), genuine=int(v["y"][i]))
                  for (u, d, kind), v in reliability.items() for i in range(len(v["y"]))]).to_csv(out / "probabilities.csv.gz", index=False)

    print(json.dumps(check))
    print(levels.to_string(index=False))
    print(contrasts.to_string(index=False))
    print(pd.DataFrame(cover).to_string(index=False))
    print(json.dumps(audits))
    print(json.dumps(decision, indent=1))
