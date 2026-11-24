# Results note

## In plain language

**What the experiment was.** MOTIF, the graph model, is given five proteins from a biological pathway and asked to name the pathway's other members. We score how many recorded members it places in its top 20 (Recall@20). Alongside MOTIF the project has two much simpler scoring rules: one counts "votes" from other pathways that share the input proteins, the other measures how close a candidate is to the inputs by random walks on the graph. P25 asked two questions without retraining MOTIF.

1. *Score fusion (Test A).* If a small "combiner" reads MOTIF's score next to the two rules, does the top 20 improve?
2. *Input weighting (Test B).* In the hard version of the task one of the five inputs is a deliberately wrong protein. If we down-weight the input that looks least like the other four, do we get back what the wrong protein costs?

**Objectives.** (i) Fix the strongest simple comparator that any new architecture has to beat. (ii) Find out which evidence MOTIF is not using. (iii) Find out whether wrong inputs can be handled outside the model.

**Figures.**

![Gain over MOTIF alone for five combiners, on training and development pathways](figures/fig1_fusion_gain.png)

*Figure 1. Every row sees the same inputs. Combiners trained to order the list gain about one point on both sets of pathways; combiners that judge each candidate on its own gain little.*

![Change in recall for eight input rules, with one wrong input and with none](figures/fig2_input_rules.png)

*Figure 2. Every rule that helps when one input is wrong (blue, right of zero) hurts when none is (orange, left of the limit). The top row needs the answer and is the upper bound.*

![Cost of removing one of five genuine inputs, by how typical it looks](figures/fig3_odd_one_out.png)

*Figure 3. Why Figure 2 looks the way it does: among genuine inputs, the one least like the others is the most costly to lose.*

**What we found.**

- *The combiner helps, and the gain held on pathways nothing was fitted to.* Development pathways: 47.82% to 48.96%, +1.14 points [+0.49, +1.91]. Training pathways scored out of fold: +1.16 [+0.83, +1.51]. The declared rule (at least 1.0 point, interval above zero) is met.
- *The gain is the two fixed rules.* Given only MOTIF's score and the two rules, the combiner gains 1.03 points on development pathways. The latent and supervised encoders add nothing measurable (−0.06 [−0.31, +0.19]).
- *How the combiner is trained decides whether it helps.* With identical inputs, a linear combiner trained to put members above non-members gains 1.14 points; one trained to judge each candidate on its own gains 0.10.
- *No input rule passed.* Removing the wrong protein with perfect knowledge is worth 1.72 points. The best practical rule recovers 0.52 and loses 2.30 when all five inputs are genuine.

**What we infer.**

1. MOTIF leaves evidence on the table that two simple rules capture: support from overlapping pathways and closeness by graph walks. Supplying that evidence inside the model is the most direct architectural test.
2. MOTIF is already fine-tuned with the member-above-non-member loss, so the loss result is about what is added to it: any new head or auxiliary module should be trained to order the list.
3. Handling a wrong input cannot be bolted on. The rules can tell which input is the odd one out but not whether any input is wrong, and among genuine inputs the odd one out is the most informative. The model has to learn input reliability during training, with "no input is wrong" as an allowed answer.

**Limits.** The size of the gain is uncertain (0.5 to 1.9 points). Development pathways were used to compare earlier recipes, so the 125 reserved pathways remain the only untouched set; they were not read. The combiner reorders the existing candidate list and cannot recover members that never reach it (list ceiling 61.0% on development pathways).

## Record: Stage A (training pathways)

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
- **Decision and next experiment (as written after Stage A; the development evaluation has since been run, see the second record):** Test A: the small pairwise network on the full feature set is frozen as the fusion baseline. Test B: by the declared rule, fail. Only the equal average stays within half a point when all inputs are genuine, and it gains nothing on hard input (−0.04). No input rule is carried forward. Next, with the owner's go-ahead: one development evaluation of the frozen fusion against MOTIF alone, under the rule declared in the plan (adds value if at least 1.0 point with its interval above zero). After that, the integration experiment, for which these results suggest two requirements: give the model the rule evidence it is not using, and let it learn input reliability during training on a mix of clean and substituted inputs, with "no input is wrong" as an allowed answer.
- **Paths to predictions, checkpoint release asset and analysis:** `results/decision.json`, `results/fusion_summary.csv`, `results/fusion_feature_set_contrasts.csv`, `results/fusion_scores.csv.gz` (per query, seed, method and feature set), `results/fusion_weights.csv`, `results/input_rule_summary.csv`, `results/input_rule_scores.csv.gz`, `results/independent_recheck.json`, `results/exploratory_*.{csv,json}`. Code: `p25.py`, `recheck.py`, `exploratory.py`. Cached features and encoder scores are not in Git; `p25.py all` regenerates them in about 41 minutes from the P24 models.

