<!--
SOURCE: External assistant's covering message on P33 and local compute
Provided by Carol Kiekhaefer on 23 November 2026; written with OpenAI/ChatGPT assistance.
Original file: pasted chat message
Stored unedited below this header. Claude's assessment is in ../REVIEW_ASSESSMENT.md.
-->

**P33 gives a useful negative result: retain the current system, but change the question guiding the next architectural experiment.** Instead of asking, “Which supplied protein looks unusual?”, ask, **“How does each supplied protein help identify a particular missing member?”**

A meaningful architectural experiment may be practical on your Mac. We should establish its capacity with a small timing test rather than assume that the larger whole-graph study is the only route forward.

I reviewed the plan, implementation, results tables and amendment in [pull request 14](https://github.com/cmkiekha/csci-5922-project/pull/14). I did not independently refit P33. I prepared a detailed review and proposed protocol:

- :chatgpt-content-reference{index="5"}[P33_Review_and_Mac_Pilot.pdf](sandbox:/workspace/scratch/94952591798e/p33_mac_review/deliverables/P33_Review_and_Mac_Pilot.pdf)
- :chatgpt-content-reference{index="6"}[P33_Review_and_Mac_Pilot.md](sandbox:/workspace/scratch/94952591798e/p33_mac_review/deliverables/P33_Review_and_Mac_Pilot.md)

**What P33 has taught us**

The decision not to adopt these learned weights is well supported by the reported results.

| Finding | Meaning in everyday language |
|---|---|
| Weighting reduced recall by **0.29 percentage points** with one substituted input. | The detector’s information did not translate into better final answers. |
| Weighting reduced recall by **0.85 points** when all inputs were genuine. | Discounting unusual-looking inputs can remove useful information. |
| Correctly ignoring the known substitute improved recall by **1.11 points**. | Removing the right input can help this system; deciding which input to discount remains difficult. |
| Removing the least likely input produced essentially no improvement. | A seemingly sensible filtering rule does not automatically improve the research task. |

Consider a team of five people. Four know the same part of a problem; the fifth brings different expertise. A procedure that rewards agreement may discount the person providing the most complementary information. Something similar could explain the clean-input loss here. The experiment supports investigating that explanation; it does not prove that the least typical protein is always the most useful.

There is also an important distinction in the detection results:

- **AUC = 0.926:** across the pooled predictions, genuine inputs generally receive higher scores than substitutes.
- **73.8%:** the substituted protein was actually the lowest-scored input within its five-protein question.

The first number should not be presented as “93% accuracy at identifying the wrong protein.” Moreover, a good ordering of reliability scores does not establish that those scores are calibrated probabilities—or suitable weights for the downstream model.

**Three conclusions need narrowing**

1. **The 1.11-point gain is not a universal ceiling.** It measures zero-weighting the known substitute in this particular frozen procedure. It does not bound what retraining, different weighting, or a different architecture could achieve.

2. **The remaining 2.5 points are not proven unrecoverable.** They are the measured difference between that intervention and supplying five genuine members. A future model might infer some information associated with the missing fifth member.

3. **Input reliability has not been settled generally.** P33 tested a particular detector and applied its weights without retraining the graph network or final scorer. The jointly trained stage was not run. A mismatch between the new weighted inputs and the model’s training conditions remains a possible contributor.

The exploratory figure is valuable: substitutes judged more “genuine” were associated with larger gains from removing them. I would describe this as **a useful explanation to test**, rather than a separate confirmed finding.

**My preferred architectural experiment for your Mac**

I recommend a **small, trainable graph network that learns corrections to the current system while preserving each input protein’s contribution**.

In plain language:

> Keep today’s predictions. Let a new, compact graph network follow the biological connections from each of the five supplied proteins. Train it to recognize when that information should move a candidate protein higher or lower in the final list.

The design would work as follows:

1. **Keep the same 256 candidate proteins.** Every comparison considers exactly the same possible answers and returns 20.
2. **Keep the current MOTIF-based system frozen.** Its saved scores provide the starting prediction.
3. **Train a small new GNN on the permitted biological graph.** Its learned transformations determine how information travels across different connection types.
4. **Preserve five separate evidence streams during that propagation.** They share the same learned parameters, but retain which input supplied the information.
5. **Combine the streams to produce a correction for each candidate.** Train those corrections to place recorded pathway members higher.

This is a genuine architectural experiment because **the new graph computations are trained**. It differs from P33’s scalar reliability weights, the earlier addition of summaries inside MOTIF, and P29’s network over database-record nodes.

Learned path propagation has a methodological foundation in Neural Bellman–Ford Networks. That literature motivates the design; the proposed combination is a project hypothesis whose benefit still needs testing. [papers.neurips.cc](https://papers.neurips.cc/paper/2021/hash/f6a673f09493afcd8b129a0bcf1cd5bc-Abstract.html?utm_source=chatgpt.com)

The essential comparisons are:

| System | Question it answers |
|---|---|
| Current frozen system | What performance must an addition improve? |
| New GNN preserving five input streams | Does the proposed architecture help? |
| Matched GNN merging the inputs at the beginning | Does preserving the source of evidence matter? |
| Small non-graph model using the existing evidence summaries | Could an equally sized ordinary model achieve the same gain? |

An improvement over today’s system alone would not establish the architectural claim. **The source-preserving GNN must also improve on the matched merged-input design.**

This first pilot tests **ranking within a fixed list**, not better retrieval of proteins outside that list. A positive result would justify carrying the design into the larger whole-graph experiment.

**What can reasonably run locally**

| Work | Assessment before seeing your Mac specifications |
|---|---|
| Tables, figures, identity audits and interval calibration | Good CPU-based local work. |
| Small neural scorers trained from saved arrays | Strong local candidates. |
| The compact GNN comparison above | Reasonable to benchmark locally; feasibility depends on graph size and hardware. |
| Full whole-graph, five-source, multi-fold training | Requires measured runtime and memory before committing. |

I found two concrete portability issues in the current code:

- It explicitly uses **`fork` multiprocessing**, with worker state inherited from the parent process. Python warns that `fork` is unsafe on macOS; simply replacing it with `spawn` will not fix code that depends on inherited state. Start with a single-process CPU version. [Python 3.15.2 documentation](https://docs.python.org/3/library/multiprocessing.html?utm_source=chatgpt.com)
- Parts of the pipeline use CPU-based SciPy sparse matrices and NumPy conversions. Moving a model to Apple’s GPU therefore requires more than changing its device setting. PyTorch’s MPS backend provides Apple GPU acceleration for supported operations, which must be checked on this actual implementation. [Apple Developer](https://developer.apple.com/metal/pytorch/?utm_source=chatgpt.com)

Five evidence streams imply additional work, but **not necessarily exactly five times the runtime**: batching and shared computations may reduce the cost.

**Other worthwhile local options**

A particularly useful alternative is **precomputed graph propagation followed by a small learned decoder**. Compute several kinds and distances of graph evidence once, then train a compact model to combine them. This follows the efficiency principle of SIGN and could score all eligible proteins without repeatedly training through the full graph. Its graph propagation is fixed, so it tests a different claim from end-to-end learned message passing. [arxiv.org](https://arxiv.org/abs/2004.11198?utm_source=chatgpt.com)

A small attention module across the five inputs is also inexpensive, but I would make it secondary given the earlier weighting results. A JEPA-inspired training objective should follow a functioning compact encoder, with matched training and shuffled-target controls, rather than introduce several changes simultaneously.

**The order I recommend**

1. Check your Mac and reproduce a few reference queries in CPU mode.
2. Run interval calibration while engineering the compact architecture.
3. Measure preparation time, training time and memory on 20 real queries.
4. Complete one training/validation feasibility fit, then freeze the full comparison protocol.
5. Evaluate matched architectures across grouped folds and seeds. Keep the reserved pathways closed.

A graph-near substitute stress test is worthwhile in parallel. Call it a **harder, graph-based stress condition**, not a proven simulation of real biological errors.

To determine your Mac’s capacity, send **Chip/Processor, Memory and macOS version** from **Apple menu → About This Mac**. Alternatively, download Mac_Readiness_Check.py[Mac_Readiness_Check.py](sandbox:/workspace/scratch/94952591798e/p33_mac_review/deliverables/Mac_Readiness_Check.py) and run:

```bash
cd ~/Downloads
python3 Mac_Readiness_Check.py
```

It installs nothing and reads no research data. Its output will let us choose a concrete local training budget; it is a compatibility check, not a completed model benchmark.