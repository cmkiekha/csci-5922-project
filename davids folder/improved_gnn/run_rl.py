#%% [markdown]
# # Pathway completion as a 20-pick game: the baseline GNN as policy + value network, self-play, REINFORCE, MCTS
#
# Same fold, seed, queries, candidate lists, MOTIF backbone and Recall@20 as `../baseline_gnn/run_baseline.py`.
#
# The baseline scores all ~117 candidates once and takes the top 20. Here the answer is built one pick at a time:
# * state  = the 5 clues + the picks so far, all marked in the query graph the way the baseline marks clues
# * action = add one more candidate;  reward = +1 if it is a hidden member;  20 picks, so total reward = hits@20
# * the GNN is the agent: fine-tuned MOTIF re-reads the graph after each pick, its scoring head is the policy,
#   and a small value head on its pooled node states predicts how many members are still to be found
#
# Training (all on the other four folds, starting from the baseline's saved weights):
#   step 1  value + member heads on the baseline GNN (GNN unchanged)
#   step 2  self-play: the GNN learns to read its own picks (teacher = the training answers)
#   step 3  REINFORCE: the GNN learns from the rewards of its own sampled games
# Then every held-out query is played by each arm (step 4). Arm 1 must reproduce the baseline's 42.77%.
#
# Run in VS Code with "Run Cells Below" (kernel: "Python (csci5922 GNN)"), or `python run_rl.py`.

#%% Settings
FOLD = 0
SEED = 11
QUICK = 0         # >0: train on only this many pathways and test on 40 queries (smoke test). 0 = full fold
WORKERS = 8       # parallel processes for building query graphs and for scoring
RETRAIN = False   # False: reuse saved weights in results/ if present

RL_LR = 2e-5      # learning rate for MOTIF layers 5-6 + scoring head during REINFORCE (baseline used 1e-4)
RL_DRAWS = (20, 21, 22, 23)  # one REINFORCE pass per training draw, like the baseline's epochs
ENTROPY = 0.01    # bonus for keeping the policy a bit random, so it keeps exploring
MCTS = dict(sims=16, width=6, c_puct=1.5)  # simulations per pick, moves considered per position, exploration

#%% Imports and data
import json
import sys
import time
from pathlib import Path

try:
    HERE = Path(__file__).resolve().parent
except NameError:  # interactive kernel
    HERE = Path.cwd()
    if not (HERE / "rl_lib.py").exists():
        HERE = next(p for p in Path.cwd().rglob("rl_lib.py")).parent
sys.path.insert(0, str(HERE))

import numpy as np
import pandas as pd
import torch

import rl_lib as R
from rl_lib import C, L, data, log
from pathway_completion.evaluate import summarize

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
BASELINE_DIR = HERE.parent / "baseline_gnn" / "results"
BASELINE_WEIGHTS = BASELINE_DIR / f"motif_finetuned_fold{FOLD}_seed{SEED}.pt"
FILES = {name: OUT / f"{name}_fold{FOLD}_seed{SEED}.pt" for name in ("base", "selfplay", "rl")}
torch.set_num_threads(1)
kg = data.load()

#%% Queries (identical to the baseline)
held = (FOLD,)
queries = data.training_queries(kg)
test_jobs = [(u, d, held) for u, d in queries if kg.folds[u] == FOLD]
train_paths = sorted({u for u, _ in queries if kg.folds[u] != FOLD})
if QUICK:
    train_paths = sorted(np.random.default_rng(0).choice(train_paths, QUICK, replace=False).tolist())
    test_jobs = test_jobs[:40]
train_jobs = [(u, d, held) for u in train_paths for d in C.TRAIN_DRAWS]
log(f"Held-out fold {FOLD}: {len(test_jobs)} queries. Training on {len(train_paths)} pathways, {len(train_jobs)} queries.")

t0 = time.time()
REUSE = all(f.exists() for f in FILES.values()) and not RETRAIN and not QUICK
nets = {}
if REUSE:
    for name, f in FILES.items():
        nets[name] = R.PolicyValueNet(SEED)
        nets[name].load_state_dict(torch.load(f, weights_only=True))
        nets[name].eval()
    log("Loaded saved weights " + ", ".join(f.name for f in FILES.values()) + " (set RETRAIN = True to train again)")
