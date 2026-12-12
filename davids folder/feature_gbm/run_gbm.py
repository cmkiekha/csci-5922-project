#%% [markdown]
# # How much is learnable? Gradient boosting on hand-built features, same held-out fold as the baseline
#
# Uses only the data already in the project: protein-protein interactions, protein-pathway memberships (masked per
# query exactly like the baseline) and protein-function links. For every candidate of every query we build ~65
# features (its GNN score, the two rule scores, path counts to each clue, decoy-aware versions, links to the other
# candidates, ...) and train a gradient-boosted tree model to say "member or not". Its scores rank the candidates
# and Recall@20 is computed exactly as in the baseline.
#
# Fair use of the GNN score: the baseline's MOTIF was trained on folds 1-4, so its scores on those queries are
# over-confident. The booster is therefore trained on cross-fitted GNN scores: for each training fold f, a MOTIF
# fine-tuned without folds 0 and f (same recipe as the baseline) scores fold f. Test queries (fold 0) use the
# baseline's own weights, so arm "GNN score alone" is the baseline itself.
#
# Run ../baseline_gnn/run_baseline.py first: the test queries are scored with its saved weights.
# Run in VS Code with "Run Cells Below", or `python run_gbm.py`. First run about 30 minutes, later runs ~1 minute.

#%% Settings
FOLD = 0
SEED = 11
WORKERS = 8
REBUILD = False   # False: reuse the saved feature tables in results/

#%% Imports and data
import json
import functools
print = functools.partial(print, flush=True)  # show results immediately, even when output goes to a file
import sys
import time
from pathlib import Path

try:
    HERE = Path(__file__).resolve().parent
except NameError:  # interactive kernel
    HERE = Path.cwd()
    if not (HERE / "gbm_lib.py").exists():
        HERE = next(p for p in Path.cwd().rglob("gbm_lib.py")).parent
sys.path.insert(0, str(HERE))

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import HistGradientBoostingClassifier

import gbm_lib as G
from gbm_lib import B, C, L, data, log
from pathway_completion.evaluate import recall_at_k, summarize

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
BASELINE_WEIGHTS = HERE.parent / "baseline_gnn" / "results" / f"motif_finetuned_fold{FOLD}_seed{SEED}.pt"
TABLES = OUT / f"features_fold{FOLD}_seed{SEED}.pt"
torch.set_num_threads(1)
kg = data.load()
NAMES = G.names()

#%% Step 1: feature tables (training folds with cross-fitted GNN scores; held-out fold with the baseline GNN)
t0 = time.time()
queries = data.training_queries(kg)
others = sorted({kg.folds[u] for u, _ in queries} - {FOLD})
if TABLES.exists() and not REBUILD:
    tables = torch.load(TABLES, weights_only=False)
    log(f"Loaded saved feature tables {TABLES.name} (set REBUILD = True to rebuild)")
else:
    tables = {"train": [], "test": []}
    for f in others:
        held = tuple(sorted((FOLD, f)))
        log(f"Inner fold {f}: building {len(queries) - sum(kg.folds[u] == FOLD for u, _ in queries)} query graphs "
            f"with folds {held} deleted")
        rows = L.build_rows([(u, d, held) for u, d in queries if kg.folds[u] != FOLD], WORKERS)
        weights = OUT / f"motif_inner_held{FOLD}{f}_seed{SEED}.pt"
        if weights.exists():
            net = B.Ranker("motif", SEED, "partial")
            net.load_state_dict(torch.load(weights, weights_only=True))
            net.eval()
        else:
            fit_rows = [r for r in rows if kg.folds[int(np.flatnonzero(kg.ids == r["path"])[0])] != f]
            by_draw = {d: [r for r in fit_rows if r["draw"] == d] for d in C.TRAIN_DRAWS}
            net, _ = B.fine_tune("motif", SEED, lambda d: by_draw[d], "partial")
            torch.save(net.state_dict(), weights)
        score_rows = [r for r in rows if kg.folds[int(np.flatnonzero(kg.ids == r["path"])[0])] == f]
        for r, s in zip(score_rows, G.motif_scores(net, score_rows)):
            tables["train"].append(dict(G.query_features(kg, r, s, held), fold=f))
        del rows
        log(f"  inner fold {f} done ({time.time() - t0:.0f}s so far)")
    held = (FOLD,)
    log("Held-out fold: building query graphs")
    rows = L.build_rows([(u, d, held) for u, d in queries if kg.folds[u] == FOLD], WORKERS)
    net = B.Ranker("motif", SEED, "partial")
    net.load_state_dict(torch.load(BASELINE_WEIGHTS, weights_only=True))
    net.eval()
    for r, s in zip(rows, G.motif_scores(net, rows)):
        tables["test"].append(dict(G.query_features(kg, r, s, held), fold=FOLD))
    del rows
    torch.save(tables, TABLES)
    log(f"Feature tables built in {time.time() - t0:.0f}s")
train, test = tables["train"], tables["test"]
log(f"{len(train)} training queries, {len(test)} held-out queries, {len(NAMES)} features")

