#%% [markdown]
# # Baseline GNN for pathway completion: fine-tuned MOTIF on one held-out fold
#
# Reuses the team package in `../../pathway_completion` unchanged (same graph, splits, queries,
# candidate lists, MOTIF backbone, training recipe and Recall@20), so the result lines up with the team's
# recorded `motif_alone` baseline (strict cross-fitted evaluation).
#
# For one held-out fold of the 746 training pathways (default fold 0: 132 pathways, 528 queries):
# 1. build one query per (pathway, clue draw): 4 true members + 1 decoy, a ~115-protein candidate list chosen
#    by two fixed graph rules, and the local query graph MOTIF reads
# 2. fine-tune MOTIF's last two message-passing layers + scoring head on the other four folds
# 3. score the held-out queries: the two fixed rules fused by rank (no learning), pretrained MOTIF, fine-tuned MOTIF (THE BASELINE)
# 4. check against the team's recorded run and show one worked example
#
# Run in VS Code with "Run Cells Below" (kernel: "Python (csci5922 GNN)"), or from a terminal:
# `python run_baseline.py`.

#%% Settings
FOLD = 0        # held-out fold, 0-4
SEED = 11       # fine-tuning seed (the team's recorded runs used 11, 17, 31)
QUICK = 0       # >0: train on only this many pathways (smoke test, ~5 min). 0 = full fold, matches the team's run
WORKERS = 8     # parallel processes for building query graphs; 1 = no multiprocessing
RETRAIN = False # False: reuse saved fine-tuned weights if present (~40 s). True: rebuild + retrain (~3.5 min)

#%% Imports and data
import json
import sys
import time
from pathlib import Path

try:
    HERE = Path(__file__).resolve().parent
except NameError:  # interactive kernel
    HERE = Path.cwd()
    if not (HERE / "baseline_lib.py").exists():
        HERE = next(p for p in Path.cwd().rglob("baseline_lib.py")).parent
sys.path.insert(0, str(HERE))

import numpy as np
import pandas as pd
import torch

import baseline_lib as L
from baseline_lib import B, C, data

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
torch.set_num_threads(1)  # the team's results reproduce exactly only single-threaded

kg = data.load()
L.log("Reduced PrimeKG graph")
for k, v in L.describe(kg).items():
    print(f"    {k:<45} {v}")

#%% Queries for the held-out fold and the training folds
held = (FOLD,)
queries = data.training_queries(kg)
test_jobs = [(u, d, held) for u, d in queries if kg.folds[u] == FOLD]
train_paths = sorted({u for u, _ in queries if kg.folds[u] != FOLD})
if QUICK:
    train_paths = sorted(np.random.default_rng(0).choice(train_paths, QUICK, replace=False).tolist())
train_jobs = [(u, d, held) for u in train_paths for d in C.TRAIN_DRAWS]
L.log(f"Held-out fold {FOLD}: {len(test_jobs) // len(C.TRAIN_DRAWS)} pathways, {len(test_jobs)} queries. "
      f"Training on {len(train_paths)} pathways, {len(train_jobs)} queries.")

#%% Step 1/3: build query graphs (held-out fold's membership records deleted first)
t0 = time.time()
L.log("Building query graphs")
WEIGHTS = OUT / f"motif_finetuned_fold{FOLD}_seed{SEED}.pt"
REUSE = WEIGHTS.exists() and not RETRAIN and not QUICK
train_rows = [] if REUSE else L.build_rows(train_jobs, WORKERS)
test_rows = L.build_rows(test_jobs, WORKERS)
L.log(f"  done in {time.time() - t0:.0f}s; mean candidate list {np.mean([len(r['pool']) for r in test_rows]):.0f} proteins")

