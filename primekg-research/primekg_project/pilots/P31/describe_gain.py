"""Descriptive follow-up to P31, written after the declared results were read. It decides nothing.

Where does system B's gain over system A come from? Each hidden member in B's top 20 is either on today's list
or only on the 256-candidate list. This script counts both, counts the members that A recovered and B did not,
and reports where the newly listed members finish in B's ranking. It also reports B minus A for each clue draw.
Nothing is refitted and no network is run: today's list is recomputed from the two rules, and B's scores are
read from results/scores/.

Usage: python describe_gain.py --base /path/to/motif_stage3
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
_argv, sys.argv = sys.argv, ["p31.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(HERE))
import p31 as M  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RES = HERE / "results"


def todays_list(job: tuple[int, int, str]) -> tuple[int, int, str, np.ndarray]:
    u, draw, kind = job
    q = M.RULES[(u, draw)]
    clues = np.asarray(q["clean"] if kind == "clean" else q["context"])
    m, _ = M.S.strict_membership(u, (int(M.FOLD[u]),))
    return u, draw, kind, np.setdiff1d(M.n.old.fixed_scores(clues, m, "hard")["pool"], q["excluded"])


def main() -> None:
    jobs = [(u, d, kind) for u in M.TRAIN for d in M.DRAWS for kind in ("hard", "clean")]
    with ProcessPoolExecutor(max_workers=2) as ex:
        today = {(int(M.pk.ids[u]), d, kind): pool for u, d, kind, pool in ex.map(todays_list, jobs, chunksize=32)}
    fold = {int(M.pk.ids[u]): int(M.FOLD[u]) for u in M.TRAIN}
    old = pd.read_csv(HERE.parent / "P27a" / "results" / "scores.csv.gz")
    a_hits = old[old.arm == "evidence_by_clue"].set_index(["input", "seed", "path", "draw"]).hits
    rows, finish = [], []
    for o in range(5):
        labels = np.load(RES / "scores" / f"fold{o}_seed{M.SEEDS[0]}.npz")
        for seed in M.SEEDS:
            scores = np.load(RES / "scores" / f"fold{o}_seed{seed}.npz")
            for (path, draw, kind), pool in today.items():
                if fold[path] != o:
                    continue
                ids, y = labels[f"labels|{kind}|{path}|{draw}"]
                s = scores[f"B|{kind}|{path}|{draw}"]
                order = np.lexsort((M.pk.tie[ids], -s))
                position = np.empty(len(ids), int)
                position[order] = np.arange(len(ids))
                old_member, new_member = (y == 1) & np.isin(ids, pool), (y == 1) & ~np.isin(ids, pool)
                assert np.isin(pool, ids).all()
                rows.append(dict(input=kind, seed=seed, path=path, draw=draw, a_hits=int(a_hits.loc[(kind, seed, path, draw)]), b_hits_on_todays_list=int((position[old_member] < 20).sum()),
                                 b_hits_newly_listed=int((position[new_member] < 20).sum()), members_on_todays_list=int(old_member.sum()), members_newly_listed=int(new_member.sum())))
                finish += [(kind, int(p)) for p in position[new_member]]
    t = pd.DataFrame(rows)
    t.to_csv(RES / "descriptive_hits.csv.gz", index=False)
    f = pd.DataFrame(finish, columns=["input", "position"])
    out = {}
    for kind in ("hard", "clean"):
        k, fk = t[t.input == kind], f[f.input == kind].position
        out[kind] = dict(
            a_hits=int(k.a_hits.sum()), b_hits=int((k.b_hits_on_todays_list + k.b_hits_newly_listed).sum()),
            b_hits_from_newly_listed_members=int(k.b_hits_newly_listed.sum()), a_hits_not_kept_by_b=int((k.a_hits - k.b_hits_on_todays_list).sum()),
            members_on_todays_list=int(k.members_on_todays_list.sum()), members_newly_listed=int(k.members_newly_listed.sum()),
            share_of_members_on_todays_list_in_a_top20=float(k.a_hits.sum() / k.members_on_todays_list.sum()),
            share_of_newly_listed_members_in_b_top20=float((fk < 20).mean()), share_of_newly_listed_members_in_b_top50=float((fk < 50).mean()),
            share_of_newly_listed_members_in_b_top100=float((fk < 100).mean()), median_position_of_newly_listed_members=float(fk.median() + 1))
    d = pd.read_csv(RES / "query_scores.csv.gz")
    b = d[d.system == "B"].merge(old[old.arm == "evidence_by_clue"][["input", "seed", "path", "draw", "hits"]], on=["input", "seed", "path", "draw"], suffixes=("", "_a"))
    b["difference"] = (b.hits - b.hits_a) / b.hidden
    out["b_minus_a_by_clue_draw"] = {kind: {str(draw): float(g.groupby("path").difference.mean().mean()) for draw, g in b[b.input == kind].groupby("draw")} for kind in ("hard", "clean")}
    out["note"] = "Descriptive, computed after the declared results were read. Counts are summed over pathways, four clue draws and three seeds."
    (RES / "descriptive.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
