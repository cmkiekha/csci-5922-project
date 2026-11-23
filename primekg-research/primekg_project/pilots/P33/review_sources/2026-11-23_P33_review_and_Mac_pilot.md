<!--
SOURCE: External review of pull request 14 (P33) and proposed compact pilot
Provided by Carol Kiekhaefer on 23 November 2026; written with OpenAI/ChatGPT assistance.
Original file: P33_Review_and_Mac_Pilot.md
Stored unedited below this header. Claude's assessment is in ../REVIEW_ASSESSMENT.md.
-->

# From input reliability to a compact architectural experiment

Prepared for Carol Kiekhaefer and collaborators • 22 November 2026

## Recommendation

Keep the current unweighted reference system. Begin a compact architectural pilot that trains a small, source-preserving graph neural network beside the frozen reference. Run interval calibration and a declared stress-test design in parallel. The large whole-graph architecture remains a later scale-up; its full compute cost should not block a smaller, well-controlled architectural test.

The immediate hardware decision requires the Mac's processor/chip, memory, macOS version and working Python environment. No training speed or memory fit has been measured on Carol's Mac. The accompanying Mac_Readiness_Check.py collects those details without installing software or reading study data.

## What was reviewed

GitHub pull request 14, commit 98b5ff941ad23c31c66bb6ea9c01bda7db4d99c2: P33's declared plan, amendment, implementation, results note, detection summary, contrast table and exploratory breakdown; the current evidence scorer; and the assessment of the earlier P32 review. The submitted figures agree with the reported contrast table. This review did not refit P33, independently reconstruct all per-query results, or run a Mac experiment.

## What P33 shows

The detector learns to recognize the simulated substitute from how a supplied protein connects to the other four. Its estimates become weights in three places: the rules, query links in the frozen graph network, and pooling in the frozen evidence scorer. The detector is trained, but the downstream graph network and scorer are not retrained for the new weighted inputs.

| Finding | Interpretation |
|---|---|
| Learned weighting: -0.29 points on hard input; -0.85 on clean input | The tested plug-in weighting procedure should not replace the reference. The negative direction is consistent across the reported fitting seeds. |
| Detector AUC 0.9263 | A randomly selected genuine input usually receives a higher score than a randomly selected substitute in the pooled hard-query predictions. This is not 92.6% accuracy at identifying the substitute within a five-input query. |
| Lowest-scored input is the substitute in 73.79% of hard queries | This is the more direct five-way identification measure. Only 34.45% of substitutes score below the fixed 0.5 threshold. |
| Oracle zero-weight intervention: +1.113 points | Correctly identifying the substitute and ignoring it in the specified frozen pipeline helps. It is a benchmark intervention, not a universal ceiling on new architectures. |
| Harm grows across substitute-score bands | In an exploratory analysis, substitutes the detector considers more genuine are associated with greater benefit from oracle removal. This motivates a new test; it does not establish the complete causal explanation. |

The model was trained on equal numbers of hard and clean queries, giving 90% genuine input labels overall. A high AUC does not establish that its output probabilities are calibrated, or that using probability directly as a contribution weight is optimal. Genuine membership and usefulness to a particular prediction are distinct targets.

An intuitive example: a supplied protein may connect an otherwise familiar pathway region to an additional biological function. It can look unusual compared with the other inputs yet be useful for finding less obvious members. A detector trained mainly to recognize similarity can discount that useful difference. The clean-input control is consistent with this explanation, but does not establish that the least typical protein is always the most valuable one.

## Statements to revise before publication

1. Replace “the whole prize is 1.1 points” with “zero-weighting the known substitute improves this frozen procedure by 1.1 points.” The experiment did not optimize all possible weights, retrain the system, or test every architecture.
2. Replace “no reliability scheme can recover the other 2.5 points” with “about 2.5 points remain between this oracle intervention and the five-genuine-input condition.” This is a sequential contrast for these procedures. It is not an irreducible information-theoretic bound.
3. Replace “input reliability is settled” with “this detector and direct probability-weighting procedure are not adopted.” The declared jointly trained stage was not run.
4. Replace “the frozen system cannot be the problem” with “the frozen system benefits from the tested oracle weights.” That does not rule out a mismatch between the learned soft weights and the conditions under which the downstream models were trained.
5. Replace “only ranking loss can teach usefulness” with “ranking loss is the cleanest primary training objective for the next comparison.” Other objectives or auxiliary information could help, but are untested.
6. Replace “realistic substitutes are necessarily more damaging” with “graph-near substitutes form a plausible, harder stress condition to test.” Their biological realism and greater harm have not been established.
7. Report 46.14% as “strict cross-fitted performance on 746 training pathways.” Reserve “development pathways” for the distinct 134-pathway cohort.

