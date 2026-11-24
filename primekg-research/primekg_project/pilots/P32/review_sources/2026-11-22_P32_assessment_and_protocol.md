<!--
SOURCE: External assessment of pull request 13 and proposed P32 protocol
Provided by Carol Kiekhaefer on 22 November 2026; written with OpenAI/ChatGPT assistance.
Original file: P32_Assessment_and_Protocol.md
Stored unedited below this header. Claude's checked assessment is in ../REVIEW_ASSESSMENT.md.
-->

# From a reproducible baseline to a testable architectural contribution

Prepared for Carol Kiekhaefer, her mentor and student collaborators • 22 November 2026

## Recommendation

Adopt the compact refactored package as the working baseline and begin a bounded P32 architecture study. Do not spend another cycle reorganizing the code or searching for an unexplained small gain in the existing final scorer. The next substantive question is whether a query-conditioned graph network can use the permitted whole graph to improve which proteins are considered and how they are ordered.

Make the proposed architectural contribution explicit: retain the source of each supplied protein's messages during learned graph propagation, then compare that design with an otherwise matched network that merges the sources at the start. Compare both with the current procedure. This is a testable architectural hypothesis, not a promise of a gain or a claim that the general idea is unprecedented.

## What I checked, and what the new work establishes

I read the attached Design.pdf, Results.html, README, agent guidance and the relevant modules. I checked GitHub PR13 at commit 6d244ec46c4273311f140319b283b7fe7adf5ad8, including the calibration plan, code and tables; the port-check record; and the four-draw identity audit. I independently recalculated the pathway-average scores from all 107,424 archived rows and verified that their query keys are unique. I also reconstructed the output-budget ceiling from the archived hit/recall denominators: 79.3487%.

I did not repeat the 90 neural-network fits or the complete double-bootstrap simulation in this review. The full-refit and 12-test results are reported by PR13; my direct checks concern the supplied code, archived rows, calculations and inference. Exact archived hit-count reproduction and exact per-candidate score reproduction are different checks; the latter is reported for the first fold, not every score in all folds.

| New result | What it establishes | What it does not establish |
|---|---|---|
| 107,424/107,424 archived hit counts reproduced in the refactored package | The retained experiments can be implemented coherently outside the original collection of pilot scripts. | An independent biological replication or a new accuracy improvement. |
| Strict evidence removal is now the default | Held-out pathway membership records are removed before the specified graph-dependent computations. | That all conceivable semantic shortcuts or annotation biases have been eliminated. |
| CAL1 measures interval coverage | The old intervals under-cover in the empirical simulation; a final interval decision is still needed. | Validation of a 95% procedure for the different 94-group confirmation design. |
| All four input draws now have an identity audit | The wider list's small net benefit contains substantial gains and losses. | That annotation-absent candidates are biologically wrong. |

Keep the original mentor package unchanged and retain unsuccessful pilots in the research archive. New code should enter the compact package as defined arms, following its existing modules and configuration. A new protocol identifier should be part of P32 cache names so altered architecture or training settings cannot silently reuse older fitted results.

## Why Recall@20 is in the forties rather than the nineties

Recall asks: of all the hidden recorded pathway members, what fraction appeared in the twenty reported proteins? It does not ask what percentage of the twenty predictions was correct. The latter is precision against the available annotations.

If a pathway has 50 hidden members and every one of the model's twenty answers is a recorded member, recall is 20/50 = 40%, although precision against those recorded memberships is 100%. Achieving 90% recall would require reporting at least 45 members, which the twenty-answer budget forbids.

| Hidden recorded members | Most recoverable with 20 answers | Maximum Recall@20 |
|---|---:|---:|
| 10 | 10 | 100% |
| 20 | 20 | 100% |
| 30 | 20 | 66.7% |
| 40 | 20 | 50% |
| 50 | 20 | 40% |

In the actual archived cohort, 325 of 746 pathways have more than twenty hidden members. The study gives each pathway equal weight, after averaging its input draws and fitting seeds. Even a perfect model, allowed to choose from every eligible protein, would average only 79.35% Recall@20 under this protocol. Thus 90% is mathematically unavailable without changing the task.

| Quantity on hard input | Recall@20 | Interpretation |
|---|---:|---|
| Current system | 46.14% | Achieved development result. |
| Perfect ordering of the current 256 candidates | 63.68% | Oracle ceiling for this candidate list. |
| Perfect selection from all eligible proteins | 79.35% | Oracle ceiling imposed by returning only twenty. |

The differences are 17.54 points attributable to imperfect ordering within the list and 15.67 points attributable to the list missing members. These are measured oracle gaps, not gains promised to a new model. The current score is about 72.5% of the current list's oracle value; this ratio is useful context, but it is not a replacement metric or a 72.5% accuracy claim.