## Record: development evaluation

- **Experiment ID and linked protocol:** P25 development evaluation of the frozen fusion. [DEV_EVALUATION_PLAN.md](DEV_EVALUATION_PLAN.md), [protocol_dev.json](protocol_dev.json). Approved by Carol Kiekhaefer on 20 November 2026.
- **Source commit, environment and hashes:** Plan, protocol and code committed at `e8878be` before any development pathway was scored for P25. Same environment as Stage A.
- **Completed fits and query counts:** 24 combiner fits on all 2,984 training queries (eight arms, three seeds), completed before any development row was opened. 134 development pathways, draws 110 to 112, hard and clean input: 804 queries, three seeds, 21,708 prediction rows. Scored once. Reserved pathways scored: 0.
- **Excluded technical attempts and reasons:** None.
- **Absolute Recall at 20 and recovered-member counts (development pathways):**

  | Arm | Hard input | Gain over MOTIF alone | Clean input | Gain over MOTIF alone |
  | --- | ---: | --- | ---: | --- |
  | MOTIF alone | 47.82% | | 52.05% | |
  | **Frozen fusion (primary)** | **48.96%** | **+1.14 [+0.49, +1.91]** | 52.80% | +0.75 [+0.18, +1.46] |
  | Same network, no encoder features | 49.02% | +1.20 [+0.54, +1.98] | 52.73% | +0.68 [+0.12, +1.36] |
  | Same network, shuffled encoder features | 48.85% | +1.03 [+0.34, +1.84] | 52.73% | +0.68 [+0.12, +1.37] |
  | Same network, MOTIF and the two rules only | 48.85% | +1.03 [+0.37, +1.79] | 52.61% | +0.56 [+0.08, +1.12] |
  | Linear, pairwise | 48.96% | +1.14 [+0.46, +1.94] | 52.69% | +0.64 [−0.00, +1.42] |
  | Trees, LambdaRank | 48.78% | +0.96 [+0.27, +1.70] | 52.79% | +0.74 [+0.14, +1.47] |
  | Trees, pointwise | 48.29% | +0.47 [−0.51, +1.43] | 51.92% | −0.13 [−0.82, +0.63] |
  | Linear, pointwise | 47.92% | +0.10 [−0.61, +0.85] | 51.94% | −0.11 [−0.69, +0.55] |

  On hard input the frozen fusion recovered 10,140 hidden-member occurrences against 9,911 for MOTIF alone (net +229 over 1,206 query-seed rows): better in 298 rows, worse in 154, equal in 754.
