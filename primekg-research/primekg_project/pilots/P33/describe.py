"""P33, exploratory (not declared in the plan): what the removal and learned arms did, query by query.

    python describe.py <package directory>
Differences are per-query Recall@20 in points, averaged over seeds and then over queries (not the pathway macro).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from pathway_completion import data  # noqa: E402

HERE = Path(__file__).resolve().parent / "results"
kg = data.load()
rows = pd.read_csv(HERE / "query_rows.csv.gz")
pr = pd.read_csv(HERE / "probabilities.csv.gz")
pr["path"] = [int(kg.ids[u]) for u in pr.pathway_index]
q = rows.groupby(["condition", "path", "draw", "arm"]).recall.mean().unstack("arm") * 100
info = []
for (kind, path, draw), g in pr.groupby(["input", "path", "draw"]):
    low = g.loc[g.probability.idxmin()]
    info.append(dict(condition=kind, path=path, draw=draw, lowest_probability=low.probability, lowest_is_substitute=bool(low.genuine == 0),
                     substitute_probability=float(g[g.genuine == 0].probability.iloc[0]) if kind == "hard" else np.nan))
t = q.join(pd.DataFrame(info).set_index(["condition", "path", "draw"]))
t["action"] = np.where(t.lowest_probability >= 0.5, "nothing removed", np.where(t.lowest_is_substitute, "substitute removed", "genuine input removed"))
out = {}
for kind in ("hard", "clean"):
    g = t.loc[kind]
    out[f"removal_{kind}"] = [dict(action=a, queries=len(x), share=round(len(x) / len(g), 4), removal_minus_base=round((x.removal - x.base).mean(), 3),
                                   learned_minus_base=round((x.learned - x.base).mean(), 3)) for a, x in g.groupby("action")]
h = t.loc["hard"]
out["learned_hard_by_ranking"] = [dict(lowest_is_substitute=bool(k), queries=len(x), learned_minus_base=round((x.learned - x.base).mean(), 3),
                                       oracle_all_minus_base=round((x.oracle_all - x.base).mean(), 3)) for k, x in h.groupby("lowest_is_substitute")]
h = h.assign(band=pd.cut(h.substitute_probability, [0, 0.25, 0.5, 0.75, 0.9, 1.0]))
out["learned_hard_by_substitute_probability"] = [dict(substitute_probability=str(k), queries=len(x), learned_minus_base=round((x.learned - x.base).mean(), 3),
                                                      oracle_all_minus_base=round((x.oracle_all - x.base).mean(), 3)) for k, x in h.groupby("band", observed=True)]
c = t.loc["clean"]
c = c.assign(band=pd.cut(c.lowest_probability, [0, 0.5, 0.75, 0.9, 1.0]))
out["learned_clean_by_lowest_probability"] = [dict(lowest_probability=str(k), queries=len(x), learned_minus_base=round((x.learned - x.base).mean(), 3),
                                                   shuffled_minus_base=round((x.shuffled - x.base).mean(), 3)) for k, x in c.groupby("band", observed=True)]
r = out["removal_hard"]
gain = next(x["removal_minus_base"] for x in r if x["action"] == "substitute removed")
loss = -next(x["removal_minus_base"] for x in r if x["action"] == "genuine input removed")
out["removal_break_even_precision_hard"] = round(loss / (gain + loss), 3)
json.dump(out, open(HERE / "exploratory_breakdown.json", "w"), indent=1)
print(json.dumps(out, indent=1))