#%% Step 2/3: fine-tune MOTIF layers 5-6 + scoring head (pairwise ranking loss, AdamW)
if REUSE:
    net = B.Ranker("motif", SEED, "partial")
    net.load_state_dict(torch.load(WEIGHTS, weights_only=True))
    net.eval()
    L.log(f"Loaded saved fine-tuned weights {WEIGHTS.name} (set RETRAIN = True to train from scratch)")
else:
    t1 = time.time()
    by_draw = {d: [r for r in train_rows if r["draw"] == d] for d in C.TRAIN_DRAWS}
    net, losses = B.fine_tune("motif", SEED, lambda d: by_draw[d], "partial")
    L.log(f"Fine-tuned in {time.time() - t1:.0f}s; training loss by epoch: {', '.join(f'{x:.4f}' for x in losses)}")
    if not QUICK:
        torch.save(net.state_dict(), WEIGHTS)

#%% Step 3/3: score held-out queries
pretrained = B.Ranker("motif", SEED, "partial").eval()
records = []
with torch.no_grad():
    for row in test_rows:
        arms = {"fixed graph rules (no GNN)": row["rrf"],
                "MOTIF pretrained (not fine-tuned)": pretrained(row).numpy(),
                "MOTIF fine-tuned (BASELINE)": net(row).numpy()}
        for arm, score in arms.items():
            h, r = L.hits(score, row, kg)
            records.append(dict(arm=arm, path=row["path"], group=row["group"], draw=row["draw"],
                                hidden=row["den"], on_list=int(row["target"].sum()), hits=h, recall=r))
df = pd.DataFrame(records)
df.to_csv(OUT / f"per_query_fold{FOLD}_seed{SEED}.csv", index=False)

#%% Results
# Each pathway counts equally (average its draws first), as in the team's evaluation.
per_path = df.groupby(["arm", "path"]).recall.mean().groupby("arm").mean().mul(100)
one = df[df.arm == df.arm.iloc[0]]
ceiling = (np.minimum(one.on_list, C.TOP_K) / one.hidden).groupby(one.path).mean().mean() * 100

summary = {"fold": FOLD, "seed": SEED, "quick": QUICK, "train_pathways": len(train_paths),
           "test_queries": len(test_rows), "minutes": round((time.time() - t0) / 60, 1),
           "recall_at_20_percent": per_path.round(2).to_dict(),
           "best_possible_reordering_of_candidate_list_percent": round(float(ceiling), 2)}

recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
rec = recorded[(recorded.arm == "motif_alone") & (recorded.condition == "hard") & (recorded.fold == FOLD) & (recorded.seed == SEED)]
if len(rec) and not QUICK:
    mine = df[df.arm == "MOTIF fine-tuned (BASELINE)"].merge(rec, on=["path", "draw"], suffixes=("", "_recorded"))
    summary["check_against_team_recorded_run"] = {
        "queries_compared": len(mine),
        "identical_hit_counts": int((mine.hits == mine.hits_recorded).sum()),
        "recorded_recall_at_20_percent": round(float(rec.groupby("path").recall.mean().mean() * 100), 2)}
(OUT / f"summary_fold{FOLD}_seed{SEED}.json").write_text(json.dumps(summary, indent=2))

print("=" * 72)
print(f"RESULTS  held-out fold {FOLD}, hard input (4 true members + 1 decoy), Recall@20")
print("=" * 72)
for arm, v in per_path.sort_values().items():
    print(f"    {arm:<40} {v:6.2f}%")
print(f"    {'(ceiling: perfect order of the candidate list)':<40} {ceiling:6.2f}%")
if "check_against_team_recorded_run" in summary:
    c = summary["check_against_team_recorded_run"]
    print(f"\n    Team's recorded run, same fold and seed:  {c['recorded_recall_at_20_percent']:.2f}%  "
          f"({c['identical_hit_counts']} of {c['queries_compared']} queries with identical hit counts)")

#%% Worked example: one held-out pathway
L.example(kg, test_rows, net)
L.log(f"Saved results to {OUT}")
