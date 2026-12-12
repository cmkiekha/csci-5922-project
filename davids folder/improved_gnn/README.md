# Pathway completion as a game: the baseline GNN as policy + value network (improved_gnn)

Run `run_rl.py` the same way as the baseline (VS Code "Run Cells Below", or `python run_rl.py`). The first run takes
about 40 minutes. Later runs reuse the saved weights in `results/` and only re-score the test queries (about 12 minutes).
Set `RETRAIN = True` to train again. It uses the same fold (0), seed (11), queries, candidate lists, MOTIF weights and
Recall@20 as `../baseline_gnn/run_baseline.py`; run that first, because training starts from its saved weights.

## The idea in plain words

The baseline looks at the ~117 candidates once, gives each a score, and takes the top 20.

Here the 20 answers are picked **one at a time**, like moves in a game:

- **State:** the 5 clues plus the proteins picked so far.
- **Action:** pick one more candidate.
- **Reward:** +1 if that pick is a real hidden member. After 20 picks, the total reward is exactly hits@20.

**The GNN is the player.** After every pick, the picked protein is marked in the query graph the same way the
baseline marks the 5 clues: an edge from the query node to that protein. (`rl_lib.mark` does this. It was checked
against rebuilding the whole graph with the pick added as a clue, and the two match exactly.) MOTIF then reads the
graph again, so each new pick can depend on the earlier ones.

- **Policy network** = MOTIF plus its own scoring head. A softmax over the scores of the unpicked candidates gives
  the probability of picking each one.
- **Value network** = a small new layer on top of MOTIF's node states (averaged over the clues, the picks, and the
  remaining candidates). It guesses how many more members the remaining picks will find.
- **Member head** = two numbers that turn a MOTIF score into a probability of "is a member". Only MCTS uses it.

## The steps (all trained on the other four folds)

1. **Heads on the baseline.** The baseline GNN stays unchanged. Only the value head and member head are trained.
2. **Self-play.** The GNN plays its own greedy games. At random points in each game, it is trained with the
   baseline's own loss to rank the members not yet found above everything else. This teaches it to read a clue set
   that includes its own (often wrong) picks. It uses the same learning rate and schedule as the baseline.
3. **REINFORCE.** The GNN plays games where it samples its picks at random from its own probabilities. A pick that
   found more members than the value head expected becomes more likely next time, and a pick that found fewer
   becomes less likely.
4. **MCTS (tree search).** Before each real pick, the GNN tries 16 short "what if" futures among its top 6 moves,
   then takes the move it explored most. It never looks at the answers. Inside the search, rewards are the member
   head's guesses, and positions are judged by the value head.

## Results, fold 0, seed 11 (Recall@20)

| Arm | Recall@20 | vs baseline (95% CI) |
|---|---|---|
| 1 Baseline, one shot | 42.77% | (reproduced: 528 of 528 queries identical) |
| 2 Baseline GNN, re-scored each pick | 38.78% | -3.99 (-6.10 to -2.34) |
| 3 Baseline GNN + MCTS | 38.21% | -4.56 (-6.76 to -2.87) |
| 4 Self-play GNN, re-scored each pick | 39.99% | -2.77 (-4.81 to -1.29) |
| 5 Self-play GNN + MCTS | 39.98% | -2.79 (-4.81 to -1.29) |
| 6 RL policy, re-scored each pick | 39.74% | -3.02 (-5.11 to -1.45) |
| 7 RL policy + MCTS | 39.68% | -3.09 (-5.15 to -1.54) |
| 8 RL policy, one shot | 42.94% | +0.18 (-0.40 to +0.63) |

What it means:

- **Feeding picks back in hurts.** About 2 out of 3 picks are wrong. Marking a wrong pick acts like adding another
  decoy, so the clue set gets noisier with every pick. Most of the loss happens in picks 6 to 10.
- **Self-play wins back about a third of that loss** (-4.0 down to -2.8). The GNN can learn to handle its own picks
  better, but not enough to beat the baseline.
- **REINFORCE adds nothing on top.** Sampled hits on the training games rose from 7.3 to 7.8, but that did not carry
  over to the held-out fold.
- **MCTS is the same as greedy picking.** In a board game, search helps because the rules tell you what really
  happens. Here, the "future" inside the search comes from the same network's own guesses, so it has nothing new
  to learn from.
- **Upper bound from a side test (100 test queries):** marking *only the correct picks*, which is cheating, gained
  only about +0.45 hits per query. So even perfect feedback has a small payoff. The 5 clues already carry most of
  the information.

## Files

- `rl_lib.py`: the game (`PathwayEnv`), pick marking (`mark`), the policy/value network (`PolicyValueNet`),
  greedy and sampled play, self-play, REINFORCE, MCTS (`search`), and parallel scoring.
- `run_rl.py`: notebook-style script that trains every step and scores all 8 arms.
- `results/`: weights (`base_`, `selfplay_`, `rl_*.pt`), per-query results, summary JSON, training history.
