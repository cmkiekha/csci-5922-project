#%% [markdown]
# # Step 2: the fine-tuned MOTIF baseline, re-run on longer shortlists
#
# Same as `../baseline_gnn/run_baseline.py` (fold 0, seed 11, same queries, same decoys, same MOTIF layers trained,
# same training recipe, same Recall@20). The ONLY change: the candidate list is the team's two rules' ordering cut at
# SIZE proteins instead of ~117. The GNN is fine-tuned AND tested on the longer lists. No re-ranker, no new data.
#
# Each size is saved as soon as it finishes (weights, then per-query results), so a stopped run resumes.
# At the end, each size is compared with the baseline query by query, with a 95% interval from resampling whole
# overlap groups of pathways (the team's bootstrap).
#
# Run: `python step2_gnn_on_shortlist.py` (or "Run Cells Below" in VS Code). Run the baseline first so its
# per-query file exists in ../baseline_gnn/results/.

#%% Settings
FOLD = 0                # held-out fold (same as the baseline)
SEED = 11               # fine-tuning seed (same as the baseline)
SIZES = (150, 200, 300) # shortlist sizes to try; each adds ~4-8 minutes on a laptop.
                        # 0 = the baseline's own ~117 list (a check that this script reproduces 42.77%)
QUICK = 0               # >0: train on only this many pathways (smoke test). 0 = full run
WORKERS = 8             # parallel processes for building query graphs; 1 = no multiprocessing

#%% Imports and data
import json
import sys
import time
from pathlib import Path

try:
    HERE = Path(__file__).resolve().parent
except NameError:  # interactive kernel
    HERE = Path.cwd()
    if not (HERE / "gnn_lib.py").exists():
        HERE = next(p for p in Path.cwd().rglob("gnn_lib.py")).parent
sys.path.insert(0, str(HERE))

import numpy as np
import pandas as pd
import torch

import gnn_lib as G
from gnn_lib import B, C, data

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
BASELINE = HERE.parent / "baseline_gnn" / "results" / f"per_query_fold{FOLD}_seed{SEED}.csv"
BASE_ARM = "MOTIF fine-tuned (BASELINE)"
torch.set_num_threads(1)  # the team's results reproduce exactly only single-threaded

kg = data.load()
held = (FOLD,)
queries = data.training_queries(kg)
test_jobs = [(u, d) for u, d in queries if kg.folds[u] == FOLD]
train_paths = sorted({u for u, _ in queries if kg.folds[u] != FOLD})
if QUICK:
    train_paths = sorted(np.random.default_rng(0).choice(train_paths, QUICK, replace=False).tolist())
train_jobs = [(u, d) for u in train_paths for d in C.TRAIN_DRAWS]
G.log(f"Held-out fold {FOLD}: {len(test_jobs)} test queries. Training on {len(train_paths)} pathways, {len(train_jobs)} queries.")


#%% One size: build lists and query graphs, fine-tune, score (skipped if already saved)
def run_size(size):
    tag = f"fold{FOLD}_seed{SEED}_size{size}" + (f"_quick{QUICK}" if QUICK else "")
    result_file = OUT / f"per_query_{tag}.csv"
    weights = OUT / f"motif_finetuned_{tag}.pt"
    if result_file.exists():
        G.log(f"Size {size}: reusing saved results {result_file.name}")
        return pd.read_csv(result_file)
    t0 = time.time()
    G.log(f"Size {size}: building query graphs")
    if weights.exists():
        net = B.Ranker("motif", SEED, "partial")
        net.load_state_dict(torch.load(weights, weights_only=True))
        net.eval()
        G.log(f"  loaded saved fine-tuned weights {weights.name}")
    else:
        train_rows = G.build_rows([(u, d, held, size) for u, d in train_jobs], WORKERS)
        G.log(f"  training graphs built in {time.time() - t0:.0f}s; fine-tuning")
        by_draw = {d: [r for r in train_rows if r["draw"] == d] for d in C.TRAIN_DRAWS}
        net, losses = B.fine_tune("motif", SEED, lambda d: by_draw[d], "partial")
        del train_rows, by_draw
        torch.save(net.state_dict(), weights)
        G.log(f"  fine-tuned; training loss by epoch: {', '.join(f'{x:.4f}' for x in losses)}")
    test_rows = G.build_rows([(u, d, held, size) for u, d in test_jobs], WORKERS)
    records = []
    with torch.no_grad():
        for row in test_rows:
            for arm, score in {"fixed graph rules (no GNN)": row["rrf"], "MOTIF fine-tuned": net(row).numpy()}.items():
                h, r = G.hits(score, row, kg)
                records.append(dict(size=size, arm=arm, path=row["path"], group=row["group"], draw=row["draw"],
                                    hidden=row["den"], list_len=len(row["pool"]), on_list=int(row["target"].sum()),
                                    hits=h, recall=r))
    df = pd.DataFrame(records)
    df.to_csv(result_file, index=False)
    G.log(f"Size {size}: done in {(time.time() - t0) / 60:.1f} min")
    return df


frames = [run_size(s) for s in SIZES]

#%% Compare with the baseline, query by query
base = pd.read_csv(BASELINE)
base = base[base.arm == BASE_ARM]
base_path = base.groupby(["path", "group"]).recall.mean()
one = base.drop_duplicates(["path", "draw"])
rows = [dict(size="baseline (~117)", shortlist_recall=(one.on_list / one.hidden).groupby(one.path).mean().mean() * 100,
             ceiling=(np.minimum(one.on_list, C.TOP_K) / one.hidden).groupby(one.path).mean().mean() * 100,
             recall_at_20=base_path.mean() * 100, change="", interval_95="")]
for df in frames:
    size = int(df["size"].iloc[0])
    gnn = df[df.arm == "MOTIF fine-tuned"]
    per_path = gnn.groupby(["path", "group"]).recall.mean()
    diff = (per_path - base_path).dropna()
    ci = G.interval(diff.values, diff.index.get_level_values("group"))
    o = gnn.drop_duplicates(["path", "draw"])
    rows.append(dict(size=size if size else "baseline list, re-run here", shortlist_recall=(o.on_list / o.hidden).groupby(o.path).mean().mean() * 100,
                     ceiling=(np.minimum(o.on_list, C.TOP_K) / o.hidden).groupby(o.path).mean().mean() * 100,
                     recall_at_20=per_path.mean() * 100, change=f"{ci['estimate'] * 100:+.2f}",
                     interval_95=f"[{ci['low'] * 100:+.2f}, {ci['high'] * 100:+.2f}]",
                     pathways_better=int((diff > 0).sum()), pathways_worse=int((diff < 0).sum())))
table = pd.DataFrame(rows)
table.to_csv(OUT / f"comparison_fold{FOLD}_seed{SEED}.csv", index=False)
(OUT / f"comparison_fold{FOLD}_seed{SEED}.json").write_text(table.round(2).to_json(orient="records", indent=2))

print("=" * 100)
print(f"Fine-tuned MOTIF, held-out fold {FOLD}, seed {SEED}, hard input. All numbers in % (each pathway counts equally).")
print("  shortlist_recall: hidden members that made the shortlist   ceiling: best possible Recall@20 on that list")
print("  change: Recall@20 minus the baseline, same queries; interval_95: if it excludes 0, the change is real")
print("=" * 100)
print(table.round(2).to_string(index=False))
