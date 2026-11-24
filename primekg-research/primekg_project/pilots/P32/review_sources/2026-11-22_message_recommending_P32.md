<!--
SOURCE: External assistant's covering message recommending P32
Provided by Carol Kiekhaefer on 22 November 2026; written with OpenAI/ChatGPT assistance.
Original file: pasted chat message
Stored unedited below this header. Claude's checked assessment is in ../REVIEW_ASSESSMENT.md.
-->

**My recommendation is to begin P32 as the next substantive architectural experiment.** The refactor has substantially addressed the reproducibility problem. We can now test a specific new design against a dependable reference, rather than continue adjusting the existing final scorer.

I prepared a detailed assessment and proposed protocol, plus an illustration for your presentation:

- :chatgpt-content-reference{index="2"}[P32_Assessment_and_Protocol.pdf](sandbox:/workspace/scratch/94952591798e/p32_review/deliverables/P32_Assessment_and_Protocol.pdf)
- :chatgpt-content-reference{index="3"}[Recall20_Explained.pdf](sandbox:/workspace/scratch/94952591798e/p32_review/deliverables/Recall20_Explained.pdf)
- :chatgpt-content-reference{index="4"}[Editable assessment and protocol](sandbox:/workspace/scratch/94952591798e/p32_review/deliverables/P32_Assessment_and_Protocol.md)

I reviewed the attached package and PR13, independently recalculated the scores from **107,424 archived rows**, and reconstructed the mathematical recall ceiling. I did not repeat the full neural-network training runs.

**The explanation for recall in the forties should begin with the twenty-answer limit.**

Recall@20 asks:

> Of all the recorded pathway members we hid, what fraction did the model recover in its twenty reported answers?

It does **not** ask what percentage of those twenty answers was correct.

Suppose a pathway has **50 hidden members**. The model reports twenty proteins, and every answer is a recorded member:

\[
\text{Recall@20}=\frac{20}{50}=40\%.
\]

Its twenty answers are all correct against the annotations, yet its recall is only 40%. Achieving 90% would require reporting at least 45 answers.

This matters in your actual data: **325 of the 746 pathways have more than twenty hidden members**. I independently calculated that even perfect predictions from the entire eligible protein collection would average **79.35% Recall@20**. Thus, 90% is unavailable under this evaluation protocol.

| Current hard-input evaluation | Recall@20 | Meaning |
|---|---:|---|
| Current system | **46.14%** | Achieved performance |
| Perfect ordering of the current 256 candidates | **63.68%** | Ceiling with the existing candidate list |
| Perfect selection from all eligible proteins | **79.35%** | Ceiling imposed by reporting only twenty |

The remaining opportunity has two substantial parts: approximately **17.5 points in ordering the candidates** and **15.7 points in choosing which candidates enter the list**. These are opportunities measured using perfect-answer calculations—not promised improvements.



A presentation-ready explanation is:

> “We permit only twenty answers, even when a pathway has fifty hidden members. Twenty correct answers would therefore give forty percent recall. Across our dataset, a perfect twenty-answer system could reach seventy-nine percent. Our current system reaches forty-six percent, and our experiments identify where the remaining losses occur.”

That explains the scale without excusing errors. Scientific progress still depends on beating strong comparisons: the strict P26 comparison supports approximately **six percentage points from the graph network**, and P27a supports approximately **one further point from detailed path evidence**.

**The latest work strengthens the research, but its three findings have different meanings.**

The refactor’s exact reproduction is a major engineering achievement. It shows that the retained results can be reproduced within the mentor’s coherent package. It does not constitute another independent prediction study, but it gives the next experiment a much firmer foundation.

The identity audit reveals an important weakness to target. Widening the list gained **4,886 recorded-member recoveries** while losing **4,204**, leaving a net gain of **682**. These are repeated query-level recoveries, not distinct proteins. The small net benefit conceals substantial movement: the system finds additional useful candidates but also displaces previously recovered members. That argues for testing **selection and final ordering together**.

