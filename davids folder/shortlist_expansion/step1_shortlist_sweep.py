#%% [markdown]
# # Step 1: how many hidden members reach the shortlist? (no GNN, a few minutes)
#
# For every query, build the shortlist several ways and at several sizes, and count the fraction of hidden members
# it contains ("shortlist recall"). The GNN can only pick proteins that are on the shortlist, so this is the
# ceiling on what it can find.
#
# Fold 1 is used to CHOOSE the method (so fold 0, the test fold, is not used for the choice); fold 0 is reported
# to confirm. Each fold is saved as soon as it finishes, so a stopped run picks up where it left off.
#
# Run: `python step1_shortlist_sweep.py` (or "Run Cells Below" in VS Code).

#%% Settings
FOLDS = (1, 0)                    # fold 1 = choose, fold 0 = confirm (the baseline's test fold)
SIZES = (117, 150, 200, 250, 300) # shortlist sizes; 117 is the baseline's average size

#%% Imports
import json
import sys
from pathlib import Path

try:
    HERE = Path(__file__).resolve().parent
except NameError:
    HERE = Path.cwd()
    if not (HERE / "shortlist_lib.py").exists():
        HERE = next(p for p in Path.cwd().rglob("shortlist_lib.py")).parent
sys.path.insert(0, str(HERE))

import numpy as np
import pandas as pd

import shortlist_lib as S
from shortlist_lib import C, data, retrieval

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
kg = data.load()


def sweep(fold):
    held = (fold,)
    jobs = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == fold]
    recs = []
    for i, (u, draw) in enumerate(jobs):
        q = data.make_query(kg, u, draw, "hard")
        m = kg.masked_membership(u, held)
        hidden = np.setdiff1d(q.truth, q.excluded)  # members the model is asked to find
        base = dict(path=int(kg.ids[u]), group=int(kg.groups[u]), draw=draw, hidden=len(hidden))
        # The baseline's exact list (top 64 vote + top 64 walk), for reference.
        pool = retrieval.retrieve(kg, q.clues, m)["pool"]
        recs.append(dict(base, method="baseline list (exact)", size=len(pool), found=int(np.isin(hidden, pool).sum())))
        scores, d = S.all_rules(kg, q.clues, m)
        base["decoy_guess_right"] = int(d == q.replaced)
        for name, rules in S.METHODS.items():
            ranked = S.ranking(kg, scores, rules, q.clues)
            for n in SIZES:
                pool = ranked[:n]
                recs.append(dict(base, method=name, size=n, found=int(np.isin(hidden, pool).sum())))
        if (i + 1) % 100 == 0:
            S.log(f"  fold {fold}: {i + 1} of {len(jobs)} queries")
    return pd.DataFrame(recs)


#%% Run (resumable: a finished fold is read back from disk)
frames = []
for fold in FOLDS:
    f = OUT / f"shortlist_sweep_fold{fold}.csv"
    if f.exists():
        S.log(f"fold {fold}: reusing {f.name}")
    else:
        S.log(f"fold {fold}: measuring shortlists")
        sweep(fold).to_csv(f, index=False)
    frames.append(pd.read_csv(f).assign(fold=fold))
df = pd.concat(frames)
df["coverage"] = df.found / df.hidden
df["ceiling"] = np.minimum(df.found, C.TOP_K) / df.hidden

#%% Results: shortlist recall (%), each pathway counted equally
df["size_label"] = df["size"].astype(str)
df.loc[df.method == "baseline list (exact)", "size_label"] = "~117 (exact)"
per_path = df.groupby(["fold", "method", "size_label", "path"])[["coverage", "ceiling"]].mean()
table = per_path.groupby(["fold", "method", "size_label"]).mean().mul(100).round(2).reset_index()
table.to_csv(OUT / "shortlist_sweep_summary.csv", index=False)
cols = ["~117 (exact)"] + [str(n) for n in SIZES]
for fold in FOLDS:
    t = table[table.fold == fold].pivot(index="method", columns="size_label", values="coverage").reindex(columns=cols)
    print("=" * 96)
    print(f"Fold {fold}{' (used to choose)' if fold == FOLDS[0] else ' (test fold, confirm only)'}: "
          "% of hidden members on the shortlist, by shortlist size")
    print("=" * 96)
    print(t.to_string(na_rep="-"))
dg = df[df.method != "baseline list (exact)"].drop_duplicates(["fold", "path", "draw"])
print("\nDecoy guessed right (% of queries):", dg.groupby("fold").decoy_guess_right.mean().mul(100).round(1).to_dict(),
      " (random guess = 20%)")

#%% Choice: best method on fold 1 at each size
choose = table[(table.fold == FOLDS[0]) & (table.method != "baseline list (exact)")]
best = choose.loc[choose.groupby("size_label").coverage.idxmax(), ["size_label", "method", "coverage"]]
print("\nBest method on fold", FOLDS[0], "at each size:\n" + best.to_string(index=False))
(OUT / "shortlist_choice.json").write_text(json.dumps(best.to_dict("records"), indent=2))
