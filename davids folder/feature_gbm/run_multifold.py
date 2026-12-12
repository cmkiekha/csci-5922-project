#%% [markdown]
# # Is the boosting gain real? Every held-out fold, three seeds
#
# `run_gbm.py` tried many feature sets on fold 0, seed 11. Picking the best of many arms on one fold can look good
# by luck. This script tests ONE model chosen in advance, "Boosting: all features" (all 65 features, same settings),
# against the baseline GNN on all 5 held-out folds and 3 seeds (15 runs). The ORACLE arm (told the true decoy)
# is kept only as a ceiling.
#
# For every held-out fold F and seed s, exactly as in run_gbm.py:
#   - Baseline: MOTIF fine-tuned on the other 4 folds with seed s (same recipe as ../baseline_gnn).
#   - Boosting is trained on the other 4 folds. Each training fold f gets its GNN score from a MOTIF fine-tuned
#     without folds F and f (cross-fitting), so the booster never sees an over-confident GNN score.
#   - Both are scored on fold F with Recall@20, and compared query by query.
# A MOTIF trained without folds {a, b} serves both fold a's and fold b's runs, so 10 pair models per seed are enough.
#
# Run with `python run_multifold.py`. It saves as it goes: if the laptop sleeps or you stop it, just run it again and it
# picks up where it stopped (finished folds take seconds). Results for each fold print as soon as that fold is done.
# Time on a laptop: roughly 45 minutes per held-out fold with 3 seeds; each extra seed adds about 10 minutes per fold.
# To split it over several sittings, list only some folds in FOLDS (e.g. FOLDS = (1, 2)); the pooled summary at the
# end covers the folds in FOLDS.

#%% Settings
FOLDS = (0, 1, 2, 3, 4)   # held-out folds to test this time
SEEDS = (11, 17, 31)      # the seeds the team's recorded runs used; at most 4 (laptop-friendly)
WORKERS = 8
QUICK = False          # True: tiny smoke test (a few queries per fold, written to results/multi_quick)

assert 1 <= len(SEEDS) <= 4, "use at most 4 seeds (each seed adds training time on every fold)"
ALL_FOLDS = (0, 1, 2, 3, 4)   # the project's 5 folds (training always uses all the other folds)

#%% Imports and data
import itertools
import json
import functools
print = functools.partial(print, flush=True)  # show results immediately, even when output goes to a file
import shutil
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
from pathway_completion import fusion
from pathway_completion.evaluate import recall_at_k, summarize

OUT = HERE / "results" / ("multi_quick" if QUICK else "multi")   # large (~500 MB of feature tables); kept out of git by feature_gbm/.gitignore
OUT.mkdir(parents=True, exist_ok=True)
OLD = HERE / "results"
BASELINE_DIR = HERE.parent / "baseline_gnn" / "results"
torch.set_num_threads(1)
kg = data.load()
NAMES = G.names()
queries = data.training_queries(kg)
fold_of = {u: int(kg.folds[u]) for u, _ in queries}
if QUICK:  # 3 pathways per fold, and no reuse of the full run's weights
    keep = {u for f in FOLDS for u in sorted({u for u, _ in queries if fold_of[u] == f})[:3]}
    queries = [(u, d) for u, d in queries if u in keep]
    OLD = BASELINE_DIR = OUT
BASE, BOOST, ORACLE = "GNN score alone (BASELINE)", "Boosting: all features", "ORACLE: all features + true decoy"


def jobs(folds, held):
    return [(u, d, held) for u, d in queries if fold_of[u] in folds]


def fine_tune(rows, seed, path):
    """Same recipe as the baseline. Reuses saved weights when they exist."""
    net = B.Ranker("motif", seed, "partial")
    if path.exists():
        net.load_state_dict(torch.load(path, weights_only=True))
        return net.eval()
    by_draw = {d: [r for r in rows if r["draw"] == d] for d in C.TRAIN_DRAWS}
    net, _ = B.fine_tune("motif", seed, lambda d: by_draw[d], "partial")
    torch.save(net.state_dict(), path)
    return net


