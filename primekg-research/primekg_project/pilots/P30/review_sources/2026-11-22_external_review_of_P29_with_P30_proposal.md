# External review of P29 stage 1, with the proposal for P30 (original text)

> **Source.** A message written by an OpenAI assistant in response to the P29 stage-1 results. Carol Kiekhaefer received it on
> 22 November 2026 and passed it to Claude (Anthropic) the same day. The text below the line is reproduced verbatim and has not
> been edited. Its statements are the external reviewer's. `../REVIEW_ASSESSMENT.md` says which of them were checked here and
> where the P30 plan departs from it.

---

**I recommend pursuing a learned candidate retriever next, while retaining frozen P27a as the reference system.** I would not immediately spend substantially more compute on P29, and I would keep the reserved pathways closed until this final architectural comparison is specified.

P29 provides useful evidence about a particular architectural idea. It does **not** establish that further architectural innovation is unlikely to help.

I reviewed the committed amendment, training code, result tables and recheck report in [PR9](https://github.com/cmkiekha/csci-5922-project/pull/9). I also independently recalculated the candidate-list ceilings from the saved coverage table. I did not independently retrain the models.

**What P29 actually tells us**

The architectural question was sensible: *does explicitly representing the database records shared by several evidence paths help the model identify missing pathway members?*

Imagine that five apparent routes to a protein all depend on the same database record. P29 makes that shared dependence visible to a new GNN. The simpler comparator receives numerical summaries of the evidence, including measures of its concentration.

| Result | Interpretation in ordinary language |
|---|---|
| Shared-record GNN: **+0.14 points**, interval **−0.03 to +0.31** | Its small average improvement is not distinguishable from no improvement under the declared analysis. |
| Summary model: **+0.15 points**, interval approximately **0.00 to +0.32** | Almost the same result was obtained without the additional graph computation. |
| GNN versus summary model: **−0.01 points**, interval **−0.15 to +0.13** | The graph representation provided no demonstrated advantage over those summaries. |
| GNN on clean input: **+0.02 points**, interval **−0.14 to +0.17** | It satisfied the declared safeguard against a substantial loss on clean inputs. |

A gain of **0.14 percentage points** means approximately **0.14 additional recovered members per 100 hidden members**, under the study’s pathway-averaged calculation. It is a small effect.

The saved table also records **290 additional retrieval hits across the repeated hard-input evaluations**. Those are repeated prediction events across clue draws and seeds—not 290 distinct proteins or biological discoveries.

The summary model’s unrounded lower confidence bound is barely positive: approximately **+0.0005 percentage points**. I would not make a meaningful distinction between that borderline result and the GNN’s interval. Bootstrap calibration remains unresolved, and several comparisons were examined.

The strongest supported wording is:

> At the amended training budget, explicitly connecting shared evidence records did not improve pathway completion beyond a comparably sized model given evidence summaries.

That is an informative architectural result, even though it is negative.

**Several parts of the interpretation need qualification**

First, **the training amendment was reasonable, but it changed more than training duration**. Training used fewer clue draws, fewer passes and smaller batches. The number of optimizer updates remained approximately similar, but each update incorporated fewer examples.

Consequently, this tests a particular reduced-budget training procedure. It does not settle what the architecture could achieve with a well-tuned, larger training budget. Conversely, the falling training loss is not evidence that more training would improve unseen-pathway recall: both models could simply become better at fitting their training examples.

The original P29 plan should have included a real-data timing estimate before specifying 60 fits. The timing gate and prospective amendment corrected that planning weakness.

Second, **85% of path weight is not necessarily 85% of useful information**. A low-weight path might contain an unusually informative connection. The cap was applied consistently to the new models, which supports their comparison, but the retained-weight percentage cannot establish that truncation was harmless.

Third, **P28 did not establish that shared-record awareness should improve recall**. It showed that selected predictions depend on particular records. That could motivate an architecture for predicting *fragility or confidence*, as well as an architecture for ranking proteins. P29 tested the latter. It did not test whether its representation could predict which answers would fail under evidence deletion.

Finally, I agree that the expensive structure controls can remain unrun under the amendment. Their absence means we cannot attribute a benefit to shared-node message passing; there is currently no convincing predictive benefit requiring that attribution.

**The most important correction: ranking has not been shown to be exhausted**

I independently calculated the following from the [strict-policy coverage table](https://github.com/cmkiekha/csci-5922-project/blob/2392c1030ae1485d62150bf395752c5fd1ecf62d/primekg-research/primekg_project/pilots/P26/results_strict/coverage.csv), covering 2,984 queries from 746 pathways:

| Quantity | Value | What it means |
|---|---:|---|
| Current P27a Recall@20 | **45.68%** | What the system actually recovers. |
| Perfect ranking of the current candidate lists | **57.50%** | What an imaginary ranker that knows every answer could recover from those lists. |
| Hidden members present anywhere on the lists | **63.35%** | Candidate coverage, before imposing the 20-answer limit. |
| Theoretical Recall@20 if every hidden member were available | **79.35%** | The limit imposed by allowing only 20 answers, given the pathway sizes. |

The 63.35% coverage and 57.50% ceiling are compatible. For example, if a pathway has 40 hidden members and 25 enter its candidate list, coverage is 62.5%, but a top-20 output can recover at most 50%.

These calculations identify two different sources of remaining opportunity:

- **Ranking opportunity:** \(57.50-45.68=\mathbf{11.82}\) percentage points.
- **Candidate-selection opportunity:** \(79.35-57.50=\mathbf{21.85}\) percentage points of additional theoretical ceiling.

Neither amount is a promised achievable gain. Some missing members may have insufficient permitted evidence to identify them.

Nevertheless, these figures support a more careful conclusion:

> The particular ranking extensions tested have produced little additional benefit. Candidate selection is a larger, less explored limitation, while substantial ranking headroom remains.

That is stronger scientifically than saying the fixed-list problem is nearly exhausted.

**The next pilot I would propose**

I would call it:

**P30: Can a learned graph retriever find pathway members that our current rules never consider?**

A *retriever* creates the candidate list. A *ranker* decides which candidates occupy the final 20 positions. P29 changed the ranker; P30 would change the retriever.

The current strict lists contain approximately **115 eligible candidates on average**. This is the relevant current count—not the earlier 64-candidate configuration.

I would organize P30 into three short, connected stages:

| Stage | What we do | What it tells us |
|---|---|---|
| **A. Measure the benefit of searching more broadly** | Extend the existing rule-based retrieval to predefined list sizes, such as 128 and 256 eligible proteins. Measure coverage and the top-20 ceiling. | Whether simply considering more candidates supplies useful additional answers. |
| **B. Train one graph-based retriever** | Train it to select candidates from the full permitted protein universe, including proteins absent from today’s lists. Compare with the strongest rule-based retriever at the **same list size**. | Whether learning improves which proteins are considered, rather than merely considering more proteins. |
| **C. Test the complete prediction system** | Apply the P27a ranking procedure to the different candidate sets under matched conditions. | Whether better retrieval becomes better final Recall@20. |

Stage A should be inexpensive and should not become another extended series of preliminary experiments.

**The architecture I would prioritize**

My first choice is a **multi-clue, query-conditioned graph retriever**, drawing on BioPathNet/NBFNet-style propagation.

In accessible terms:

1. The five supplied proteins initiate signals in the permitted biological graph.
2. Learned transformations determine how those signals travel through different relationship types.
3. Every eligible candidate protein receives a representation describing its connection to the supplied proteins.
4. The model learns which candidates should enter the shortlist.

NBFNet provides a foundation for learning path-based representations through neural message and aggregation operations. BioPathNet adapts this approach to biomedical graphs, including background biological relationships and task-focused training. These are relevant precedents, not evidence that our proposed adaptation will succeed. [arxiv.org](https://arxiv.org/abs/2106.06935?utm_source=chatgpt.com)

The specific architectural comparison would be:

- **Merged-clue retriever:** combine the supplied-protein signals early.
- **Clue-preserving retriever:** retain their separate contributions during propagation, then learn how to combine them for each candidate.

This asks whether knowing *which supplied protein supports a candidate* helps retrieve answers that fixed rules miss. Earlier clue-weighting results make success uncertain, but those experiments addressed ranking within an already selected list. Here, the learned computation can change which answers are considered at all.

The graph propagation and candidate-selection scorer should be trained. This would be an architectural and training experiment, rather than another frozen-model scoring adjustment.

I would describe the proposed contribution as **a set-conditioned retrieval adaptation for incomplete and partly incorrect biological inputs**. Combining existing components is not automatically a novel contribution; the novelty claim must rest on the precise design, its differences from prior work and the controlled evidence.

Flock remains a worthwhile modern comparator because it learns graph representations from sampled walks, sequence encoding and learned pooling. Its published successes concern knowledge-graph link prediction, however, and do not establish superiority for our five-protein pathway-completion task. I would add it only after a real-data timing and compatibility check, rather than launch several expensive backbones together. [arxiv.org](https://arxiv.org/abs/2510.01510?utm_source=chatgpt.com)

**The controls that would make P30 convincing**

The important comparisons are straightforward:

- **Equal candidate budgets:** compare 256 candidates against 256 candidates. Otherwise, a larger list can masquerade as better learning.
- **Strict evidence removal:** delete held-out pathway membership records before retrieval, graph construction, training and caching.
- **Training beyond the old shortlist:** include recorded training members that the old retriever missed. Otherwise, the new model never learns to solve the failure we are targeting.
- **Matched ranking conditions:** changing the candidate set can change score normalization, rank features and local graph context. Frozen weights alone do not hold these constant. Use a common scoring context for the controlled comparison, and separately report complete-pipeline performance.
- **Unrecorded proteins remain uncertain:** they are training contrasts, not biologically verified nonmembers.

For each system, report candidate coverage, the top-20 ceiling, final Recall@20, recovered-target counts, seed variation and computational cost. Also report how many newly recovered answers were absent from the original candidate list.

A higher retrieval ceiling without higher final recall would still be informative: it would show that retrieval found useful answers but the ranker could not recognize them.

**How I would handle the remaining decisions**

I would pause P29 rather than declare the architectural idea disproved. A larger P29 run becomes attractive only if a bounded learning-curve check on internal validation data suggests that the GNN—not just both models together—is beginning to outperform the summary comparator.

I would retain the existing P27a system as the reference and finish uncertainty-interval calibration alongside P30. Repeated testing on the same pathways remains development work, even with careful cross-fitting.

Finally, I would set an explicit endpoint: **one retrieval architecture family, a small predefined set of comparisons, then select the complete procedure for reserved-pathway confirmation**. That procedure includes retrieval, ranking, preprocessing and training—not merely the neural-network name.

For your mentor and Velasquez, I would present the research progression this way:

> “Our development experiments show that graph learning adds value beyond simple rules, and explicit path evidence adds a further modest benefit. More elaborate processing of that evidence has not improved the strongest baseline. We have now quantified a larger limitation: many correct answers never reach the candidate list. Our next architectural experiment trains the graph model to select those candidates, and tests whether it finds additional recorded pathway members under the same search budget.”