The three single-stage interventions are useful, but their gains cannot be added or interpreted as independent shares of a mechanism. Candidate selection, graph context, scaling and scoring interact. Similarly, the relaxed order-invariance gate supports the tested numerical tolerance and top-20 stability in the tested cases, not exact order invariance on every possible query.

## What is practical on a Mac

| Work | Practical assessment before hardware timing |
|---|---|
| Recalculate tables, plots, identity audits and uncertainty intervals | Strong local candidates; CPU work. The nested calibration can be lengthy and should be vectorized and timed. |
| Fit small scorers or set-attention models from saved arrays | Strong local candidates on a compatible CPU installation; Apple GPU acceleration can be tested if available. |
| Train a compact GNN on fixed local query graphs | A reasonable local pilot, conditional on graph sizes and a real-query forward/backward timing gate. |
| Precompute graph propagation and train a small neural decoder | A practical lower-cost alternative; graph preprocessing is separate from neural fitting. |
| Run all nested whole-graph, five-source, multi-seed fits | Decide from measured wall time and peak memory. The 2-core environment's time is not the Mac's time, and five source channels need not imply exactly five times wall time. |

For an Intel Mac, begin with CPU-only checks and a compatible, pinned package environment. For Apple silicon, PyTorch's MPS backend can use the GPU for supported operations. More memory helps with batches and cached graphs, but model size alone does not determine runtime. There is no defensible promise of an overnight full study without the chip, RAM and timing results.

The current code has concrete portability issues: it forces multiprocessing `fork`; one scorer stage relies on worker state inherited from its parent; SciPy sparse preprocessing runs on CPU; and `.numpy()` calls assume CPU tensors. Changing `fork` to `spawn`, or changing a model's device to `mps`, is not a complete port. Start with a single-process CPU path and explicit state loading. Then compare supported GPU scores and gradients against CPU before relying on GPU fits. Keep the bootstrap calculation in CPU double precision.

The current official Apple and PyTorch documentation describes different release versions and therefore different minimum macOS versions. Choose a pinned version compatible with this project's dependencies and the installed OS; do not upgrade packages indiscriminately. An `is_available()` check is useful, but is not a test that every sparse operation in this project works on MPS.

## Preferred local architecture: source-preserving graph correction

**Question.** When the candidate list is fixed, does keeping the origin of each supplied protein's evidence during learned graph propagation improve final ranking?

**Plain-language description.** Keep today's predictions. Train a small additional graph network to look for evidence that should move a candidate up or down. Each starting protein sends a separately identifiable signal. The network learns from whether its corrections help recover recorded members, rather than being told that unusual proteins are unreliable.

**Proposed implementation.**

- Keep the reference's 256 eligible outputs fixed for each query. All arms see the same permitted local biological graph, with the same evidence masks and any context-node cap. A 512- or 1,024-node cap is only a timing candidate, not a setting to adopt without checking retained paths; all 256 outputs must remain present.
- Use a small new GNN branch, initially two message-passing layers and 32 hidden features, with different learned transformations for different relation types. All parameters of this new branch are trainable. MOTIF and the retained evidence scorer remain frozen.
- Preserve five source channels through the new branch, with shared learned parameters. A channel identifies the input from which evidence originated; it does not label that input as genuine, and channels are not assumed statistically independent.
- Combine the five candidate representations by an order-invariant operation after propagation. Start with mean/maximum pooling; adding attention is a separate architectural hypothesis, not a requirement for the first test.
- Return a correction delta to the frozen reference score. Initialize only the final correction layer to zero so the initial complete system reproduces the reference exactly. Initialize internal layers normally and check gradient flow after the first update.
- Train on a matched ranking objective, with equal query contributions. Include hard and clean training inputs in a declared proportion and match this across newly fitted controls. The model receives no indicator naming the substitute. Candidate labels represent recorded memberships; absent annotations are comparison candidates, not verified biological negatives.

This is an architectural experiment because the new graph transformations are trained. It is distinct from P33's post-training scalar weights, from adding path summaries inside the final part of MOTIF, and from a network whose nodes represent shared database records. It tests propagation on the biological graph while retaining the source of the evidence. Earlier null results remain relevant, and a gain is not promised.

| Arm | Role |
|---|---|
| Frozen current procedure | Exact baseline and zero-correction check. |
| Source-preserving GNN correction | New architectural proposal. |
| Matched GNN with sources merged before propagation | Tests whether retaining source information during propagation matters. |
| Capacity-matched non-graph correction using the permitted path summaries | Tests whether extra trainable capacity or better use of summaries explains a gain. |

Make source-preserving versus merged-source propagation the declared architectural contrast. Report both against the current procedure. Source preservation is supported only if it beats the merged comparator; an improvement over the reference alone is insufficient. Match information, training examples and tuning opportunity, and report parameter counts and compute separately.