Uniformly selecting twenty from 10,843 eligible proteins has expected recall 20/10,843, or about 0.184%. That illustrates difficulty, but the scientifically important comparisons are with strong methods, not chance. The strict P26 comparison supports approximately six points from the graph network over learned rules; P27a supports another point from explicit path evidence. Those matched comparisons establish that useful learning is occurring.

Do not divide all pooled hits by all pooled hidden members and expect the published 46.14%: that produces a different, size-weighted measure. Counts also repeat proteins across queries, input draws and fitting seeds; they are not counts of unique biological discoveries.

Suggested spoken explanation: “We allow the model to give only twenty answers. Some pathways have fifty hidden members, so even twenty correct answers score only forty percent recall. Across our dataset, a perfect twenty-answer system could reach seventy-nine percent, not ninety. Our current model reaches forty-six percent. We judge progress by what improves over strong matched comparisons, and by whether we understand the evidence behind those improvements.”

## What the identity audit tells us

On hard input, widening the list preserves 77,139 recorded-member recoveries, loses 4,204, gains 2,324 from the old list and gains 2,562 from newly listed candidates. The net is 2,324 + 2,562 - 4,204 = 682 additional recoveries, corresponding to the reported 0.46-point pathway-average gain. The large movement underneath this small net gain makes final ordering an important target alongside retrieval.

There are two different conversion rates:

- Among newly listed proteins that reach the reported top twenty, 2,562/(2,562 + 9,395) = 21.4% are recorded members.
- Among newly available recorded members on the wider candidate list, 2,562/25,998 = 9.85% reach the reported top twenty.

The first is a recorded-membership rate among reported new candidates; the second is conversion of newly available answers into reported answers. They answer different questions. The remaining annotation-absent proteins are unverified, not established false discoveries. Both findings support testing selection and ordering together; neither establishes that learning will improve them.

## CAL1: useful result, stronger caution than the headline

The principal result is that none of the four methods met the complete acceptance rule written before CAL1. The percentile procedure's empirical two-sided coverage is 92.4% to 94.8%, below nominal 95%. The direction relevant to adoption is closer to target, but not exact: the path-evidence contrast has a lower-bound miss rate of 3.15%, compared with 2.5% intended. That is 126 of 4,000 simulated studies; an approximate 95% Wilson interval is 2.65% to 3.74%. “Close to the nominal rate” is defensible; “fully validated” is not.

The existing positive results are not automatically overturned. Their positive point estimates and paired lower bounds remain informative development findings. CAL1 does not supply adjusted intervals or address repeated model selection, so it should not be used to promise that every decision survives a final corrected analysis.

Three technical qualifications matter:

1. CAL1 used 1,000 inner bootstrap draws, whereas the production interval uses 5,000. The fallback table also uses an empirical rank of the truth rather than the interpolated quantiles used for the main table. Future calibration should use the actual production quantile convention consistently and assess inner-bootstrap Monte Carlo sensitivity.
2. CAL1 resamples 436 training groups. Confirmation involves 125 pathways in 94 groups. Calibration should simulate that smaller design, matching known group-size metadata without inspecting reserved prediction outcomes. Include scenarios with skewed improvements and a few large groups. The empirical training population cannot guarantee coverage in new biology.
3. Reporting nominal 98% intervals while adopting using the lower bound of a nominal 95% interval is possible if explicitly declared, but it can produce a success claim beside a displayed interval containing zero. Prefer one clearly specified primary inferential procedure, selected before reading P32 outer-fold results and before confirmation. A nominal 98% interval's empirical coverage of 96.25–97.8% in these simulations is reassuring but not a universal 95% guarantee.

Also revise the sentence attributing the shortfall to “a symmetric interval”: percentile bootstrap intervals need not be symmetric. Unequal tail errors alone do not isolate the cause of the coverage shortfall. Averaging seeds and input draws before resampling also means this calibration describes pathway sampling conditional on those fitted predictions; it is not a complete estimate of retraining variability.

A small CAL2 follow-up can proceed alongside P32 engineering. It should use the production interval calculation, the planned group design, several simulation seeds and a prespecified coverage/tail-error tolerance. Freeze the chosen procedure before outer-fold comparisons are opened. Keep old intervals labeled with their original method rather than silently replacing them.

## P32: the architectural hypothesis

**Research question:** Does retaining the source of evidence during learned whole-graph propagation improve final pathway completion, beyond merging sources early and beyond a non-graph model using the same recorded evidence?

Today, fixed rules select 256 candidates before MOTIF reasons over their local graph. The path scorer receives eight fixed path summaries. P32 would add a trainable module that can score every eligible protein from the permitted whole graph before the candidate list is finalized.

The proposed source-preserving design is concrete:

