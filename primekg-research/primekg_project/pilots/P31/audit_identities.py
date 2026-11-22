"""Identity-level audit of the wider list's gains and losses, written after an external review of P31.

describe_gain.py reported a net figure: A's hits minus B's hits among members on today's list. This script
compares identities. For each query and seed it takes the hidden members in A's top 20 and in B's top 20 and
counts those kept, lost, gained from today's list and gained from the newly listed proteins.
It reads the scores P30 saved (clue draw 20, hard input, three seeds): `today` is system A and `rule_256` is
system B. Nothing is recomputed. Descriptive; decides nothing.

Usage: python audit_identities.py --base /path/to/motif_stage3
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

SEEDS, TOP = (11, 17, 31), 20
scores = np.load(HERE.parent / "P30" / "results" / "stage_c_scores.npz")
queries = [q for q in torch.load(BASE / "p30_cache" / "lists.pt", weights_only=False) if q["draw"] == 20]
assert len(queries) == len(pk.train) and not {int(pk.ids[q["u"]]) for q in queries} & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))


def top20(key: str) -> tuple[np.ndarray, np.ndarray]:
    pool, s = scores[key]
    pool = pool.astype(int)
    return pool, pool[np.lexsort((pk.tie[pool], -s))][:TOP]


rows = []
for q in queries:
    path, hidden = int(pk.ids[q["u"]]), np.asarray(q["hidden"])
    for seed in SEEDS:
        list_a, top_a = top20(f"{path}|today|{seed}")
        list_b, top_b = top20(f"{path}|rule_256|{seed}")
        assert np.isin(list_a, list_b).all()
        hit_a, hit_b = np.intersect1d(top_a, hidden), np.intersect1d(top_b, hidden)
        gained = np.setdiff1d(hit_b, hit_a)
        rows.append(dict(path=path, group=int(pk.groups[q["u"]]), seed=seed, hidden=len(hidden), hits_a=len(hit_a), hits_b=len(hit_b), kept=len(np.intersect1d(hit_a, hit_b)),
                         lost=len(np.setdiff1d(hit_a, hit_b)), gained_from_todays_list=int(np.isin(gained, list_a).sum()), gained_from_newly_listed=int((~np.isin(gained, list_a)).sum()),
                         top20_b_newly_listed_members=int((np.isin(top_b, hidden) & ~np.isin(top_b, list_a)).sum()), top20_b_newly_listed_nonmembers=int((~np.isin(top_b, hidden) & ~np.isin(top_b, list_a)).sum())))
t = pd.DataFrame(rows)
t.to_csv(HERE / "results" / "identity_audit.csv.gz", index=False)
total = t.drop(columns=["path", "group", "seed"]).sum()
assert total.hits_b - total.hits_a == total.gained_from_todays_list + total.gained_from_newly_listed - total.lost
macro = lambda col: float((t[col] / t.hidden).groupby(t.path).mean().mean())  # noqa: E731
out = dict(scope="clue draw 20, hard input, three seeds, 746 training pathways; system A = today's list, system B = 256-candidate rule list, same frozen scorer",
           counts={k: int(v) for k, v in total.items()},
           net_change_in_hits=int(total.hits_b - total.hits_a),
           net_reduction_among_todays_list_members=int(total.lost - total.gained_from_todays_list),
           recall_points=dict(lost=100 * macro("lost"), gained_from_todays_list=100 * macro("gained_from_todays_list"), gained_from_newly_listed=100 * macro("gained_from_newly_listed"),
                              net=100 * (macro("hits_b") - macro("hits_a"))),
           share_of_top20_slots_in_b=dict(newly_listed_members=float(total.top20_b_newly_listed_members / (TOP * len(t))), newly_listed_nonmembers=float(total.top20_b_newly_listed_nonmembers / (TOP * len(t)))),
           note="Descriptive, from scores saved by P30. A member is 'lost' if it is in A's top 20 and not in B's, and 'gained' if the reverse.")
(HERE / "results" / "identity_audit.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