Reuse existing strict, nested out-of-fold reference scores. Do not train the correction on in-sample reference scores. If a separate learned combiner is fitted on new GNN scores, obtain those scores with inner cross-fitting too. A jointly fitted residual branch and correction head can avoid adding a separate stacker; its test fold must still be entirely excluded.

This local pilot measures ranking, not retrieval. It cannot recover a target missing from its fixed 256 outputs. A positive result would motivate the same source-preservation hypothesis in the larger whole-graph selector; a local null would not automatically reject the whole-graph version.

## Other useful local architectural options

**Lower-cost global option: precomputed propagation plus learned source combination.** Compute a prespecified bank of relation- and distance-specific graph signals under the strict evidence masks, retaining each starting protein separately. Train a compact decoder that scores all eligible proteins in chunks. This follows the efficiency principle of SIGN: expensive graph propagation is separated from repeated neural fitting. The graph operators are fixed in this option, so describe it as a decoupled graph model, not as end-to-end learned message passing. Hold the propagation features fixed while comparing separate-source and early-merged decoders. Distinguish it from the earlier small retriever: the added inputs are multi-scale propagation features, not merely another network over the same rule scores. It needs a matched refitted small-retriever comparator.

**Cheap interaction test: attention across the five sources.** A small Set Transformer-style module can learn how one source changes the interpretation of another. Test it against the existing mean/maximum scorer with exactly the same features and parameter budget. This is a neural aggregation experiment; alone it is not a new message-passing GNN. Earlier weighting null results make this a secondary option rather than the main study.

**Later training innovation: masked-context latent prediction.** If a compact encoder shows useful signal, compare the same architecture and ranking loss with and without a JEPA-inspired auxiliary objective. The added objective predicts a withheld representation from a permitted view, with a frozen or slowly updated teacher, stop-gradient and collapse checks. Give the control the same compute; add a shuffled-target control. Teacher masks must respect the strict split and never provide target membership answers. Earlier latent-encoder nulls mean this should be a precise new test, not a claim that adding JEPA necessarily helps. It changes training, and should follow the basic architecture comparison rather than obscure it.

## Order of work and decisions

1. Identify the Mac and Python environment. Test a single-process CPU reproduction on real queries before enabling acceleration.
2. Run CAL2 and define a graph-near substitute stress condition in parallel with architectural engineering. Keep the original hard condition primary and clean input as a safeguard. Choose substitutes using permitted graph proximity and a rule fixed beforehand, not whichever proteins most damage the model. Do not call annotation-absent substitutes proven nonmembers.
3. Run a 20-query forward/backward and memory check for both new architecture arms. Time graph preparation separately from training. No claim of model efficacy comes from this check.
4. Run one inner training/validation fit to establish feasibility, then freeze the size, training budget and comparison rules before reading outer-fold performance. The full comparison uses five grouped folds, three training seeds and four input draws, subject to a declared feasible budget. Count all required inner fits in the time estimate.
5. Report final Recall@20, recovered-target identities, paired group intervals and individual seed results. Candidate coverage is fixed in this local study. Complete interval selection before the outer-fold comparison; retain the established half-point design value and clean-input safeguard without inventing a post-result threshold.
6. Advance the new feature only if its matched architectural comparison supports it. Scale a selected design to whole-graph retrieval and ordering when compute permits, then use the separate development and reserved sets according to a frozen protocol.

## References and source record

Project review: https://github.com/cmkiekha/csci-5922-project/pull/14 at commit 98b5ff941ad23c31c66bb6ea9c01bda7db4d99c2. P33's primary outcomes are strict cross-fitted training-pathway estimates.

Zhu et al. Neural Bellman-Ford Networks. NeurIPS 2021. Learned path-reasoning operators motivate the compact relation-aware branch; this is not a claim of reproducing the complete published architecture. https://papers.neurips.cc/paper/2021/hash/f6a673f09493afcd8b129a0bcf1cd5bc-Abstract.html

Frasca et al. SIGN: Scalable Inception Graph Neural Networks. 2020. Precomputed graph operators motivate the lower-cost global alternative. https://arxiv.org/abs/2004.11198

Lee et al. Set Transformer. ICML 2019. Attention-based permutation-invariant aggregation motivates the optional source-interaction comparator. https://proceedings.mlr.press/v97/lee19d.html

PyTorch MPS documentation: https://docs.pytorch.org/docs/2.15/notes/mps.html ; Apple Metal guidance: https://developer.apple.com/metal/pytorch/ . Version-specific requirements must be checked against the installed package.

Python multiprocessing documentation: https://docs.python.org/3/library/multiprocessing.html . macOS uses spawn by default; forced fork requires care and state-dependent code must be ported explicitly.

Prepared with OpenAI/ChatGPT assistance. No new biological model was fitted for this review. Proposed architecture, width, graph cap and training choices remain subject to a declared feasibility check and final protocol.
