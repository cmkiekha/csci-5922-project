# Results note

## In plain language

**What the experiment was.** The system is given five proteins from a biological pathway, one of them deliberately wrong, and asked to name the pathway's other recorded members. We count how many land in its top 20 (Recall@20). Until now every comparison started from MOTIF, a pretrained graph neural network. P26 asked what MOTIF itself contributes, by building the same system three ways: with no graph network at all (two simple rules, combined by a small learned model), with ULTRA (the older network MOTIF was built from), and with MOTIF. A smaller test asked whether the choice of training loss explains a difference seen in P25.

**Objectives.** (i) Measure what a graph network adds to a learned combination of the rules. (ii) Find out whether this particular network matters or a comparable one would do. (iii) Isolate the loss from the rest of the combiner's training recipe.

**Figure.**

![Recall for three systems, with and without the two rules](figures/fig1_what_the_network_adds.png)

*Figure 1. Each row is one way of building the system. Blue is the network's own score; orange adds the two rules through a learned combiner. The arrow is the primary contrast.*

**What we found.** All on the 746 training pathways, every score produced by models that never saw the pathway's group.

- *A graph network is worth about six points.* MOTIF plus rules reaches 45.68%; learned rules alone reach 39.39%. The difference is +6.30 points [+5.44, +7.14], and it is 6.2 to 6.4 for each of the three seeds. The declared rule (at least 1.0 point, interval above zero) is met.
- *Which network matters far less.* ULTRA plus rules reaches 45.06%. MOTIF is ahead of ULTRA by 0.87 points [+0.60, +1.12] alone and 0.62 [+0.40, +0.83] with rules: a real difference, smaller than one point.
- *The rules help either network by about one point.* +0.89 [+0.62, +1.17] for MOTIF and +1.14 [+0.85, +1.44] for ULTRA.
- *The loss was not the reason.* With one code path and only the loss changed, the pairwise and pointwise combiners are level: −0.01 points [−0.11, +0.07]. Both gain about 0.9 over MOTIF alone.

**What we infer.**

1. The fine-tuned graph network carries most of the system's performance; the rules are a complement, not a substitute.
2. Under this recipe the backbone is a small lever: about the size of adding the rules, and a seventh of what any network adds. A trial of a newer backbone is not what these results call for.
3. The complement is not specific to MOTIF. Whatever the rules capture is left unused by ULTRA's final scores as well.
4. P25's statement that a ranking loss is what made the combiner work is withdrawn. The difference seen there came from other parts of that recipe.
5. P25's fusion gain was not inflated by the way it was cross-fitted: with full nesting the estimate is essentially the same (+0.89 here against +0.85 there for the same inputs).

**Limits.** Training pathways scored out of fold support development decisions; they are not a confirmation on untouched pathways. ULTRA was fine-tuned with a recipe chosen for MOTIF, and the two checkpoints were pretrained on the same graphs with different schedules, so the MOTIF-against-ULTRA difference is between two pipelines, not two architectures.

## Record

- **Experiment ID and linked protocol:** P26, what does the graph network add? [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md), [protocol.json](protocol.json). First experiment of the sequence P26, P27a, conditional P27b, reserved-pathway confirmation, agreed with Carol Kiekhaefer on 20 November 2026.
- **Source commit, environment and hashes:** Source `5e4387a`. Plan, protocol, code and Stage 0 outputs committed at `f38f9b6` before any backbone or combiner fit. Environment as P23 to P25. ULTRA checkpoint SHA-256 `fdedc01b…133c18`.
- **Completed fits and query counts:** 2,984 queries (746 training pathways, draws 20 to 23, hard input). 75 new backbone fits (30 MOTIF with two folds held out; 45 ULTRA with one or two folds held out); the 15 single-fold MOTIF models are reused from P24. 150 combiner fits (ten arms, five outer folds, three seeds). 107,424 result rows. Development pathways scored: 0. Reserved pathways scored: 0.
- **Excluded technical attempts and reasons:** None. No arm was dropped; the run finished inside the budget.
- **Absolute Recall at 20 (nested folds, hard input, mean of three seeds):**

  | Arm | Recall@20 |
  | --- | ---: |
  | Learned rules alone | 39.39% |
  | Learned rules plus descriptors | 40.40% |
  | ULTRA alone | 43.92% |
  | MOTIF alone | 44.79% |
  | ULTRA plus rules | 45.06% |
  | ULTRA plus rules and descriptors | 45.18% |
  | MOTIF plus rules, linear pairwise | 45.66% |
  | MOTIF plus rules, linear pointwise | 45.67% |
  | MOTIF plus rules | 45.68% |
  | MOTIF plus rules and descriptors | 45.88% |

- **Difference from strongest matched comparator in percentage points:**

  | Contrast | Difference |
  | --- | --- |
  | **Primary: MOTIF plus rules minus learned rules alone** | **+6.30 [+5.44, +7.14]** |
  | ULTRA plus rules minus learned rules alone | +5.68 [+4.85, +6.46] |
  | Learned rules alone minus MOTIF alone | −5.41 [−6.31, −4.44] |
  | MOTIF plus rules minus MOTIF alone | +0.89 [+0.62, +1.17] |
  | ULTRA plus rules minus ULTRA alone | +1.14 [+0.85, +1.44] |
  | MOTIF alone minus ULTRA alone | +0.87 [+0.60, +1.12] |
  | MOTIF plus rules minus ULTRA plus rules | +0.62 [+0.40, +0.83] |
  | With descriptors: MOTIF plus rules minus learned rules | +5.49 [+4.56, +6.56] |
  | Descriptors added to learned rules | +1.01 [+0.39, +1.59] |
  | Matched loss check: pairwise minus pointwise | −0.01 [−0.11, +0.07] |
  | Reference: MOTIF's score through the combiner minus MOTIF alone | −0.00 [−0.01, +0.01] |

