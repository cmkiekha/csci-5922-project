"""Identity-level audit of the wider list on all four clue draws, hard and clean input.

Follow-up to audit_identities.py, which covered clue draw 20 only because system A's per-candidate scores had
been saved for that draw alone. This script takes both lists' scores from the refactored package's strict run
(`primekg-pathway-completion/cache/crossfit/`), refits the 15 path-evidence scorers exactly as the package's
`motif_rules_evidence` arm does, and compares the identities of the hidden members in the top 20 of
system A (today's list) and system B (256-candidate list). Descriptive; decides nothing.

Usage: python audit_identities_all_draws.py PACKAGE_DIR
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE, PACKAGE = Path(__file__).resolve().parent, Path(sys.argv[1]).resolve()
sys.path.insert(0, str(PACKAGE))
from pathway_completion import config as C, evidence, pipeline  # noqa: E402

SOURCES = ("motif", "vote", "walk")


def members_in_top20(r: dict, score: np.ndarray) -> tuple[set, np.ndarray, np.ndarray]:
    ids = r["pool"][r["vis"]]
    top = np.lexsort((r["tie"], -np.asarray(score, dtype=np.float64)))[:C.TOP_K]
    return set(ids[top][r["target"][top]].tolist()), ids, ids[top][~r["target"][top]]


def one(job: tuple[int, int]) -> list[dict]:
    outer, k = job
    seed, recs = C.SEEDS[k], pipeline._STATE["train"]
    table = lambda r: pipeline._table(r, SOURCES, seed)  # noqa: E731
    inner = [r for j in range(C.FOLDS) if j != outer for r in recs[tuple(sorted((j, outer)))]["hard"] if r["fold"] == j]
    scorer = evidence.fit([table(r) for r in inner], [evidence.scale(r["evidence"]) for r in inner], [r["target"] for r in inner], seed)
    score = lambda r: scorer(table(r), evidence.scale(r["evidence"]))  # noqa: E731
    out = []
    for condition in ("hard", "clean"):
        for a, b in zip(recs[(outer,)][condition], recs[(outer,)][condition + "_wide"]):
            assert (a["u"], a["draw"]) == (b["u"], b["draw"])
            hit_a, list_a, _ = members_in_top20(a, score(a))
            hit_b, list_b, other_b = members_in_top20(b, score(b))
            assert set(list_a.tolist()) <= set(list_b.tolist())
            gained = hit_b - hit_a
            out.append(dict(condition=condition, seed=seed, fold=outer, path=a["path"], group=a["group"], draw=a["draw"], hidden=a["den"], hits_a=len(hit_a), hits_b=len(hit_b),
                            kept=len(hit_a & hit_b), lost=len(hit_a - hit_b), gained_from_todays_list=len(gained & set(list_a.tolist())), gained_from_newly_listed=len(gained - set(list_a.tolist())),
                            top20_b_newly_listed_nonmembers=int((~np.isin(other_b, list_a)).sum())))
    return out


def main() -> None:
    pipeline._STATE["train"] = pipeline._load_crossfit()
    with ProcessPoolExecutor(max_workers=2) as ex:
        rows = [r for part in ex.map(one, [(o, k) for o in range(C.FOLDS) for k in range(len(C.SEEDS))]) for r in part]
    t = pd.DataFrame(rows)
    recorded = pd.read_csv(PACKAGE / "results" / "recorded" / "crossval_strict_rows.csv.gz").set_index(["arm", "condition", "seed", "path", "draw"]).hits
    check = t.set_index(["condition", "seed", "path", "draw"])
    same_a = int((check.hits_a.to_numpy() == recorded.loc["motif_rules_evidence"].reindex(check.index).to_numpy()).sum())
    same_b = int((check.hits_b.to_numpy() == recorded.loc["motif_rules_evidence_256"].reindex(check.index).to_numpy()).sum())
    t.to_csv(HERE / "results" / "identity_audit_all_draws.csv.gz", index=False)
    counts = ["hidden", "hits_a", "hits_b", "kept", "lost", "gained_from_todays_list", "gained_from_newly_listed", "top20_b_newly_listed_nonmembers"]
    macro = lambda g, col: float(100 * (g[col] / g.hidden).groupby(g.path).mean().mean())  # noqa: E731
    out = dict(scope="746 training pathways, four clue draws, three seeds; A = today's list, B = 256-candidate rule list, same path-evidence scorer; scores from the refactored package's strict run",
               rows=len(t), hit_counts_equal_to_recorded=dict(system_a=same_a, system_b=same_b))
    for condition, g in t.groupby("condition"):
        total = g[counts].sum()
        assert total.hits_b - total.hits_a == total.gained_from_todays_list + total.gained_from_newly_listed - total.lost
        out[condition] = dict(counts={k: int(v) for k, v in total.items()}, net_change_in_hits=int(total.hits_b - total.hits_a),
                              recall_points=dict(lost=-macro(g, "lost"), gained_from_todays_list=macro(g, "gained_from_todays_list"), gained_from_newly_listed=macro(g, "gained_from_newly_listed"),
                                                 net=macro(g, "hits_b") - macro(g, "hits_a")),
                              by_draw={str(d): dict(lost=int(x.lost.sum()), gained_from_todays_list=int(x.gained_from_todays_list.sum()), gained_from_newly_listed=int(x.gained_from_newly_listed.sum()),
                                                    net=int((x.hits_b - x.hits_a).sum())) for d, x in g.groupby("draw")},
                              newly_listed_proteins_in_b_top20=dict(members=int(total.gained_from_newly_listed), nonmembers=int(total.top20_b_newly_listed_nonmembers)))
    (HERE / "results" / "identity_audit_all_draws.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
