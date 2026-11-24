# Results note

- **Experiment ID and linked protocol:** P24, three diagnostics on training pathways. [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md), [protocol.json](protocol.json). Experiments 1, 2 and 3a of the next-stage proposal, approved by Carol Kiekhaefer on 20 November 2026.
- **Source commit, environment and hashes:** Source `99b9489`. Plan, protocol and code committed at `858fc47` before any run. Same environment as P23, in which the saved P18 results replayed exactly. `edges.npz` SHA-256 `545b43df…fd2906`.
- **Completed fits and query counts:** 2,984 queries (746 training pathways, draws 20 to 23), each scored by models fitted without its fold. 30 MOTIF fits (five folds, three seeds, standard and input-count-varied). 10 encoder fits (five folds, latent and supervised, seed 11). 11,936 new query graphs for the four-input and five-input conditions. 89,520 score rows. Development pathways scored: 0. Reserved pathways scored: 0.
- **Excluded technical attempts and reasons:** None. The self-test (new row builder against cached P18 rows, exact equality on six queries) was run before the plan was committed and again at the start of the run.
- **Absolute Recall at 20 and recovered-member counts (out of fold):**

  | Level | Recall@20 |
  | --- | ---: |
  | Metric cap (perfect list and order) | 79.4% |
  | Ceiling of the current candidate list | 58.4% |
  | Cross-fitted MOTIF, P18 recipe | 44.8% |

  Of 76,792 hidden-member occurrences, 42.1% were off the list, 23.2% were on the list but ranked below 20, and 34.7% were recovered. In pathways with 20 or fewer hidden members, where the cap is 100%, the shares were 31.5%, 16.5% and 52.0%.

- **D1, evidence profile:** Only 28.7% of off-list members receive any vote, against 54.0% of members ranked below 20 and 68.3% of recovered members. Almost all have interaction and function links (1.6% and 2.3% lack them). Their median best rank under either rule is 351, and 30.7% rank beyond 1,024 under both rules. Of the members on the list but ranked below 20, 57.5% sit at ranks 21 to 40.
- **D2, input diagnostic (input-count-varied models):**

  | Quantity | List fixed | List rebuilt |
  | --- | --- | --- |
  | H: remove the substituted protein | +1.88 [+1.63, +2.15] | +1.98 [+1.70, +2.30] |
  | B: add a fifth genuine input | +1.17 [+0.88, +1.52] | +2.40 [+1.99, +2.89] |
  | Both | +3.05 [+2.62, +3.54] | +4.38 [+3.80, +5.03] |

  Recall was 44.75% with four genuine inputs plus X, 46.62% with four genuine inputs, and 47.80% with five (list fixed). The standard models, trained on five inputs only, gave the same picture (H +1.72, B +1.22), so four-input queries are handled without retraining. Rebuilding the list moved its ceiling from 58.4% (four plus X) to 59.2% (four) and 61.4% (five).
- **D2, plausibility:** Ranking each supplied protein from the other four with the fixed rules separates X from genuine inputs with AUC 0.910 [0.896, 0.923]. X is the least plausible of the five in 75.7% of queries (chance: 20%). The median rank of X is 4,277; the median rank of a genuine input is 58.
- **D3a, retrieval screen:** With scores fixed, widening the eligible pool lowered Recall@20 for every global scorer: the latent encoder fell from 29.3% (64 per rule) to 25.2% (128) and 16.2% (all proteins); the vote, walk and latent fusion fell from 37.2% to 36.7%. A third list from the latent encoder at matched size (44 per source, mean 113.6 proteins against 114.4) lowered coverage from 64.3% to 61.6% and the list ceiling by 2.02 points [−2.48, −1.60]. On the current list, adding the latent encoder to the rule fusion raised recall from 36.0% to 37.2%.
- **Difference from strongest matched comparator in percentage points:** See the tables above; every contrast is paired within pathway.
- **Paired uncertainty interval:** `analyze_next.interval`, 5,000 resamples of the 436 overlap groups. An independent recomputation from `results/scores.csv` and the cached ranks, with a different bootstrap seed and 20,000 resamples, reproduced H, B, the plausibility AUC and the third-list contrast to within 0.01 to 0.03 points at the interval ends.
- **Seed range and compute cost:** Out-of-fold recall by seed: 44.69% to 44.94%. H by seed: 1.81 to 1.92 points. Fold means range from 41.2% to 48.9%, so comparisons must be paired. Wall time on two CPU cores: about 25 minutes (rules 7, graphs 4, MOTIF fits 5, scoring 2, encoders 6).
- **Candidate coverage and attainable ceiling:** Current list: coverage 64.3%, ceiling 58.4%, mean size 114.4. Doubling to 128 per rule: coverage 72.7%, ceiling 63.9%, mean size 227.6.
- **Masks, frozen-weight and gradient checks:** Folds are disjoint by overlap group (asserted in every fit). Each query's overlap group is masked before retrieval and graph construction. The five drawn members and X are excluded from scoring in every condition, so the same hidden members are scored throughout. In the four-input condition X keeps its slot but has no edges and is not attached to the query.
- **Interpretation in ordinary language:** Most lost members never reach the candidate list, and they are the ones with no support from overlapping pathways. Making the list longer, or filling part of it from the current encoder, does not help the scorers tested here; the fixed rules are the better retriever. The substituted protein costs about 1.9 points and the fixed rules can usually identify it, so handling it is worth testing. One more genuine input is worth about 1.2 points in scoring and 2.4 once the list is rebuilt. More than half of the ranking misses sit just outside the top 20.
- **What this does not establish:** Any result on development or reserved pathways. Whether a refitted MOTIF would use a longer list better than the global scorers did; the declared rule defers that test. Whether a wrong input in real use would be as easy to spot: X is drawn at random from annotation-matched non-members, so it is usually unrelated to the pathway. Encoder results use one seed.
- **Decision and next experiment:** By the declared rules, bad-input handling (proposal Experiment 5) proceeds: H is at least 1.0 point with its interval above zero and the plausibility AUC is above 0.75. Restoring E accounts for 38% of the fixed-list gap, below the two-thirds mark, so effort does not move wholly to completion from fewer inputs. Controlled list expansion with refitting (Experiment 3b) does not proceed: neither criterion was met. Next: the learned score-fusion baseline (Experiment 4), using the out-of-fold scores from this harness.
- **Paths to predictions, checkpoint release asset and analysis:** `results/decision.json`, `results/scores.csv`, `results/d1_member_status_by_size.csv`, `results/d1_evidence_profile.csv`, `results/d2_recall_by_condition.csv`, `results/d2_contrasts.csv`, `results/d2_list_by_condition.csv`, `results/d3a_answer_pool.csv`, `results/d3a_third_list.csv`, `results/motif_training.csv`, `results/oof_top20_lists.csv.gz` (ranked top-20 lists for every query and seed). Code: `p24.py`. Model checkpoints and cached graphs are not in Git; `p24.py all` regenerates them in about 25 minutes.

A null result is a result. Do not select the best seed or omit unsuccessful
variants from the record. Separate software checks from scientific evaluation.