- **Paired uncertainty interval:** `analyze_next.interval`, 5,000 resamples of the 436 overlap groups after averaging draws and seeds within pathway.
- **Seed range and compute cost:** Primary difference by seed: 6.37, 6.20, 6.32 points. Wall time on two CPU cores: about 23 minutes (ULTRA frozen computations 2, backbone fits 8.5 at about 13 seconds each, scoring 1.5, combiner fits 10.5, analysis under 1). Trainable parameters: 50,049 for either backbone (181,185 total for MOTIF, 168,705 for ULTRA); 65 to 177 for the network combiners, depending on the number of inputs.
- **Candidate coverage and attainable ceiling:** Unchanged from P24: every arm reorders the same candidate lists (coverage 64.3%, ceiling 58.4% on training pathways).
- **Masks, frozen-weight and gradient checks:** Gate 0 passed before the run (`results/selftest.json`): strict checkpoint load; our implementation gives the same hit count as the released forward pass on 40 training queries for both backbones (scores differ by up to 0.33 for MOTIF and 0.64 for ULTRA; cause not identified, and the same implementation has been used for MOTIF throughout); gradients reach only the 20 declared parameter tensors. `motif_alone` equals P24's saved hit counts on all 8,952 rows. Rescoring MOTIF's own score through the combiner changes nothing. Independent recheck (`recheck.py`): every estimate identical, intervals from a separately written bootstrap within 0.03 points, both primary arms refitted with separately written code for one outer fold and seed with zero hit mismatches, no overlap group in more than one fold, and no inner score from a model that saw the query's own fold.
- **Interpretation in ordinary language:** See the plain-language section. In one sentence: a fine-tuned graph network adds about six points to what learned rules achieve alone, MOTIF is ahead of its predecessor by less than one, and the training loss of the combiner does not matter once everything else is held fixed.
- **What this does not establish:** Any result on development or reserved pathways. That MOTIF's architecture is better than ULTRA's: recipe and pretraining schedules differ. That ULTRA could not match MOTIF under a recipe tuned for it. Why P25's pointwise combiner did worse; only that the loss alone is not the reason. The descriptor arms and the ULTRA arms are secondary and descriptive.
- **Decision and next experiment:** By the declared rule, the graph network adds value: +6.30 points with the interval above zero. Gate 1 of the plan: MOTIF stays as the backbone and the frozen P25 fusion stays as the comparator for P27a. Because the loss check found no difference, P27a keeps the pairwise objective for continuity rather than necessity. Next: freeze the path definitions and run the 20-query timing benchmark for P27a, then commit its protocol.
- **Paths to predictions, checkpoint release asset and analysis:** `results/decision.json`, `results/summary.csv`, `results/contrasts.csv`, `results/scores.csv.gz` (per query, seed and arm), `results/backbone_training.csv`, `results/selftest.json`, `results/independent_recheck.json`, `figures/`, `planning/` (power script and its outputs). Code: `p26.py`, `recheck.py`, `figures.py`. Fitted backbones, ULTRA views and per-candidate scores are in `p26_cache/` (not in Git); `p26.py all` regenerates them in about 25 minutes from the P24 cache.

A null result is a result. Do not select the best seed or omit unsuccessful
variants from the record. Separate software checks from scientific evaluation.

## Amendment and corrections (appended 21 November 2026)

Nothing above has been edited. An external review of this note led to one amendment and four corrections of wording.

1. **Evidence policy.** "Every score produced by models that never saw the pathway's group" is too strong. The pathway was never a training question, but its membership records were in the background graph while those models were trained. The comparison has been repeated with those records deleted before anything is computed (`AMENDMENT_1_PLAN.md`, `AMENDMENT_1_RESULTS.md`). Under the strict policy the primary contrast is +6.03 points [5.23, 6.81], against +6.30 here, and the verdict is unchanged. Every system scores about one point lower. The numbers in this note are from the lenient evidence policy; the strict numbers are the reference from now on.
2. **Self-test.** The score differences of up to 0.33 and 0.64 against the released forward pass have a known cause, already described in `motif_stage3/CPU_IMPLEMENTATION_NOTE.md`: the released CPU routine drops the incoming messages of the final node of a graph. With one padding node the two agree to 8e-6. The amendment's self-test compares scores, layer states, rankings and gradients instead of hit counts.
3. **Loss.** "The loss was not the reason" should read: changing the loss alone produced no meaningful difference under the matched recipe.
4. **Fusion gain.** "P25's fusion gain was not inflated by the way it was cross-fitted" should read: the nested reanalysis retained a similar fusion gain. Both estimates used the lenient evidence policy.
5. **Power planning.** `planning/power.py` first simulated about 161 reserved pathways; there are 125 in 94 groups. The corrected script reports a lower chance of detecting a half-point gain and is described in the amendment.
