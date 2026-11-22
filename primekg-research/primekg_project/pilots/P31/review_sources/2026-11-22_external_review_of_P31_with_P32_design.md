# External review of P31, with a design for P32 (original text)

> **Source.** A message written by an OpenAI assistant in response to the P31 results. Carol Kiekhaefer received it on
> 22 November 2026 and passed it to Claude (Anthropic) the same day. Reproduced verbatim below the line; not edited.
> `../RESULTS_NOTE.md`, section "Corrections after review", says which points were accepted and what was checked.

---

**I would keep system B and proceed to P32—with separate tests of candidate selection and final ranking.** P31 gives us a stronger reference and a clearer architectural question: *Can learned graph computations identify useful proteins that the current rules overlook, or recognize their importance once they are considered?*

I reviewed the [P31 plan, implementation and result tables](https://github.com/cmkiekha/csci-5922-project/pull/12). I did not refit the models.

**What P31 establishes**

| Finding | Interpretation in ordinary language |
|---|---|
| Widening the list improved hard-input recall by **0.46 percentage points** | Considering more proteins produces a small, consistent improvement in the final answers. |
| The gain was positive across all four input draws and all three seeds | The result is less dependent on one favorable selection of starting proteins or training run. |
| Refitting the final scorer changed recall by **−0.01 points**, with an interval of **−0.15 to +0.13** | This particular retraining procedure offers little reason to retain its additional fitting step. |
| Clean-input recall also improved | The benefit of the wider list occurs under both tested input conditions. |
| Much of the additional available information never reaches the final 20 | Better candidate availability creates an opportunity; the current system uses only part of it. |

The **0.46-point gain is modest**—approximately a 1% relative improvement over 45.68% recall. Its value is that it improves the reference procedure consistently without additional model fitting. Wider lists can still increase computation during prediction, so runtime should accompany the performance comparison.

For the course, I would present this as an informative experimental decision, rather than the central architectural accomplishment.

**Four interpretations need refinement**

1. **“The true size is about +0.46” should become “the four-draw estimate is +0.46.”**  
   This is a better-supported estimate than P30’s single-draw result, but it remains an estimate from the current pathways. P30’s draw happened to be the most favorable; that does not imply it was deliberately selected.

2. **The 9.9% and approximately 5% figures describe different quantities.**  
   About **9.9% of newly listed recorded-member instances reach the top 20**. The approximately **5%** figure divides the *net improvement in average recall* by the *increase in average list coverage*. It includes offsetting losses and uses pathway averaging. It should not be described as the fraction of newly listed proteins recovered.

3. **“1,880 members were displaced” is stronger than the code establishes.**  
   The calculation subtracts B’s number of hits from the original list from A’s number of hits. It measures a **net reduction of 1,880 original-list hits**. It does not compare individual identities to distinguish proteins lost from proteins newly recovered within that original list. That identity-level comparison would be a useful, inexpensive follow-up.

4. **The graph-context diagnostic supports a narrower conclusion.**  
   On the tested draw, the additional candidates explain most of the improvement. The context-and-scaling estimate of **+0.08 [−0.18, +0.34]** leaves a small contribution uncertain. It does not establish that context changes never matter.

These corrections do **not** change the decision to retain B.

**The most useful finding is where improvement remains possible**

The reported upper bounds separate two problems:

| Quantity | Recall@20 | Meaning |
|---|---:|---|
| Actual system B | **46.14%** | What the system achieves |
| Ideal ordering of its 256 candidates | **63.68%** | What could be achieved if the system perfectly recognized the recorded members already available |
| Ideal selection and ordering | **79.35%** | The maximum allowed by reporting only 20 proteins per pathway |

Thus, approximately **17.5 points remain within ranking**, and another **15.7 points remain within candidate selection**.

These are mathematical opportunities, not gains that a model is guaranteed to achieve. Nevertheless, they show why we should investigate both stages. P31 does not support declaring either stage “exhausted.”

**The P32 architecture I recommend**

I would describe it to your mentor as:

> **A graph model that learns useful corrections to an established search procedure.** It starts with the current rules, follows biological connections from the supplied proteins, and learns when a protein deserves more—or less—priority.

Its operation would be:

1. Place an input signal at each supplied protein.
2. Pass information through the permitted biological connections.
3. Learn different transformations for different relationship types.
4. Produce a score for every eligible protein.
5. Add a learned correction to the existing rule ordering.

The correction should initially be zero, so the initial candidate list reproduces the rules exactly. The internal network parameters should remain capable of learning; setting every parameter to zero would be inappropriate. Also, starting at the baseline does not guarantee that subsequent training improves it.

This has a sound architectural precedent. **NBFNet** learns operations for propagating and combining path information from a query through a graph. **A*Net** extends this line of work by learning which nodes and edges deserve computational attention. These papers motivate the design; their published results do not predict its benefit on our pathway task. [arxiv.org](https://arxiv.org/abs/2106.06935?utm_source=chatgpt.com)

The potential contribution is the tested combination of rule-guided search, learned biological propagation and controlled evaluation—not a claim that query-conditioned graph propagation itself is new.

**Use four comparisons to determine where the architecture helps**

| Arm | Choosing the 256 candidates | Ordering the final answers |
|---|---|---|
| **Reference: P31 B** | Existing rules | Existing frozen scorer |
| **Retrieval only—primary** | Rules plus learned graph correction | Existing frozen scorer |
| **Ranking only—secondary** | Same existing rule list | Existing score plus the new graph information |
| **Both—secondary** | Learned correction | New graph information also used in ranking |

Use the **same trained graph model across these roles**. Otherwise, differences in training could be confused with differences in where the model is used.

For the ranking arms, retain the original scorer and train a small additional component using out-of-fold predictions. Include a matched component without the new graph information. This checks whether a gain comes from that information rather than merely another fitting opportunity.

A similarly sized model receiving summary features, without message passing, remains essential. A graph model that beats the rules but ties this comparator demonstrates useful learning, while leaving the particular benefit of graph propagation unresolved.

**How I would train and evaluate it**

- **Include hidden members outside the existing shortlist.** Otherwise, training largely teaches the model about proteins the rules already recognize.
- **Include difficult comparison candidates near the selection boundary**, alongside a sample from elsewhere. Treat unlisted proteins as comparison candidates, not verified biological negatives.
- **Match the training loss, sampling procedure and fitting budget** across graph and summary models. P26 showed why we should not attribute improvement to a loss function without isolating that change.
- **Keep the strict evidence policy and grouped folds.** Held-out membership records must be removed before candidate selection, graph construction and feature computation.
- **Make final Recall@20 the primary outcome.** Report coverage, attainable recall, gained/lost prediction identities and computation separately.
- **Fix the interval procedure and decision rule before inspecting P32 performance.** Continue reporting seed variation and the clean-input safeguard.

For the primary comparison, your existing approach remains reasonable: require a positive paired interval against B, use half a point as a planning value, and retain the clean-input safeguard. The secondary comparisons should be identified in advance and interpreted with the multiple comparisons in mind.

**The practical next sequence**

First, benchmark the **exact proposed architecture** on the intended machine. The current timing probe is useful, but it measures a generic implementation. Its larger configuration took about 3.25 seconds per step, so the 5.6-hour estimate should not be carried over to every architecture. GPU timing needs to include memory use, data movement and evaluation.

While that is arranged, complete the interval-calibration work and the identity-level gain/loss audit. Then run the bounded P32 comparison with adequate training and learning curves. Afterward, choose the complete procedure and perform the reserved-pathway evaluation.

For Velasquez, the research story is now:

> **Graph learning contributes substantially to recovering missing pathway members. Explicit connection evidence adds information, and wider search offers further opportunity. We are now testing an architecture that learns where to search and how to use what it finds, with controls that identify which computation earns its benefit.**

I updated the guide and presentation to use P31’s four-draw results. Pages **11–13** contain the revised findings and proposed P32 comparison.

:chatgpt-content-reference{index="2"}[PrimeKG_Research_Guide_and_Script.docx](sandbox:/workspace/scratch/94952591798e/presentation_deliverables/PrimeKG_Research_Guide_and_Script.docx)

::page-preview{page_id="page_3b6fd750509081918b6a1370ff08bf63"}
