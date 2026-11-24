"""P33 amendment 1: score change under input reordering, with and without weights.  Usage: python gate4_diagnosis.py <package directory>"""
import sys, json, numpy as np
from dataclasses import replace
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.argv = ["p33.py", sys.argv[1], "x"]
sys.path.insert(0, str(HERE))
import p33
from p33 import *
p33._init(); kg = p33._S["kg"]; held = (0,); p33._nets(held)
queries = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == 0][:40]
rng = np.random.default_rng(33); out = {"ones": [], "random": []}; same_top = {"ones": 0, "random": 0}; n = 0
for u, draw in queries:
    m, q = kg.masked_membership(u, held), data.make_query(kg, u, draw, "hard")
    w, perm = rng.uniform(0.05, 1.0, 5), rng.permutation(5)
    for name, ww in (("ones", ONES), ("random", w)):
        a = answer(kg, q, m, held, ww, ww, ww, {}); b = answer(kg, replace(q, clues=q.clues[perm]), m, held, ww[perm], ww[perm], ww[perm], {})
        for s in C.SEEDS:
            d = np.abs(a["final"][s] - b["final"][s]).max(); out[name].append((d, d / a["final"][s].std(), np.abs(a["motif"][s] - b["motif"][s]).max()))
            ta = set(np.lexsort((a["tie"], -a["final"][s].astype(np.float64)))[:20]); tb = set(np.lexsort((b["tie"], -b["final"][s].astype(np.float64)))[:20])
            same_top[name] += int(ta == tb)
    n += 3
res = {k: dict(largest_abs=float(max(x[0] for x in v)), largest_relative_to_score_sd=float(max(x[1] for x in v)), largest_motif_abs=float(max(x[2] for x in v)), identical_top20=[same_top[k], n]) for k, v in out.items()}
print(json.dumps(res, indent=1))
json.dump(res, open(HERE / "results" / "gate4_diagnosis.json", "w"), indent=1)
