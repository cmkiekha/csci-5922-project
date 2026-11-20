# Results note

- **Experiment ID and linked protocol:** P25 Stage A, score-fusion baseline (Test A) and input weighting (Test B) on training pathways. [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md), [protocol.json](protocol.json). Experiments 4 and 5 of the next-stage proposal, approved by Carol Kiekhaefer on 20 November 2026.
- **Source commit, environment and hashes:** Source `49792ec`. Plan, protocol and code committed at `64e06cb` before any P25 fit. Same environment as P23 and P24, plus LightGBM 4.7.0. `edges.npz` SHA-256 `545b43df…fd2906`.
- **Completed fits and query counts:** 2,984 queries (746 training pathways, draws 20 to 23), every score produced without the query's fold. Reused: the 15 standard MOTIF models from P24. New: 10 encoder fits (five folds, latent and supervised, seed 11, P23 frozen settings); 22,380 leave-one-input-out graphs (five per hard query, five per all-genuine query on draws 20 and 21); 225 fusion fits (five methods, three feature sets, three seeds, five folds). Development pathways scored: 0. Reserved pathways scored: 0.
- **Excluded technical attempts and reasons:** None. One technical change after the run: the two per-row result files are stored compressed (`.csv.gz`); the analysis was rerun from them and reproduced `decision.json` and both summary tables byte for byte.
- **Test A, absolute Recall at 20 (out of fold, hard input, mean of three seeds):**

  | Method | Loss | Recall@20 | Gain over MOTIF alone |
  | --- | --- | ---: | --- |
  | MOTIF alone | | 44.79% | |
  | Linear, pointwise | each candidate judged on its own | 44.95% | +0.16 [−0.14, +0.47] |
  | Trees, pointwise | each candidate judged on its own | 45.27% | +0.48 [+0.14, +0.88] |
  | Linear, pairwise | member above non-member | 45.79% | +1.00 [+0.67, +1.33] |
  | Trees, LambdaRank | top of the list | 45.93% | +1.13 [+0.83, +1.48] |
  | Small network, pairwise | member above non-member | 45.95% | +1.16 [+0.83, +1.51] |

  Selected by the declared rule: the small pairwise network (16 hidden units) on the full feature set. Its gain by seed is 1.15, 1.22 and 1.10 points. The three ranking-loss methods are within 0.16 points of one another; the rule picks one, it does not show that one is better (small network minus LambdaRank trees: +0.02 [−0.11, +0.15]).
- **Test A, encoder features:** Removing the encoder features changes recall by 0.01 to 0.11 points depending on the method, and every interval includes zero. Against shuffled encoder features the full set is ahead by −0.01 to +0.15; only the small network's interval excludes zero (+0.15 [+0.02, +0.29]). Guardrail (shuffled encoder features must not help): shuffled minus none is between −0.05 and +0.04. One of the five intervals excludes zero, the pointwise linear model's +0.02 [+0.01, +0.03]; the interval reflects pathway sampling only, not the single random shuffle, and the size is negligible.
- **Test B, input rules (change against the five-input score, points):**

  | Rule | Hard input (one substituted) | All five genuine |
  | --- | --- | --- |
  | Oracle: remove the substituted protein | +1.72 [+1.46, +2.00] | not applicable |
  | Gated drop | +0.52 [+0.30, +0.74] | −2.30 [−2.84, −1.83] |
  | Learned weights | +0.34 [+0.08, +0.58] | −2.16 [−2.64, −1.72] |
  | Drop the least plausible input | +0.32 [+0.05, +0.57] | −3.09 [−3.72, −2.51] |
  | Plausibility-weighted average | +0.31 [+0.05, +0.56] | −2.11 [−2.59, −1.68] |
  | Equal average of the five subsets | −0.04 [−0.15, +0.06] | −0.27 [−0.41, −0.14] |
  | Minimum over the five subsets | −5.74 [−6.72, −4.83] | −5.39 [−6.27, −4.56] |
  | Control: weights moved to the next input | −2.14 [−2.52, −1.81] | −0.88 [−1.20, −0.61] |

  Reference recall: 44.79% on hard input (four draws), 47.58% with all five genuine (draws 20 and 21). The least plausible input is the substituted protein in 76.2% of hard queries. The gate fires in 84.5% of hard queries and in 67.9% of all-genuine queries, where there is nothing to remove.