#%% Step 2: gradient boosting, several feature sets
def stack(qs, cols, oracle=False):
    idx = [NAMES.index(c) for c in cols]
    x = np.vstack([np.column_stack([q["x"][:, idx]] + ([q["oracle"]] if oracle else [])) for q in qs])
    return x, np.concatenate([q["y"] for q in qs])


def fit_and_score(cols, oracle=False):
    x, y = stack(train, cols, oracle)
    model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=50,
                                           l2_regularization=1.0, random_state=SEED)
    model.fit(x, y)
    out = []
    for q in test:
        xq, _ = stack([q], cols, oracle)
        hits, recall = recall_at_k(model.predict_proba(xq)[:, 1], q["tie"], q["y"], q["den"])
        out.append(dict(path=q["path"], group=q["group"], draw=q["draw"], hits=hits, recall=recall))
    return model, out


groups = list(dict.fromkeys(G.GROUPS.values()))
ARMS = {
    "GNN score alone (BASELINE)": None,
    "Boosting: GNN score only": [c for c in NAMES if G.GROUPS[c] == "GNN (fine-tuned MOTIF)"],
    "Boosting: GNN + rules": [c for c in NAMES if G.GROUPS[c] in ("GNN (fine-tuned MOTIF)", "fixed rules")],
    "Boosting: all features except GNN": [c for c in NAMES if G.GROUPS[c] != "GNN (fine-tuned MOTIF)"],
    "Boosting: all features": NAMES,
}
for g in groups[1:]:  # leave one group out, to see what each group adds on top of everything else
    ARMS[f"Boosting: all but {g}"] = [c for c in NAMES if G.GROUPS[c] != g]
ARMS["ORACLE: all features + true decoy"] = NAMES

records = []
for arm, cols in ARMS.items():
    t1 = time.time()
    if cols is None:
        out = []
        for q in test:
            hits, recall = recall_at_k(q["x"][:, NAMES.index("motif_z")], q["tie"], q["y"], q["den"])
            out.append(dict(path=q["path"], group=q["group"], draw=q["draw"], hits=hits, recall=recall))
    else:
        model, out = fit_and_score(cols, oracle=arm.startswith("ORACLE"))
        if arm == "Boosting: all features":
            full_model = model
    records += [dict(r, arm=arm) for r in out]
    log(f"  {arm}: {time.time() - t1:.0f}s")
df = pd.DataFrame(records)
df.to_csv(OUT / f"per_query_fold{FOLD}_seed{SEED}.csv", index=False)

#%% Results
BASE = "GNN score alone (BASELINE)"
levels, contrasts = summarize(df, [(a, BASE) for a in ARMS if a != BASE] +
                              [("Boosting: all features", a) for a in ARMS if a.startswith("Boosting: all but")])
detect = np.mean([q["suspect_is_decoy"] for q in test]) * 100

print("=" * 88)
print(f"RESULTS  held-out fold {FOLD}, seed {SEED}, hard input, Recall@20")
print("=" * 88)
for r in levels.itertuples():
    print(f"    {r.arm:<52} {r.estimate:6.2f}%   (95% CI {r.low:.1f} to {r.high:.1f})")
print("\n  Difference, percentage points (95% CI, resampling pathway groups):")
for r in contrasts.itertuples():
    print(f"    {r.left:<52} vs {r.right[:22]:<22} {r.estimate:+6.2f}   ({r.low:+.2f} to {r.high:+.2f})")
print(f"\n  Clue least linked to the other four is the real decoy in {detect:.1f}% of held-out queries (chance 20%)")

# which single features does the full model lean on? (drop in held-out Recall@20 when a feature is shuffled)
rng = np.random.default_rng(SEED)


def recall_with(perm_col=None):
    vals = []
    for q in test:
        x = q["x"].copy()
        if perm_col is not None:
            x[:, perm_col] = rng.permutation(x[:, perm_col])
        vals.append(recall_at_k(full_model.predict_proba(x)[:, 1], q["tie"], q["y"], q["den"])[1])
    return np.mean(vals) * 100
ref = recall_with()
imp = sorted(((ref - recall_with(i), c) for i, c in enumerate(NAMES)), reverse=True)
print("\n  Top 12 single features (Recall@20 lost when that feature is shuffled within each query):")
for d, c in imp[:12]:
    print(f"    {c:<28} {G.GROUPS[c]:<32} {d:+.2f}")

summary = {"fold": FOLD, "seed": SEED, "train_queries": len(train), "test_queries": len(test),
           "recall_at_20_percent": {r.arm: dict(estimate=r.estimate, low=r.low, high=r.high) for r in levels.itertuples()},
           "differences_points": [dict(left=r.left, right=r.right, estimate=r.estimate, low=r.low, high=r.high)
                                  for r in contrasts.itertuples()],
           "suspect_is_decoy_percent": round(float(detect), 1),
           "feature_importance_points": {c: round(float(d), 3) for d, c in imp}}
(OUT / f"summary_fold{FOLD}_seed{SEED}.json").write_text(json.dumps(summary, indent=2))
log(f"Saved results to {OUT}")
