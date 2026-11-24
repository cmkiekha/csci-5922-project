# Experiment plan

- **Experiment ID and owner:** P24, three diagnostics. Owner: Carol Kiekhaefer. These are Experiments 1, 2 and 3a of the next-stage proposal of 20 November 2026.
- **Question in one sentence:** Where are recorded members lost, how much of the input effect comes from the substituted protein rather than the missing genuine one, and would better retrieval recover members the current list excludes?
- **Specific change and rationale:** No model change. Saved results put the metric cap at 84.9%, the list ceiling at 61.0% and fine-tuned MOTIF at 47.8% on development pathways, and show a 4.2-point difference between five genuine inputs and four plus a substituted protein. These diagnostics locate the losses before any improvement is attempted.
- **Primary comparator and matched controls:** D1 is descriptive. D2 compares three input conditions (four genuine; four genuine plus X; five genuine) with the same hidden members scored in each, once with the candidate list fixed and once with it rebuilt. D3a compares the current list with larger eligible pools and with a third list of matched size from a cross-fitted encoder.
- **Data/input hashes and source commit:** `edges.npz` SHA-256 `545b43df…fd2906`. Source commit `99b9489`. Same environment as P23, in which the saved P18 results replayed exactly.
- **Training groups and inner validation groups:** The 436 training overlap groups are split into five folds by a fixed hash. Every pathway is scored by models fitted without its fold. There is no tuning.
- **Reserved pathways remain unscored:** yes. Development pathways are not scored either.
- **Candidate policy and evidence mask:** P18 lists (top 64 by vote and by walk) with the query's whole overlap group masked, except where D2 rebuilds the list and D3a varies it by design.
- **Trainable modules and parameter count:** The P18 recipe, 50,049 trainable parameters per MOTIF fit. D3a encoders use the P23 frozen configurations, 289,536 parameters.
- **Optimizer, learning rates considered, updates, epochs, seeds:** MOTIF: AdamW, learning rate 1e-4, four epochs, seeds 11, 17, 31, thirty fits (five folds, three seeds, two training variants). Encoders: P23 settings, seed 11, ten fits. No learning rate or configuration is searched.
- **Compute budget and stopping/checkpoint rule:** CPU only, about one hour. Fixed training lengths.
- **Primary outcome and smallest worthwhile gain:** D2: H, the harm of the substituted protein, and B, the benefit of one more genuine input, in Recall@20. D3a: change in the list ceiling at matched list size. Thresholds are below.
- **Paired uncertainty method and independent resampling unit:** `analyze_next.interval`, 5,000 paired bootstrap resamples of whole overlap groups after averaging draws and seeds within pathway.
- **Guardrails and mechanism checks:** A row built by the new code with nothing removed must equal the cached P18 row. Four-input queries are outside the training conditions of the standard models, so D2 is decided on models trained with both input counts and the standard models are reported alongside. X is a recorded non-member, not necessarily a biologically irrelevant protein.
- **Decision if positive, inconclusive or negative:**
  - D2: bad-input handling (proposal Experiment 5) proceeds only if H is at least 1.0 point with its interval above zero and the plausibility measure separates X from genuine inputs with AUC of at least 0.75. If B is at least two thirds of B + H, effort moves to completion from fewer inputs and to complementary evidence.
  - D3a: controlled expansion with refitting (proposal Experiment 3b) proceeds only if the matched-size third list raises the list ceiling by at least 1.0 point with its interval above zero, or enlarging the eligible pool from 64 to 128 per rule raises the realised Recall@20 of the best global scorer by at least 1.0 point with its interval above zero.
  - D1: descriptive; it sets the split of effort between retrieval and ranking.
- **Protocol fixed on and reviewed by:** 20 November 2026, approved by Carol Kiekhaefer as part of the next-stage proposal. Machine-readable settings are in `protocol.json`.

Changes to this plan after outcomes are exploratory amendments. All attempted scientific runs are registered, and excluded technical attempts are kept with their reasons.