CAL1 needs somewhat more cautious wording than its headline. **None of the four interval methods passed the complete acceptance rule specified beforehand.** The lower-bound behavior is close to its intended rate, but not uniformly exact: the path-evidence comparison exceeded the true value in 3.15% of simulated studies, versus the intended 2.5%.

I would therefore say:

> “CAL1 identified modest undercoverage and relatively close lower-tail performance. We will finalize the interval procedure for the confirmation design before evaluating the selected method.”

A short CAL2 should use the production calculation and the smaller **94-group confirmation design**. This can proceed alongside architectural development; it need not delay coding and timing.

**The architectural contribution I would test is preserving where evidence comes from while the network searches the graph.**

Currently, fixed rules choose the candidate list before MOTIF—the graph-learning baseline—processes the local graph. P32 would introduce a trainable graph module **before that selection is finalized**, allowing it to score every eligible protein.

The proposed design would:

1. Start a separate signal at each of the five supplied proteins.
2. Learn how those signals travel through different biological relationships.
3. Retain which starting protein each signal came from.
4. Combine those learned signals into a candidate score.
5. Learn a correction to the existing rule ordering, initially reproducing that ordering exactly.

In plain language, the network could distinguish “this candidate receives support from several starting proteins” from “many connections repeatedly lead back to the same starting protein.” Keeping the origins visible does not assume those sources are independent.

The decisive architectural comparison is an otherwise matched network that **combines all five starting signals immediately**. If preserving their origins improves performance, we have evidence for that particular design choice.

This approach draws on established foundations: NBFNet learns how information travels and combines along graph paths; A*Net demonstrates learned prioritization during graph reasoning. They provide useful building blocks and precedent, rather than evidence that the proposed biomedical adaptation will succeed. [papers.neurips.cc](https://papers.neurips.cc/paper/2021/hash/f6a673f09493afcd8b129a0bcf1cd5bc-Abstract.html?utm_source=chatgpt.com)

**P32 should separate the new score’s two possible jobs.**

| Comparison | How the new graph score is used | Question answered |
|---|---|---|
| Current procedure | No new score; rule list of 256 | Reference |
| Selection only | Chooses the 256 candidates | Does it find better candidates? |
| Ordering only | Helps order the existing rule list | Does it recognize better answers? |
| Both—primary comparison | Selects candidates and helps order them | Does the complete procedure improve Recall@20? |

The same trained network should supply the score for all three experimental uses. Additional controls should compare source-preserving versus merged-source propagation, a similarly sized model without message passing, and a matched final-scorer refit.

All systems should report twenty answers from 256 candidates. Report computational costs separately: preserving five source channels can require more work even when parameter counts are similar.

**I would initiate this now, in the following order.**

1. **Run the engineering and timing checks:** evidence exclusions, exact reproduction before learning, input-order invariance, gradients, and runtime on the intended machine.
2. **Complete CAL2 in parallel**, then freeze the primary inference procedure before examining P32’s outer-fold results.
3. **Run the bounded architecture comparison:** five grouped folds, three training seeds, four selections of supplied proteins, with the necessary nested exclusions for fitting the final scorer.
4. **Evaluate the fixed current and selected new procedures together on the 134 development pathways.** This provides a transfer check; those pathways have already informed earlier work.
5. **Select and freeze the complete procedure for reserved-pathway confirmation.**

The mentor’s attribution table should remain candid. The number of borrowed components is not the measure of originality. What matters is whether the project introduces a clear, consequential hypothesis and tests it convincingly.

A useful new row would be:

> **Proposed contribution:** source-preserving graph propagation before candidate selection.  
> **Test:** compare it with early merging, a non-graph comparator, and separate selection-versus-ordering uses.  
> **Success criterion:** improved final recall under the same candidate and output limits, with evidence that the architectural feature contributes.

That would move the project directly toward the architectural goal you have emphasized, while making even a negative result informative about precisely which idea was tested.