1. Start one signal at each of the five supplied proteins. The model is not told which input was substituted. Random input order carries no privileged meaning.
2. Apply shared, relation-aware message transformations over interactions, functions and visible pathway memberships. Keep a separate representation of the evidence originating from each input protein while it travels.
3. For each candidate, combine its five learned representations with a permutation-invariant operation such as a shared encoder followed by mean and maximum pooling. This can represent different support patterns without assigning meaning to input position. Different sources are not assumed statistically independent; they can share records.
4. Predict a correction to the existing rule ordering. The final correction head starts at zero while the internal network is initialized normally. Before learning, the complete selector must reproduce exactly the existing 256-protein list, including tie rules. Verify that the correction head learns first and that gradients subsequently reach internal parameters.
5. Use the new score to select candidates, rank candidates, or both, with the output still limited to twenty.

A compact three-round, 64-dimensional prototype is a reasonable timing candidate: three rounds span the one-to-three-link patterns already used in P27a. It is a proposed starting configuration, not an approved fitted setting. The feasibility check should decide whether it fits the hardware before any outer-fold accuracy is read. More rounds or additional objectives are separate later hypotheses.

This builds on the learned path-reasoning operators of NBFNet and the learned search motivation of A*Net. The invariant combination follows a general Deep Sets principle. These ingredients require attribution. The project-specific architectural claim would concern source-preserving propagation and rule-residual integration on this task, established only if the matched comparisons support it. Do not claim a first-ever architecture without a dedicated novelty review.

## Required comparisons

| Arm | Candidate selection | Final ordering | Purpose |
|---|---|---|---|
| Reference | Existing rules, 256 | Frozen P31-B scorer | Current best procedure. |
| Primary new procedure | Rules + source-preserving GNN correction, 256 | Scorer fitted with the new score | Tests total improvement. |
| Selection only | Same learned correction, 256 | Frozen reference scorer | Tests the new score's selection role. |
| Ordering only | Existing rule list, 256 | Scorer fitted with the new score | Tests the new score's ordering role. |
| Merged-source architecture | Same form of learned correction, but sources combined before propagation | Matched scorer | Tests the architectural source-retention claim. |
| Non-graph comparator | A similarly sized model using rule/path features | Matched scorer | Tests whether message passing adds value beyond the available summaries. |
| Refit control | Existing rule list, 256 | Same new head recipe with no informative added signal | Separates the new signal from extra parameters or refitting. |

The selection-only and ordering-only arms reuse the same trained global network as the primary arm. They are uses of its score, not independently tuned networks. The two architecture variants and non-graph comparator need separate fitting. Shared source-wise weights can keep parameter counts close, but separate source channels cost more computation. Report training examples, optimizer steps, parameter counts, memory and elapsed time; do not call these compute-matched merely because their parameter counts match. If a compute-efficiency claim is intended, include an equal-runtime comparison as a declared additional analysis.

The historical P31 refit result is useful background, but it does not substitute for a contemporaneous matched refit control if P32 changes the final head's input dimension, scaling or optimization.

## Training, assessment and sequence

**Training data.** Use only training-pathway groups. All held-out memberships are removed before every graph-dependent operation, including normalization and global propagation. When forming a training query, also remove its own shared-member group's membership records, following the strict query policy; hiding outer-fold groups alone is not sufficient. Positive examples include hidden recorded members outside the old shortlist; otherwise the retriever cannot learn specifically from its omissions. Comparison candidates should include difficult unrecorded proteins near the 256 boundary and a prespecified sample from the rest of the eligible universe. Use the same sampling and loss in the architecture and non-graph controls. Annotation absence is not a verified biological negative.

**Loss and score fitting.** Begin with a matched pairwise ranking objective so that the first architectural test does not simultaneously change the loss. Compute per-query contributions before averaging to prevent large pathways from dominating. Generate scores for the final scorer using the existing nested cross-fitting design. A hard top-256 operation is discrete; do not describe the full system as differentiably end-to-end unless a separate training mechanism is actually implemented.

**Primary outcome.** Final pathway-average Recall@20 on hard input against P31-B, at the same 256-candidate and twenty-output budgets. Candidate coverage, the oracle ceiling and identity gains/losses are secondary diagnostics. Report absolute performance, paired intervals and estimates for all three seeds. The source-preserving-versus-merged contrast is the key test of the proposed architectural feature; performance versus the reference alone does not establish that feature's value.

**Screen.** Retain the established interpretation of a half-point gain as a planning value, not an additional point-estimate hurdle. Advancement requires the lower bound from the prespecified primary interval to exceed zero and the clean-input lower bound to exceed -0.5 percentage points. Do not select whichever uncertainty method makes a result pass. State the hierarchy of primary and secondary claims before scoring.

**Step 1: feasibility now.** On twenty training-only queries, test evidence masking, exact zero-correction equivalence, permutation invariance, gradients, all-protein output alignment and memory/runtime on the intended machine. Follow with one inner training/validation fit to check that training progresses. Neither step is efficacy evidence.

