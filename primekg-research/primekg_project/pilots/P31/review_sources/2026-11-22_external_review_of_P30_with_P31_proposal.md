# External review of P30, with the proposal for P31 (original text)

> **Source.** A message written by an OpenAI assistant in response to the P30 results. Carol Kiekhaefer received it on
> 22 November 2026 and passed it to Claude (Anthropic) the same day. Reproduced verbatim below the line; not edited.
> `../EXPERIMENT_PLAN.md` says which points were accepted and where the plan differs.

---

**P30 supports a carefully controlled P31 refit on 256-candidate lists. However, P30 did not test—and should not close the door on—a graph neural network retriever.** I would make P31 a short experiment to establish the stronger baseline, followed by one explicitly scheduled architectural comparison.

I reviewed [PR10](https://github.com/cmkiekha/csci-5922-project/pull/10), including the protocol, implementation, results and independent recheck. I also recalculated the complete-system results from the saved query table. I did not independently retrain the models.

**What the findings mean**

There are two distinct findings:

| Finding | What it supports |
|---|---|
| The trained retriever lost **4.94 percentage points of candidate coverage** against the rules. | Keep the rule retriever over the particular learned models tested. This was a substantial loss, not an inconclusive small difference. |
| Extending the rule list increased final Recall@20 by **0.77 points [0.38, 1.19]**. | Considering more candidates is a promising practical improvement, even without retraining. It warrants follow-up across more clue selections and clean inputs. |

The second result means that recall rose from **45.11% to 45.88%**: approximately **0.77 additional recovered members per 100 hidden members**, using the study’s pathway-averaged calculation. That is a **1.7% relative improvement**.

The larger list produced **233 additional retrieval hits across 2,238 pathway-and-seed evaluations**. These are repeated prediction events, not 233 distinct proteins or newly established biological discoveries.

The positive effect was similar across the three seeds: **+0.83, +0.79 and +0.70 points**. That consistency is encouraging. The remaining limitation is that all three used the same single clue selection for each pathway.

Also, the 45.11% starting value should not be interpreted as deterioration from P27a’s earlier 45.68%. These summarize different sets of clue draws.

**The most informative calculation is the gap between available answers and recovered answers**

I recalculated the following on the **same queries used for the complete-system comparison**:

| Candidate list | Hidden members on the list | Maximum possible Recall@20 | Actual Recall@20 |
|---|---:|---:|---:|
| Current rule list | 63.06% | 57.31% | 45.11% |
| Rule list of 256 | 73.06% | 63.96% | 45.88% |
| Change | **+10.01 points** | **+6.65 points** | **+0.77 points** |

The larger list makes substantially more correct answers available, but the existing ranker recovers only a modest additional amount.

That makes **adaptation to the larger list a reasonable next question**. It does not establish that retraining will succeed: some newly available members may be difficult to distinguish from plausible alternatives.

Nor should we interpret 0.77 divided by 6.65 as the fraction of newly retrieved answers successfully recognized. The larger list also changes graph context and scoring features, so this is not a direct accounting of individual rescued targets.

**I would revise four parts of the discussion**

**1. A failed small retriever is not a reason to require it to succeed before testing a GNN retriever.**

P30’s learned retrievers had **97 or 425 trainable parameters**. They learned from precomputed rule scores and path summaries. They did not learn how information travels through the biological graph.

Testing these inexpensive comparators was useful. However:

> A model that learns from summaries can fail while a model that learns representations from the underlying graph succeeds.

P29 does not resolve this question either. It tested additional processing of evidence for proteins already selected. A graph retriever could change which proteins are selected.

I therefore disagree with making the proposed graph-retriever experiment conditional on P30’s small models passing. Computational feasibility is a legitimate constraint; their negative result is not a scientific veto.

**2. The proposed explanations for the retrievers’ failure remain hypotheses.**

The training objective and sampling scheme may be poorly aligned with selecting the best approximately 115 proteins from 10,843. The strong seed variation also warrants attention.

But the explanation about rank fractions needs correction. Dividing a rank by 10,843 does **not** erase its ordering information. The code then standardizes these features, which largely cancels a constant rescaling. This representation could affect optimization, but “little numerical resolution” has not been demonstrated.

Likewise, a small neural network can represent a “take the better of two ranks” operation. It may fail to *learn* that operation reliably under this recipe; that is different from being incapable of representing it.

A useful repair would be to preserve the exact rule ordering explicitly and train an added correction, rather than asking a randomly initialized model to rediscover the baseline.

**3. Frozen weights do not mean unchanged computation.**

In P30, changing the candidate list also rebuilds:

- The local graph used by MOTIF.
- Candidate representations.
- Rank-based and standardized score features.
- Scaled path-evidence features.

Thus, **+0.77 points is a benefit of the complete wider-list procedure**. It is not yet exclusively a benefit of letting additional proteins compete.

Comparing two lists of equal size controls their size, but their composition can still change the graph and feature distributions. Equal size alone does not remove this issue.

**4. “Reachable” does not mean “identifiable.”**

The 99.6% result means that almost every evaluated hidden member has at least one counted connection to a supplied protein.

That is useful: complete absence of these paths is rarely the problem. However, many unrecorded candidates may also have such connections. A route through a common function or highly connected protein may provide little discrimination.

The appropriate interpretation is:

> Most recorded answers have some available graph evidence. The challenge is distinguishing their evidence from that of competing proteins.

The next descriptive check should compare path support for recorded members and other candidates, accounting for how extensively each protein is annotated.

**How I would design P31**

I would use the question:

> **Can adapting the final scorer to a broader candidate list turn the additional available answers into better predictions?**

First, use the saved P30 scores for a short diagnostic requiring no new training:

- Take the scores computed with the 256-candidate graph.
- Once, allow all 256 proteins to compete.
- Once, allow only the proteins from the original list to compete.
- Do not recompute scores or normalization between those two evaluations.

This isolates the effect of **allowing additional answers under identical scores**. Comparing the restricted version with the original pipeline then measures the combined effect of changed representations, context and normalization.

This is worth doing because it can explain the positive P30 result before training another model.

For the main experiment, I recommend three systems:

| System | Candidate list | What is trained? | Purpose |
|---|---|---|---|
| **A. Original reference** | Original rule list | Nothing new | Preserve the established reference. |
| **B. Wider-list reference** | 256 rule-selected proteins | Nothing new | Measure the benefit of changing the list alone as a complete procedure. |
| **C. Adapted scorer** | The same 256 proteins | Refit the final model that combines MOTIF scores, rule scores and path evidence | Test whether adapting to the wider list adds value beyond B. |

**Keep the MOTIF parameters frozen in this first refit.** Its representations are still recomputed on the wider graph, but its learned weights do not change.

This distinction matters: “refit the ranker” could otherwise mean anything from training a small final scoring model to retraining the GNN. P31 should initially change only the final scoring model. P27b already showed that joint training is not automatically beneficial.

The primary comparison should be **C versus B**, because that isolates the value of adaptation. **C versus A** measures the total improvement over the original procedure.

The protocol should also specify:

- All four existing clue draws, five folds and three seeds.
- Hard inputs as the primary condition, with clean inputs as the safeguard.
- The same strict evidence-removal policy throughout.
- Training-only feature scaling and properly held-out upstream scores for training the final scorer.
- Matched training recipes, apart from the declared candidate-list change.
- Pathway-group uncertainty intervals, recovered-hit counts and seed variation.
- An explicit check that the original-list procedure reproduces the reference.

The possible outcomes have clear implications:

| Outcome | Next decision |
|---|---|
| C improves over B | Adaptation to the larger list helps; carry that procedure forward. |
| B improves over A, but C does not improve over B | Keep the wider list with the original frozen scorer. Extra training was unnecessary. |
| B’s benefit disappears across additional clue draws or harms clean inputs | Retain the original reference and treat P30’s positive result as limited to the conditions tested. |

A confidence interval spanning zero would leave the adaptation benefit unresolved; it would not prove the systems equivalent.

**How this preserves the architectural goal**

A scorer refit is worthwhile, but **it is not the architectural innovation you have repeatedly identified as the project’s central goal**. I would therefore schedule the graph-retriever experiment now, rather than allowing P31 to become another prerequisite for an indefinite series of baseline refinements.

My preferred architectural experiment remains a **query-conditioned graph retriever**, with an important addition suggested by P30:

\[
\text{retrieval score}
=
\text{fixed rule score}
+
\text{learned graph correction}.
\]

Here, “fixed rule score” means a score constructed to reproduce the existing rule ordering exactly. Initialize the learned correction to zero, so the new model starts by reproducing the baseline.

The GNN would then learn corrections from permitted biological connections and the supplied proteins. Its training should emphasize competitors near the retrieval cutoff, while including training members absent from the original shortlist.

This design has three advantages:

1. It does not spend training effort rediscovering the rule baseline.
2. It gives neural message passing a clear job: identify useful exceptions to that baseline.
3. It supports an informative comparison between a correction learned from summary features and one learned through graph propagation.

Starting at the baseline does **not** guarantee that training will improve it. That remains the experimental question.

BioPathNet is a relevant published foundation because it learns path-based representations through biomedical graphs, with task-focused training and background relationships used for message passing. Its results justify considering the approach, not assuming it will succeed on our pathway-completion benchmark. [nature.com](https://www.nature.com/articles/s41551-025-01598-z.pdf?error=cookies_not_supported\&code=0a87446a-bbb1-48df-be7e-d82a5f7bb119\&utm_source=chatgpt.com)

For Velasquez, the potentially interesting contribution is the tested relationship between an explicit rule-based procedure and a trainable graph component. The novelty would need to reside in the precise architecture, training and demonstrated behavior—not simply in adding the word “neurosymbolic.”

**My recommendation is to declare P31 with these controls, then proceed to one bounded graph-retriever comparison regardless of whether the small P30 models succeeded.** Retain the rule retriever as the strong comparator, settle interval calibration before confirmation, and keep the reserved pathways closed until the complete procedure is selected.

The research has now identified a more specific challenge: **the graph usually contains some route to the recorded answer, and broader retrieval makes more answers available, but the system still struggles to recognize which connections deserve priority.** That is a defensible target for the architectural work.