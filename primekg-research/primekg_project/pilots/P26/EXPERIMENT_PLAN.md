# Experiment plan

## In plain language

The model the project has relied on, MOTIF, is a pretrained graph neural network. P25 showed that a small combiner which reads MOTIF's score next to two simple rules does about one point better than MOTIF alone. What P25 did not ask is the reverse: **how much does the graph network add to the rules?** If a learned combination of the two rules did nearly as well without any graph network, the network would be contributing little. P26 measures that, and asks the same of ULTRA, the older model MOTIF was built from, so we learn whether this particular network matters or any comparable one would do. It also settles a smaller question left open by P25: whether a ranking loss, or the rest of the training recipe, is what made the combiner work.

Everything runs on the 746 training pathways. No development or reserved pathway is read.

## Record

- **Experiment ID and title:** P26, what does the graph network add? First experiment of the sequence P26, P27a, conditional P27b, reserved-pathway confirmation, agreed with Carol Kiekhaefer on 20 November 2026.
- **Research question:** Does MOTIF plus the two fixed rules recover more hidden pathway members than a learned combination of the two rules alone? Secondary: does ULTRA change the answer; does the loss alone explain the P25 recipe difference?
- **Primary hypothesis and justification:** The fused network system beats learned rules alone by at least one point. Prior evidence: without learning, the two rules reach 41.1% against 47.8% for MOTIF on development pathways (P23), and tuning two graph layers beat tuning the head alone by 1.53 points (P18). Neither is a matched test against a learned rules-only combiner.
- **Stage:** Training-pathway comparison with nested group folds. Development and selection evidence, not confirmation.
- **Source commit and environment:** Source `5e4387a`. Environment as P23 to P25. ULTRA checkpoint `upstream/ckpts/ultra_3g.pth`, SHA-256 `fdedc01b…133c18`, as shipped with the MOTIF code release.
- **Data scope:** 746 training pathways, clue draws 20 to 23, hard input (four recorded members plus one substituted protein): 2,984 queries. Folds are the five P24 folds by overlap group.
- **Reserved pathways remain unscored:** yes. Development pathways are not scored either. The power script reads the number of reserved pathways (125) and overlap groups (94) and nothing else about them.
- **Arms:**

  | Arm | What the combiner sees | Role |
  | --- | --- | --- |
  | `rules_only` | vote and graph-walk scores | Primary comparator |
  | `motif_alone` | none (the network's own score) | Reference |
  | `motif_only` | MOTIF's score through the combiner | Reference; expected to change nothing |
  | `motif_rules` | MOTIF's score and both rules | Primary arm |
  | `ultra_alone`, `ultra_only`, `ultra_rules` | the same with ULTRA | Secondary |
  | `rules_only_desc`, `motif_rules_desc`, `ultra_rules_desc` | the same plus degree, annotation count and list size | Secondary |
  | `loss_pairwise`, `loss_pointwise` | MOTIF's score and both rules, linear model | Matched loss check |

- **Fixed settings (nothing is tuned in P26):** Backbones: the P18 recipe as used in P24 (last two entity layers and scoring head trainable, 50,049 parameters for either backbone; AdamW, learning rate 1e-4, weight decay 1e-4, four passes, gradient clipping at 1.0). Combiner: the method frozen in P25 (pairwise loss, 16 hidden units, learning rate 0.003, 15 passes, 64 queries per step, weight decay 1e-4), features = within-list z-score and rank fraction of each score. Seeds 11, 17, 31; combiner seed paired with backbone seed. The recipe was selected for MOTIF in earlier pilots and may disadvantage ULTRA; this is a limitation of the ULTRA arms, not a tuning budget.
- **Nesting:** For outer fold o, the combiner is fitted on queries from the other four folds, each scored by a backbone that held out both the query's own fold and o. It is evaluated on fold o, scored by the backbone that held out o. The outer group is unseen by both the network and the combiner. That needs, per backbone and seed, five single-fold models and ten two-fold models; the 15 single-fold MOTIF models are reused from P24, so 75 new fits in total. Feature scaling is fitted inside each training fold.
- **Matched loss check:** One code path for both arms: the same linear model, standardisation, optimiser (AdamW, learning rate 0.01, weight decay 1e-4), 15 passes, 64 queries per step, the same queries, and each query weighted equally. Only the loss differs: mean pairwise softplus over member and non-member pairs, or mean binary cross-entropy over the query's candidates.
- **Primary metric and matched comparator:** Recall@20, averaged over draws and seeds within pathway and then over pathways. Primary contrast: `motif_rules` minus `rules_only`.
- **Decision rule, declared before any fit:** The graph network adds value if the difference is at least 1.0 point and its 95% interval is above zero. Equivalence is claimed only if the whole interval lies within ±0.5 points. Anything else is unresolved. All other contrasts are secondary and descriptive.
- **Uncertainty:** `analyze_next.interval`: 5,000 paired bootstrap resamples of whole overlap groups.
- **Gate 0 (ULTRA smoke test):** `p26.py selftest` must pass before the ULTRA arms run: strict checkpoint load; our implementation gives the same hit count as the released forward pass on 40 training queries for both backbones; the same number of trainable parameters as MOTIF; gradients reach only the declared parameters; repeat runs identical. If it fails, P26 runs without the ULTRA arms and says so.
- **What has already been looked at:** While checking edge orientation, zero-shot Recall@20 on 40 training queries was computed for both backbones under two orientations. The orientation used is the one that reproduces the released forward pass; it was not chosen for its recall, and no other design choice was made from those numbers. No fine-tuned ULTRA result and no combiner result for any P26 arm existed when this plan was committed.
- **Stage 0 power script:** `planning/power.py`, with its outputs. It replaces the provisional detection table in the planning document. Findings that bear on this plan and the next: (i) a rule that also requires the estimate to reach a threshold is met only about half the time when the true gain equals that threshold; (ii) precision depends strongly on the comparison: on the reserved pathways with three clue draws the simulated standard error is 0.32 points for a contrast like fusion against MOTIF and 0.13 to 0.17 for contrasts between closely coupled systems; (iii) ten clue draws instead of three cut those standard errors by 22 to 31%, and twenty add little more.
- **Budget:** One working session. Order of dropping if it is exceeded: the descriptor arms, then the ULTRA arms. Anything dropped is reported as not run.
- **Guardrails:** `motif_alone` must equal P24's saved hit counts on all 8,952 rows. `motif_only` should not differ from `motif_alone`.
- **What a result would and would not establish:** A positive primary result shows this fine-tuned network adds to learned rules on training pathways scored out of fold. It does not confirm it on untouched pathways. A MOTIF-against-ULTRA difference is a difference between two pretrained pipelines under one recipe, not between architectures alone: the checkpoints share pretraining graphs but not schedules.