**Step 2: interval work in parallel.** Complete CAL2 without opening reserved outcomes. It should not postpone architectural coding and timing, but the primary statistical procedure must be fixed before outer-fold results are examined.

**Step 3: bounded comparison.** Run the five grouped outer folds, three fitting seeds and four input draws. Preserve the inner score-generation exclusions required by nested fitting. Fifteen outer fits are not the whole compute cost when the additional two-fold-exclusion fits are needed. Time and budget each architecture accordingly; reuse each network across its selection and ordering arms.

**Step 4: one development bridge.** After the P32 procedure is fixed, evaluate P31-B and the selected P32 procedure together on the same 134 development pathways under a declared protocol. This is a useful transfer check, not untouched confirmation. It need not be a separate precursor that delays P32. If an immediate mentor meeting needs a current-system development result, one declared P31-B evaluation is reasonable, but it does not test the new architecture.

**Step 5: confirmation.** Choose one complete procedure and its comparator, freeze the evaluation protocol, then use the reserved pathways once. If the course deadline prevents the full architecture run, report the pilot at its actual scope rather than present a partly tuned one-seed result as confirmation. Choose the primary procedure and inference before any reserved performance is seen.

## How to interpret the possible outcomes

| Finding | Defensible conclusion |
|---|---|
| New GNN improves final recall and source preservation beats merging | Evidence for both the whole-graph procedure and the specific architectural feature. |
| Both GNN variants improve equally | Whole-graph learning helps; source preservation is not shown to add value. |
| Non-graph comparator matches the GNN | Better use of summaries or training explains the result; message passing is not shown to be necessary for the added gain. |
| Candidate coverage improves but final recall does not | The selector finds more answers, but the final scorer cannot use them effectively. |
| Ordering improves on the same candidate list | The new representation helps prioritization even if retrieval does not improve. |
| No variant improves within the declared budget | Retain P31-B and report a bounded negative result. Do not infer that all whole-graph architectures fail. |

## How to explain the contribution to the mentor

“We now have a reproducible current system, so the next experiment can isolate a new architectural idea. We will let a graph network score proteins before the shortlist is chosen, and test whether keeping track of which supplied protein each message came from helps. The same network's output will be tested in selection, ordering and both roles. We will compare it with a merged-input network and a model without message passing, so a gain can be attributed to a specific design rather than to more parameters or a more favorable candidate list.”

The attribution table should stay honest. Counted rows of borrowed and new components are not a measure of scientific value. The right improvement is to add a clearly labeled proposed-architecture panel and a precise hypothesis/comparator column, then move that row into “tested contribution” only when the experiment is completed. Explicit records and enforceable evidence restrictions create a useful connection to neurosymbolic research; graph connectivity itself is not a logical proof or biological causal certificate.

## Small documentation corrections worth making

- Lead the current results view with 46.14% / 49.75% and its strict cross-fitted cohort; retain 48.85% in a clearly labeled historical development section. The numbers are different evaluations, not a deterioration.
- Replace the README's suggestion that the current model ranks all 10,849 proteins with “search 10,843 eligible proteins, select 256, and report twenty.” The proposed global scorer is what would score all eligible proteins.
- Describe CAL1 as identifying an interval-coverage shortfall with near-nominal lower-tail behavior. No method passed its complete prespecified rule.
- Use “unrecorded candidates” instead of biological “nonmembers” in presentation and audit labels.
- Update the manuscript's calibration paragraph and reproducibility provenance when the team adopts the revised statistical procedure; preserve the distinction between checked archives and independently refitted models.

## Sources

Project and artifact review: https://github.com/cmkiekha/csci-5922-project/pull/13 ; attached Design.pdf pages 6-8 and Results.html. CAL1 source: primekg-research/primekg_project/pilots/CAL1/ at commit 6d244ec46c4273311f140319b283b7fe7adf5ad8. Identity audit: P31/results/identity_audit_all_draws.json at that revision. All quoted gains are development results.

Zhu et al. Neural Bellman-Ford Networks. NeurIPS 2021. https://papers.neurips.cc/paper/2021/hash/f6a673f09493afcd8b129a0bcf1cd5bc-Abstract.html

Zhu et al. A*Net: A Scalable Path-based Reasoning Approach for Knowledge Graphs. NeurIPS 2023. https://proceedings.neurips.cc/paper_files/paper/2023/hash/b9e98316cb72fee82cc1160da5810abc-Abstract-Conference.html

Zaheer et al. Deep Sets. NeurIPS 2017. https://papers.neurips.cc/paper/2017/hash/f22e4747da1aa27e363d86d40ff442fe-Abstract.html

Prepared with OpenAI/ChatGPT assistance. The proposed P32 architecture and training configuration have not been fitted in this review. The research team should approve the final protocol before efficacy evaluation.