- **Difference from strongest matched comparator in percentage points:** Primary: +1.14 [+0.49, +1.91] over MOTIF alone on hard input. Against the P23 single-weight combinations on the same rows: +0.70 [+0.06, +1.45] over MOTIF plus latent and +0.75 [+0.20, +1.40] over MOTIF plus rules.
- **Secondary contrasts (declared, descriptive, hard input):** Loss, linear model: pairwise minus pointwise +1.04 [+0.55, +1.64]. Loss, trees: LambdaRank minus pointwise +0.49 [−0.05, +1.06]. Encoder features: with minus without −0.06 [−0.31, +0.19]; with minus shuffled +0.11 [−0.20, +0.43]. Guardrail: shuffled minus without −0.17 [−0.33, −0.00], so shuffled features do not help. Everything beyond MOTIF and the two rules: +0.12 [−0.23, +0.45].
- **Paired uncertainty interval:** `analyze_next.interval`, 5,000 resamples of the 93 development overlap groups after averaging draws and seeds within pathway.
- **Seed range and compute cost:** Primary gain by seed: 1.26, 1.00 and 1.17 points. Wall time: about 7 minutes (self-test 2, fits 4, scoring under 1).
- **Candidate coverage and attainable ceiling:** Unchanged. The fusion rescores the existing list; its ceiling on development pathways is 61.0% (hard input), so 12.0 points of ranking loss remain against 13.2 before.
- **Masks, frozen-weight and gradient checks:** Training-only self-test before the run: the feature code reproduces the Stage A table exactly on all 2,984 queries, the rule scores stored in the cached rows equal those Stage A used, and each refit reproduces the saved Stage A hit counts (seven arms, fold 0, seed 11, zero mismatches). Gate: MOTIF alone equals the saved P18 hit counts on all 2,412 query-seed rows. Independent recheck (`recheck_dev.py`): every point estimate identical; the primary interval from a separately written bootstrap (20,000 resamples, different seed) is [+0.50, +1.91]; rescoring from the saved frozen models with separately written feature code reproduces all 2,412 fusion hit counts. By overlap group the fusion is ahead in 49, behind in 28 and level in 16 (two-sided sign test p = 0.022).
- **Interpretation in ordinary language:** The gain seen on training pathways held on development pathways at the same size. It comes from the two fixed rules: the network given only MOTIF's score and the rules gains 1.03 of the 1.14 points, and the encoders add nothing that can be measured. The loss result also held for the linear model: the same inputs gain 1.14 points when the combiner is trained to order the list and 0.10 when it judges candidates one at a time. The fusion also helps when all five inputs are genuine, although it was fitted on hard input only.
- **What this does not establish:** The size of the gain beyond "between half a point and two points". That the small network is better than the linear pairwise model, which is level with it here. Anything on the reserved pathways. Development pathways were used to compare earlier recipes (P18 to P23), so they are not untouched in the way the reserved pathways are; the fusion itself was neither fitted nor selected on them. The fusion cannot recover members that are not on the candidate list.
- **Decision and next experiment:** By the declared rule the fusion adds value: +1.14 points with its interval above zero. The frozen fusion (saved as `p25_cache/frozen_fusion.pt`) is the comparator for the integration experiment: a change to the model has to beat MOTIF plus this fusion, not MOTIF alone. No input rule is carried forward. Proposed next: a prespecified integration experiment that (a) gives MOTIF the vote and walk evidence as candidate inputs and (b) learns input reliability during fine-tuning on mixed clean and substituted inputs.
- **Paths to predictions, checkpoint release asset and analysis:** `results/dev_decision.json`, `results/dev_summary.csv`, `results/dev_secondary_contrasts.csv`, `results/dev_predictions.csv`, `results/dev_checks.json`, `results/dev_selftest.json`, `results/dev_independent_recheck.json`, `figures/`. Code: `p25_dev.py`, `recheck_dev.py`, `figures.py`. The frozen combiners and their development scores are in `p25_cache/` (not in Git); `p25_dev.py` regenerates them in about 7 minutes, and refuses to run while `results/dev_predictions.csv` exists.

## Corrections and clarifications (appended 20 November 2026)

Two external reviews of this note were accepted. The results above are unchanged; these are corrections to how they are worded and read. Where this section and the text above disagree, this section is the one to follow.

1. **Complementarity, not a diagnosis of MOTIF.** "MOTIF leaves evidence on the table" and "MOTIF is not using the evidence" should read: MOTIF's final scores leave useful information that a learned combination with the two rules recovers. P25 does not locate the cause inside MOTIF; it could lie in representation, readout, training or calibration.
2. **Recipe, not isolated loss.** The pointwise and pairwise linear combiners differ in library, optimiser, regularisation and query weighting as well as in loss. The supported statement is that the tested pairwise recipe performed better. The trees comparison holds library and settings fixed and points the same way (+0.65 [+0.47, +0.87] on training pathways; +0.49 [-0.05, +1.06] on development pathways), but a matched implementation is needed to attribute the gain to the loss. P26 includes one.
3. **A missing comparator.** "MOTIF and the two rules only" still contains MOTIF. "The gain is the two fixed rules" means the gain over MOTIF. A learned combiner on the rules alone was not run here; it is the primary contrast of P26.
4. **Repeated evaluations.** The 1,206 hard-input rows are 134 pathways x 3 clue draws x 3 seeds, not independent pathways. The 229 additional recoveries are recovery events summed over those rows, not 229 distinct proteins. The intervals already resample overlap groups for this reason.
5. **Recall points are not member counts.** On development pathways the retrieval loss is 23.9 points of average Recall@20 (61.0% list ceiling against an 84.9% metric cap). It is not the share of members missing from the list: candidate coverage is 64.0%, so about 36% of hidden members are absent.
6. **Size of the system.** The frozen fusion network has 241 trainable parameters. That is the combiner, not the system: the fine-tuned MOTIF has 50,049 trainable and 181,185 total parameters, and the rule scores have their own computing cost.
7. **The declared rule and the size of the gain.** The rule (estimate at least 1.0 point, interval above zero) was met. That does not establish that the true gain is at least 1.0 point; the interval runs from 0.49 to 1.91.
8. **Fixed settings.** "Nothing is tuned" describes P25 itself. Earlier pilots selected the P18 recipe and the P23 encoder settings, so the pipeline as a whole is not untuned.

A null result is a result. Do not select the best seed or omit unsuccessful
variants from the record. Separate software checks from scientific evaluation.
