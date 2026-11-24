# Experiment plan

- **Experiment ID and owner:** P25, score-fusion baseline and input weighting (Stage A). Owner: Carol Kiekhaefer. Experiments 4 and 5 of the next-stage proposal.
- **Question in one sentence:** How much Recall@20 comes from learning to combine the scores we already have, and how much of the harm done by the substituted protein can be recovered without retraining?
- **Specific change and rationale:** No change to MOTIF. Test A learns a combination of five existing scores (MOTIF, vote, walk, two encoders); it sets the bar any architecture must beat. Test B scores each query five times with one input left out and combines the five results using a plausibility check. P24 showed that the substituted protein costs 1.72 points with the standard models used here (1.88 with models trained on both input counts) and that the fixed rules identify it with AUC 0.91.
- **Primary comparator and matched controls:** Reference for both tests: cross-fitted MOTIF with all five inputs (44.8% out of fold). Test A controls: the same methods without encoder features, and with encoder features shuffled among each query's candidates. Test B controls: the same weights assigned to the wrong inputs; an oracle that removes the substituted protein gives the upper bound.
- **Data/input hashes and source commit:** `edges.npz` SHA-256 `545b43df…fd2906`. Source commit `49792ec`. Base models: the P24 standard cross-fitted MOTIF models.
- **Training groups and inner validation groups:** The five P24 folds of the 436 training overlap groups. A fusion model, or the learned input weights, that scores a fold is fitted on the other four. Nothing is tuned.
- **Reserved pathways remain unscored:** yes. Development pathways are not scored in Stage A either.
- **Candidate policy and evidence mask:** P18 lists with the query's overlap group masked. Both tests keep the list fixed.
- **Trainable modules and parameter count:** Test A: a linear model (14 parameters), a 16-unit network (241 parameters), or 200 small trees. Test B: a two-feature logistic regression (3 parameters). MOTIF is not refitted.
- **Optimizer, learning rates considered, updates, epochs, seeds:** All settings are fixed in `protocol.json`; no value is searched. MOTIF seeds 11, 17, 31; encoder seed 11.
- **Compute budget and stopping/checkpoint rule:** CPU only, about 40 minutes. Fixed training lengths.
- **Primary outcome and smallest worthwhile gain:** Test A: cross-fitted macro Recall@20 on hard input, used to select one method. Test B: gain on hard input over the five-input model; smallest worthwhile gain 1.0 point, with a loss of no more than 0.5 point when all inputs are genuine.
- **Paired uncertainty method and independent resampling unit:** `analyze_next.interval`, 5,000 paired bootstrap resamples of whole overlap groups after averaging draws and seeds within pathway.
- **Guardrails and mechanism checks:** Shuffled encoder features must not help. Shuffled input weights must not help. The oracle must reproduce P24's figure for the standard models, 1.72 points. Caveat for Test A: the base models that scored a training row were fitted on data that includes the evaluation fold, a second-order dependence; the development evaluation is the clean test. Caveat for Test B: the substituted protein is drawn at random from matched non-members and may be easier to identify than a wrong input in real use.
- **Decision if positive, inconclusive or negative:**
  - Test A: the best method on cross-fitting is selected; if it is within 0.1 point of the linear pointwise model, the linear model is selected. The selected method is frozen.
  - Test B: among rules losing no more than 0.5 point on all-genuine input, the one with the largest hard-input gain is selected; it passes if the gain is at least 1.0 point with its interval above zero.
  - Later step, not part of Stage A: one development evaluation of the frozen fusion and any passing input rule, after the owner's go-ahead. Rule declared now: fusion adds value if it beats MOTIF alone by at least 1.0 point on hard input with its interval above zero. Either way it becomes the comparator for the integration experiment.
- **Protocol fixed on and reviewed by:** 20 November 2026, approved by Carol Kiekhaefer as part of the next-stage proposal. Machine-readable settings are in `protocol.json`.

Changes to this plan after outcomes are exploratory amendments. All attempted scientific runs are registered, and excluded technical attempts are kept with their reasons.