def featurize(rows, nets, held):
    """Seed-independent features once per query, plus each seed's raw GNN scores (the GNN columns are rebuilt later)."""
    feats, motif = [], {s: [] for s in nets}
    scores = {s: G.motif_scores(net, rows) for s, net in nets.items()}
    for i, r in enumerate(rows):
        vis = np.flatnonzero(r["visible"])
        feats.append(G.query_features(kg, r, scores[SEEDS[0]][i], held) | {"fold": fold_of[int(np.flatnonzero(kg.ids == r["path"])[0])]})
        for s in nets:
            motif[s].append(scores[s][i][vis].astype(np.float32))
    return feats, motif


def with_seed(feats, motif):
    """Feature tables with the GNN columns (motif_z, motif_rank) taken from one seed's model."""
    out = []
    for q, s in zip(feats, motif):
        x = q["x"].copy()
        x[:, :2] = fusion.features({"motif": s}, ("motif",), q["tie"])
        out.append(dict(q, x=x))
    return out


#%% Step 1: one MOTIF per pair of held-out folds {a, b} and seed, trained on the other three folds
def pair_file(a, b):
    return OUT / f"pair{a}{b}_features.pt"


def pair_weights(a, b, s):
    old = OLD / f"motif_inner_held{a}{b}_seed{s}.pt"   # made by run_gbm.py (fold 0, seed 11)
    return old if old.exists() else OUT / f"motif_held{a}{b}_seed{s}.pt"


def build_pair(a, b):
    held = (a, b)
    rest = [f for f in ALL_FOLDS if f not in held]
    log(f"Pair {held}: building training graphs (folds {rest}) with folds {held} deleted")
    rows = L.build_rows(jobs(rest, held), WORKERS)
    nets = {s: fine_tune(rows, s, pair_weights(a, b, s)) for s in SEEDS}
    del rows
    log(f"Pair {held}: scoring folds {held}")
    rows = L.build_rows(jobs(held, held), WORKERS)
    feats, motif = featurize(rows, nets, held)
    del rows
    torch.save({"feats": feats, "motif": motif}, pair_file(a, b))


#%% Step 2: the baseline itself (MOTIF on the four other folds) for each held-out fold and seed
def outer_file(F):
    return OUT / f"outer{F}_features.pt"


def outer_weights(F, s):
    old = BASELINE_DIR / f"motif_finetuned_fold{F}_seed{s}.pt"   # made by ../baseline_gnn/run_baseline.py
    return old if old.exists() else OUT / f"motif_finetuned_fold{F}_seed{s}.pt"


def build_outer(F):
    held = (F,)
    log(f"Held-out fold {F}: building training graphs with fold {F} deleted")
    rows = L.build_rows(jobs([f for f in ALL_FOLDS if f != F], held), WORKERS)
    nets = {s: fine_tune(rows, s, outer_weights(F, s)) for s in SEEDS}
    del rows
    rows = L.build_rows(jobs([F], held), WORKERS)
    feats, motif = featurize(rows, nets, held)
    del rows
    torch.save({"feats": feats, "motif": motif}, outer_file(F))


#%% Step 3: baseline vs the one pre-chosen booster (plus the oracle ceiling), per fold and seed
def stack(qs, oracle=False):
    x = np.vstack([np.column_stack([q["x"]] + ([q["oracle"]] if oracle else [])) for q in qs])
    return x, np.concatenate([q["y"] for q in qs])


def score_rows(qs, scores, arm, F, s):
    out = []
    for q, sc in zip(qs, scores):
        hits, recall = recall_at_k(sc, q["tie"], q["y"], q["den"])
        out.append(dict(fold=F, seed=s, arm=arm, path=q["path"], group=q["group"], draw=q["draw"], hits=hits,
                        recall=recall))
    return out