- **Difference from strongest matched comparator in percentage points:** See the tables; every contrast is paired within pathway and seed.
- **Paired uncertainty interval:** `analyze_next.interval`, 5,000 resamples of the 436 overlap groups after averaging draws and seeds within pathway.
- **Seed range and compute cost:** MOTIF alone by seed: 44.69% to 44.94% (as P24). Selected fusion gain by seed: 1.10 to 1.22 points. Wall time on two CPU cores: about 41 minutes (features 20, encoders 6, fusion fits 14, analysis 1); the exploratory follow-up took 6 more.
- **Candidate coverage and attainable ceiling:** Unchanged from P24. Both tests rescore the existing list (coverage 64.3%, ceiling 58.4%).
- **Masks, frozen-weight and gradient checks:** MOTIF hit counts in the fusion table equal P24's on all 8,952 query-seed rows. The oracle rule equals P24's four-input score on all 8,952 rows, and its gain (1.72 points) equals P24's figure for the standard models to every digit. The latent encoder alone scores 29.3% on the list, as in P24. An independently written recheck (`recheck.py`: its own top-20, averaging and rule code, and one refit of the pointwise linear model from features it rebuilt) agrees with the analysis on every figure and every hit count. The first run of the recheck disagreed on 41 hit counts; the cause was in the recheck (it truncated the tie-break key) and the analysis was unchanged.
- **Exploratory follow-up, not prespecified (`exploratory.py`):**
  - *Loss, same inputs.* Pairwise minus pointwise for the linear model: +0.84 [+0.56, +1.14]. LambdaRank minus pointwise for the trees: +0.65 [+0.47, +0.87].
  - *Which inputs matter (small pairwise network).* MOTIF's own score only: 0.00. Plus the two fixed rules: +0.85 [+0.60, +1.11]. Plus degree and annotation counts instead: +0.17 [+0.04, +0.34]. Rules and counts together: +1.06. With the encoders: +1.16. The linear pairwise model gives the same order (0.00, +0.85, +0.14, +0.89, +1.00).
  - *What a wrong removal costs.* On hard input, removing the least plausible input gains 1.56 points [+1.31, +1.84] when it is the substituted protein and loses 4.02 [−5.14, −3.06] when it is a genuine member.
  - *Substitutes that blend in.* Removing the substituted protein gains 2.38 points [+1.79, +3.08] in the queries where it is not the least plausible input, against 1.56 where it is.
  - *The odd one out among genuine inputs is the most useful one.* With five genuine inputs, removing the least plausible costs 3.09 points and removing the most plausible 1.32; the difference is 1.78 [1.22, 2.37]. This is not an artefact of how the list was built: the fifth member, from which the list was not built, is the least plausible in 21.7% of queries (chance 20%), and the gradient holds among the other four (−3.68 against −1.23).
  - *Whether, as opposed to which.* The worst plausibility rank separates hard queries from their all-genuine versions with AUC 0.81; within a hard query, plausibility separates the substituted protein from genuine inputs with AUC 0.91 (P24). In 43% of all-genuine queries some genuine input ranks beyond 1,000.
- **Interpretation in ordinary language:** *Test A.* A small model that combines MOTIF's score with the two fixed rules recovers about one more point of recall, on training pathways scored out of fold. Almost all of it comes from the fixed rules, and it appears only when the combiner is trained to order the list rather than to judge candidates one at a time. So MOTIF leaves usable evidence from overlapping pathways and graph walks on the table. The current encoders add about a tenth of a point, which these data cannot tell from zero. *Test B.* No rule passed. Every rule that helps on hard input does so by removing or down-weighting the input that looks least like the others, and the same move costs two to three points when all five inputs are genuine. Two reasons. The rules can say which input is the odd one out but not whether any input is wrong. And among genuine inputs the odd one out is the most informative, so removing it is the most expensive mistake available.
- **What this does not establish:** Any result on development or reserved pathways. Whether the fusion gain survives there: the base models that scored a training row were fitted on data including the evaluation fold, a second-order dependence that the development evaluation does not have. That the selected method is better than the other two ranking-loss methods. That input handling cannot work: only fixed post-hoc rules on a frozen model were tested, with a detector never shown an all-genuine query. The exploratory items were chosen after seeing the Stage A results. Encoder features use one seed. The substituted protein is a random annotation-matched non-member and may be easier to spot than a wrong input in real use.
- **Decision and next experiment:** Test A: the small pairwise network on the full feature set is frozen as the fusion baseline. Test B: by the declared rule, fail. Only the equal average stays within half a point when all inputs are genuine, and it gains nothing on hard input (−0.04). No input rule is carried forward. Next, with the owner's go-ahead: one development evaluation of the frozen fusion against MOTIF alone, under the rule declared in the plan (adds value if at least 1.0 point with its interval above zero). After that, the integration experiment, for which these results suggest two requirements: give the model the rule evidence it is not using, and let it learn input reliability during training on a mix of clean and substituted inputs, with "no input is wrong" as an allowed answer.
- **Paths to predictions, checkpoint release asset and analysis:** `results/decision.json`, `results/fusion_summary.csv`, `results/fusion_feature_set_contrasts.csv`, `results/fusion_scores.csv.gz` (per query, seed, method and feature set), `results/fusion_weights.csv`, `results/input_rule_summary.csv`, `results/input_rule_scores.csv.gz`, `results/independent_recheck.json`, `results/exploratory_*.{csv,json}`. Code: `p25.py`, `recheck.py`, `exploratory.py`. Cached features and encoder scores are not in Git; `p25.py all` regenerates them in about 41 minutes from the P24 models.

A null result is a result. Do not select the best seed or omit unsuccessful
variants from the record. Separate software checks from scientific evaluation.