else:
    log("Building training query graphs")
    train_rows = L.build_rows(train_jobs, WORKERS)
    by_draw = {d: [r for r in train_rows if r["draw"] == d] for d in C.TRAIN_DRAWS}
history = {}


def save(name):
    if not QUICK:
        torch.save(nets[name].state_dict(), FILES[name])


#%% Step 1: the baseline GNN as policy + value network
# The baseline's fine-tuned MOTIF, unchanged. New: the value head (how many members are still to come?) and the
# member head (how likely is each candidate a member?, used by MCTS), trained on greedy games of the training folds.
if not REUSE:
    nets["base"] = R.load(BASELINE_WEIGHTS, SEED)
    t1 = time.time()
    history["heads_loss"] = R.fit_heads(nets["base"], by_draw[C.TRAIN_DRAWS[0]], kg, epochs=3, seed=SEED)
    log(f"Step 1, value + member heads on the baseline GNN: {time.time() - t1:.0f}s")
    save("base")

#%% Step 2: teach the GNN to read its own picks (self-play with a teacher)
# The baseline GNN was only ever trained with exactly 5 marked clues, so marking its own picks (most of them
# wrong) confuses it. Here it plays its own greedy games on the training folds and, at random points of each game,
# is trained with the baseline's pairwise loss to rank the still-hidden members first. Same learning rate and
# schedule as the baseline's fine-tuning.
if not REUSE:
    nets["selfplay"] = R.PolicyValueNet(SEED)
    nets["selfplay"].load_state_dict(nets["base"].state_dict())
    t1 = time.time()
    _, history["selfplay_loss"] = R.train_on_own_picks(nets["selfplay"], kg, lambda d: by_draw[d], C.TRAIN_DRAWS, SEED)
    log(f"Step 2, self-play: {time.time() - t1:.0f}s; loss by pass " + ", ".join(f"{x:.4f}" for x in history["selfplay_loss"]))
    R.fit_heads(nets["selfplay"], by_draw[C.TRAIN_DRAWS[0]], kg, epochs=2, seed=SEED)  # heads for its new states
    save("selfplay")

#%% Step 3: REINFORCE on top. The GNN plays sampled games and learns from its rewards
# Starts from the self-play GNN and its value head. Each game: 20 picks sampled from the GNN's softmax, every pick
# marked in the graph before the next. A pick that found more members than the value head expected gets its
# probability raised, and vice versa.
if not REUSE:
    nets["rl"] = R.PolicyValueNet(SEED)
    nets["rl"].load_state_dict(nets["selfplay"].state_dict())
    t1 = time.time()
    _, history["reinforce"] = R.train_reinforce(nets["rl"], lambda d: by_draw[d], RL_DRAWS, SEED, lr=RL_LR,
                                                entropy_coef=ENTROPY)
    log(f"Step 3, REINFORCE: {time.time() - t1:.0f}s; mean sampled hits by pass "
        + ", ".join(f"{h['sampled_hits']:.2f}" for h in history["reinforce"]))
    R.fit_heads(nets["rl"], by_draw[C.TRAIN_DRAWS[0]], kg, epochs=1, seed=SEED)  # re-fit member head to new scores
    save("rl")
    if not QUICK:
        (OUT / f"training_history_fold{FOLD}_seed{SEED}.json").write_text(json.dumps(history, indent=2))
    del train_rows, by_draw