def run_fold(F):
    test_tab = torch.load(outer_file(F), weights_only=False)
    pairs = {f: torch.load(pair_file(*sorted((F, f))), weights_only=False) for f in ALL_FOLDS if f != F}
    records = []
    for s in SEEDS:
        csv = OUT / f"per_query_fold{F}_seed{s}.csv"
        if csv.exists():
            records.append(pd.read_csv(csv))
            continue
        test = with_seed(test_tab["feats"], test_tab["motif"][s])
        train = []
        for f, t in pairs.items():
            keep = [i for i, q in enumerate(t["feats"]) if q["fold"] == f]
            train += with_seed([t["feats"][i] for i in keep], [t["motif"][s][i] for i in keep])
        out = score_rows(test, [q["x"][:, 0] for q in test], BASE, F, s)
        for arm, oracle in ((BOOST, False), (ORACLE, True)):
            t1 = time.time()
            model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                                   min_samples_leaf=50, l2_regularization=1.0, random_state=s)
            model.fit(*stack(train, oracle))
            out += score_rows(test, [model.predict_proba(stack([q], oracle)[0])[:, 1] for q in test], arm, F, s)
            log(f"  fold {F} seed {s} {arm}: {time.time() - t1:.0f}s")
        df = pd.DataFrame(out)
        df.to_csv(csv, index=False)
        records.append(df)
    return pd.concat(records)


def report(df, title):
    levels, contrasts = summarize(df, [(BOOST, BASE), (ORACLE, BASE)])
    lv = {r.arm: r for r in levels.itertuples()}
    print(f"  {title:<26} baseline {lv[BASE].estimate:6.2f}%  boosting {lv[BOOST].estimate:6.2f}%  "
          f"oracle {lv[ORACLE].estimate:6.2f}%  |  boosting - baseline "
          + "".join(f"{r.estimate:+.2f} ({r.low:+.2f} to {r.high:+.2f})" for r in contrasts.itertuples()
                    if r.left == BOOST), flush=True)
    return dict(levels=levels.to_dict("records"), differences=contrasts.to_dict("records"))


#%% Run everything, one held-out fold at a time (fold results print as soon as they are ready)
t0 = time.time()
summary, all_rows = {"folds": list(FOLDS), "seeds": list(SEEDS), "runs": {}}, []
for F in FOLDS:
    for f in ALL_FOLDS:
        if f != F and not pair_file(*sorted((F, f))).exists():
            build_pair(*sorted((F, f)))
            log(f"  ({time.time() - t0:.0f}s so far)")
    if not outer_file(F).exists():
        build_outer(F)
    df = run_fold(F)
    all_rows.append(df)
    print(f"\nHeld-out fold {F} (Recall@20, 95% CI from resampling pathway groups):", flush=True)
    for s in SEEDS:
        summary["runs"][f"fold{F}_seed{s}"] = report(df[df.seed == s], f"fold {F}, seed {s}")
    summary["runs"][f"fold{F}_all_seeds"] = report(df, f"fold {F}, 3 seeds averaged")
    log(f"  fold {F} done ({time.time() - t0:.0f}s so far)")

#%% Final results
df = pd.concat(all_rows)
df.to_csv(OUT / "per_query_all_folds.csv", index=False)
print("=" * 100)
print(f"PRE-CHOSEN TEST: '{BOOST}' vs '{BASE}', {len(FOLDS)} held-out folds x {len(SEEDS)} seeds")
print("=" * 100)
gains = []
for F, s in itertools.product(FOLDS, SEEDS):
    d = summary["runs"][f"fold{F}_seed{s}"]["differences"]
    gains.append(next(r["estimate"] for r in d if r["left"] == BOOST))
print(f"  Runs where boosting beat the baseline: {sum(g > 0 for g in gains)} of {len(gains)} "
      f"(gains from {min(gains):+.2f} to {max(gains):+.2f} points)")
print("\n  Pooled over all folds (each pathway counted once, seeds averaged):")
for s in SEEDS:
    summary[f"pooled_seed{s}"] = report(df[df.seed == s], f"all folds, seed {s}")
summary["pooled_all"] = report(df, "ALL folds and seeds")
summary["runs_with_gain"] = int(sum(g > 0 for g in gains))
summary["gains_points"] = {f"fold{F}_seed{s}": round(g, 3) for (F, s), g in zip(itertools.product(FOLDS, SEEDS), gains)}
(OUT / "summary_multifold.json").write_text(json.dumps(summary, indent=2, default=float))
log(f"Saved results to {OUT} ({time.time() - t0:.0f}s total)")