#%% Step 4: play every held-out query with each arm (parallel workers; each builds its own query graph)
ARMS = {
    "1 Baseline, one shot (BASELINE)":      ("base", "greedy", dict(refresh=0)),
    "2 Baseline GNN, re-scored each pick":  ("base", "greedy", dict(refresh=1)),
    "3 Baseline GNN + MCTS":                ("base", "mcts", MCTS),
    "4 Self-play GNN, re-scored each pick": ("selfplay", "greedy", dict(refresh=1)),
    "5 Self-play GNN + MCTS":               ("selfplay", "mcts", MCTS),
    "6 RL policy, re-scored each pick":     ("rl", "greedy", dict(refresh=1)),
    "7 RL policy + MCTS":                   ("rl", "mcts", MCTS),
    "8 RL policy, one shot":                ("rl", "greedy", dict(refresh=0)),
}
t1 = time.time()
log(f"Step 4, scoring {len(test_jobs)} held-out queries with {len(ARMS)} arms")
df = pd.DataFrame(R.evaluate_parallel(test_jobs, nets, ARMS, WORKERS))
df.drop(columns="seq").to_csv(OUT / f"per_query_fold{FOLD}_seed{SEED}.csv", index=False)
log(f"  scored in {time.time() - t1:.0f}s")

#%% Results
BASE = list(ARMS)[0]
levels, contrasts = summarize(df, [(arm, BASE) for arm in list(ARMS)[1:]])
one = df[df.arm == BASE]
ceiling = (np.minimum(one.on_list, C.TOP_K) / one.hidden).groupby(one.path).mean().mean() * 100

check = None
baseline_csv = BASELINE_DIR / f"per_query_fold{FOLD}_seed{SEED}.csv"
if baseline_csv.exists() and not QUICK:
    b = pd.read_csv(baseline_csv)
    mine = one.merge(b[b.arm == "MOTIF fine-tuned (BASELINE)"], on=["path", "draw"], suffixes=("", "_baseline"))
    check = dict(queries=len(mine), identical_hits=int((mine.hits == mine.hits_baseline).sum()))


def by_block(seqs):
    """Members found per query in picks 1-5, 6-10, 11-15, 16-20."""
    m = np.array([list(x) + [0] * (C.TOP_K - len(x)) for x in seqs], dtype=float)
    return [round(float(m[:, i:i + 5].sum(1).mean()), 2) for i in range(0, C.TOP_K, 5)]


blocks = {arm: by_block(g.seq) for arm, g in df.groupby("arm")}
summary = {"fold": FOLD, "seed": SEED, "quick": QUICK, "test_queries": len(test_jobs),
           "minutes": round((time.time() - t0) / 60, 1),
           "recall_at_20_percent": {r.arm: dict(estimate=r.estimate, low=r.low, high=r.high) for r in levels.itertuples()},
           "difference_vs_baseline_points": {r.left: dict(estimate=r.estimate, low=r.low, high=r.high)
                                             for r in contrasts.itertuples()},
           "ceiling_percent": round(float(ceiling), 2), "members_found_per_5_picks": blocks,
           "baseline_reproduction": check,
           "settings": dict(RL_LR=RL_LR, RL_DRAWS=RL_DRAWS, ENTROPY=ENTROPY, MCTS=MCTS)}
(OUT / f"summary_fold{FOLD}_seed{SEED}.json").write_text(json.dumps(summary, indent=2))

print("=" * 84)
print(f"RESULTS  held-out fold {FOLD}, seed {SEED}, hard input (4 true members + 1 decoy), Recall@20")
print("=" * 84)
for r in levels.itertuples():
    print(f"    {r.arm:<40} {r.estimate:6.2f}%   (95% CI {r.low:.1f} to {r.high:.1f})")
print(f"    {'(ceiling: perfect order of the candidate list)':<40} {ceiling:6.2f}%")
print("\n  Difference vs baseline, percentage points (95% CI, resampling pathway groups):")
for r in contrasts.itertuples():
    print(f"    {r.left:<40} {r.estimate:+6.2f}   ({r.low:+.2f} to {r.high:+.2f})")
print("\n  Members found per query in picks 1-5 / 6-10 / 11-15 / 16-20:")
for arm, v in blocks.items():
    print(f"    {arm:<40} " + " / ".join(f"{x:.2f}" for x in v))
if check:
    print(f"\n  Baseline reproduced: {check['identical_hits']} of {check['queries']} queries with the same hits as run_baseline.py")
log(f"Saved results to {OUT}")
