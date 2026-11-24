# External clarifications on P29 (original text)

> **Source.** A follow-up message from the same OpenAI assistant, answering Carol Kiekhaefer's questions about its first message. Carol Kiekhaefer received it on 21 November 2026 and passed it to Claude (Anthropic) the same day.
> The text below the line is reproduced verbatim and has not been edited. Its statements are the external reviewer's,
> not checked results of this repository, unless `../P28_TO_P29_EXPLAINED.md` says they were verified.
> Links of the form `sandbox:/...` pointed into the reviewer's own workspace and do not resolve here.

---

**Yes—the real-data checks and full training runs should be done. P29 is currently an implemented, software-tested experiment, but it has not yet produced a result on PrimeKG.** My earlier wording did not make that distinction clear enough.

Also, **the shared-record comparison is itself an architectural experiment**. It is not another preliminary hurdle that must be cleared before we begin architectural research.

**1. What remains unrun, and why?**

I checked the current repository. The status remains:

| Step | Plain-language meaning | Status |
|---|---|---|
| Software checks | Does the new code perform its calculations correctly on small examples where we can check the answer? | Completed |
| Real-data adapter | Convert the existing study’s prepared questions, records and saved model outputs into the format the new GNN needs. | Not yet run on the actual study files |
| Twenty-query timing check | Process 20 real training questions to measure computational cost and check that the data connect correctly to the model. | Not yet run |
| Full model fits | Train and evaluate the competing designs across the planned folds and seeds. | Not yet run |
| Reserved-pathway confirmation | Evaluate the selected approach on the pathways protected from model-development decisions. | Deliberately deferred |

A **cache** is saved intermediate work. For example, instead of repeatedly rebuilding a question’s permitted graph and candidate list, we save those prepared inputs.

“**Strict caches**” means that these inputs were prepared under our corrected rule: held-out pathway memberships were removed before calculating the graph, candidate list and other evidence. Using older caches could accidentally restore the shortcut that P26 corrected.

A **checkpoint** contains the numerical weights learned during training. It is different from the Python code that describes the model.

I should also correct my terminology: the “frozen P28 scorer” is **the saved P27a scoring model used during P28**. P28 did not train a new predictive model. “Frozen” means that its learned weights remain unchanged.

Those prepared files and that checkpoint are not available in my current execution workspace. GitHub contains the code and reports, but it does not necessarily contain every large data file or trained model used to produce them.

**The practical next step is to run P29 in the computer or cloud session that produced P28**, where those files should already exist. Alternatively, the required files can be transferred here, or regenerated. Their absence is an execution dependency—not a scientific reason to skip the experiment.

The main locations needed are:

- The existing `motif_stage3` research directory.
- Its strict P26 and P27a prepared-data caches.
- `P28/results/frozen_system.pt`.

The [P29 README](https://github.com/cmkiekha/csci-5922-project/blob/experiment/p29-shared-evidence-gnn/primekg-research/primekg_project/pilots/P29/README.md) provides the commands. Writing those commands does not mean they have already been executed.

**2. What does “bounded architecture comparison” mean?**

“Bounded” was unnecessarily abstract. I mean:

> **A focused experiment with a small, predefined set of model designs, using the same data and a manageable computational budget.**

For P29, we specify five competing designs in advance. We also limit the paths supplied to the new component, so its computational cost does not grow without control.

The current limit is up to four complete paths for each supplied-protein/path-type combination. With five supplied proteins and eight path types, that is **at most 160 paths per candidate**, often fewer.

This does not limit our long-term architectural ambitions. It makes the first comparison interpretable: if performance changes, we have a reasonable chance of identifying why.

**3. What is the “system” selected for reserved-pathway confirmation?**

Here, **system means the complete prediction procedure**, including:

- Which biological records it can use.
- How it selects candidate proteins.
- Which neural architecture processes the evidence.
- How the model is trained.
- How its scores are combined and converted into a ranked list.

It does not mean the computer or a clinical deployment.

For example, two possible systems are:

| Possible system | Components |
|---|---|
| Current reference | MOTIF, the two graph rules and the P27a evidence scorer |
| Proposed hybrid | That reference plus the new trainable evidence GNN |

“Selecting the system” means choosing the final procedure using the development experiments, then fixing its settings before the final evaluation.

The **125 reserved pathways** serve as a final examination. We should not repeatedly inspect their performance and change the architecture in response. Otherwise, they gradually become another development set.

“Reserved pathways remain closed” means **their answers and performance results are not used to choose or tune the method**. It does not mean we cannot audit permitted identifiers or grouping information.

My recommendation therefore means:

> Finish the planned architectural comparisons, choose and fix the prediction procedure, then compare it with the reference model on the reserved pathways.

That final comparison can confirm or fail to confirm the apparent improvement. We must allow both outcomes.

**4. What does “five-fold, three-seed architecture comparison” mean?**

These are two different kinds of repetition.

A **fold** is a group of examples temporarily held out during training. We use the existing division of the 746 training pathways into five folds, keeping strongly overlapping pathways together.

| Round | Pathway folds used for learning | Fold used for evaluation |
|---|---|---|
| 1 | B, C, D, E | A |
| 2 | A, C, D, E | B |
| 3 | A, B, D, E | C |
| 4 | A, B, C, E | D |
| 5 | A, B, C, D | E |

This tests whether the method works across different held-out groups. The corresponding prohibited membership records are also removed from the background evidence.

A **seed** is a number that controls reproducible random choices during training, such as initial neural-network weights and the order of training examples.

Our seeds are **11, 17 and 31**. The particular numbers have no biological meaning.

For each fold, we train the same architecture three times:

- Once with seed 11.
- Once with seed 17.
- Once with seed 31.

The pathway split stays the same. The training randomness changes.

This addresses a different question:

> Does the improvement persist across training runs, or did one fortunate initialization produce it?

In this project, each new run is paired with the corresponding saved baseline seed.

For each trainable design:

\[
5\text{ folds}\times3\text{ seeds}=15\text{ model fits}.
\]

A **model fit** is one complete training run. P29 has four trainable added designs, giving:

\[
4\text{ designs}\times15\text{ fits}=60\text{ new fits}.
\]

The frozen reference is reused.

Importantly, these are **not 60 independent biological studies**. The same pathways recur across training seeds and experiments. We summarize repeated results within pathways and account for overlapping pathway groups when calculating uncertainty.

**5. Why focus on shared paths—is that really architectural innovation?**

The broader objective should remain:

> **Can a new neural architecture use incomplete biological evidence more effectively than our current models?**

Shared records are one specific architectural hypothesis within that objective.

I would also replace “shared versus independent paths” with **“shared-record representation versus separate path copies.”** Separate records do not necessarily represent statistically independent experiments.

Consider these two routes:

| Route | Connections |
|---|---|
| From supplied protein A | A → H → candidate X |
| From supplied protein B | B → H → candidate X |

Both routes reuse **H → X**.

The biological evidence remains identical in our comparison. We change its representation:

- **Shared-record model:** H and the H–X record are represented once, with both routes connected to them.
- **Separate-path model:** copies of H and the H–X record appear in each path branch.

The networks have the same trainable parameters. This allows us to ask whether preserving that overlap helps learning.

**We are not assuming shared evidence is bad.** A shared interaction might be extremely informative. The network should learn whether the arrangement helps predict pathway membership.

Nor does P28 prove that shared-record structure caused the earlier performance limitations. It gives us a reason to investigate the hypothesis.

**What is actually new and trainable in P29?**

The new GNN:

1. Converts biological objects and database records into numerical representations.
2. Learns transformations that pass information between connected objects and records.
3. Repeats those calculations through the evidence graph.
4. Combines the resulting representations to calculate an adjustment to each candidate’s score.

In simplified form:

\[
\text{new score}
=
\text{existing model score}
+
\text{learned evidence-graph adjustment}.
\]

All weights in the new graph-processing component are trained. This is more than adding another fixed rule or training only a final scoring layer.

However, it is initially a **hybrid architecture**, because it builds on the existing predictor. It is not yet an independently tested replacement for MOTIF, nor a claim that we have invented an entirely new class of GNN.

Explicit fact-node representations have precedent in REIFM. Our research contribution would need to come from the adaptation, its demonstrated benefit and the experiments explaining that benefit. [arxiv.org](https://arxiv.org/abs/2609.11347?utm_source=chatgpt.com)

**6. Which architectural directions should we pursue?**

I would distinguish three complementary directions:

| Direction | What changes? | Why investigate it? | Current status |
|---|---|---|---|
| **P29 explicit-record GNN** | The representation of evidence and the graph computations operating on it | Tests whether retaining shared evidence structure improves prediction | Implemented; real-data evaluation pending |
| **Flock-based comparison** | Learns from sequences of graph-walk steps and combines their representations | Provides a substantially different published approach to graph learning | Not implemented in P29 |
| **JEPA-style training** | Predicts representations of missing graph regions during learning | Tests whether learning from incomplete context produces more useful representations | Proposed separate experiment |

Flock is a published ICLR 2026 approach that samples graph walks, encodes them as sequences and combines their information through learned pooling. **Our separate-path control is not Flock.** A proper Flock comparison requires adapting the published model to our task. [proceedings.iclr.cc](https://proceedings.iclr.cc/paper_files/paper/2026/hash/3ddbd473456a57e3cafb1ee51ddf8ff6-Abstract-Conference.html?utm_source=chatgpt.com)

Graph-JEPA predicts representations of masked subgraphs from visible context. Applying that idea to our ranking task requires a separate design and matched controls. Its published results do not establish success on our pathway-completion problem. [arxiv.org](https://arxiv.org/abs/2309.16014?utm_source=chatgpt.com)

**I would not require P29 to succeed before investigating Flock.** Its compatibility and computational feasibility can be examined alongside P29. Likewise, a JEPA experiment needs a functioning, well-characterized encoder; it does not require that encoder to have already beaten MOTIF.

My recommended order is therefore:

1. **Connect P29 to the actual study files and run the real-data feasibility checks.**
2. **Execute the focused architecture comparison.**
3. **In parallel, establish whether the published Flock implementation can be adapted within our resources.**
4. **Test a JEPA objective separately on a fixed encoder**, so architecture and training changes can be distinguished.
5. **Choose the final procedure before evaluating the reserved pathways.**

For your mentor, the clearest description is:

> “MOTIF established a strong reference. We are now testing architectural alternatives that change how biological evidence is represented and processed. P29 is the first such comparison, and Flock provides a distinct published alternative. The final evaluation will test whether the selected innovation improves prediction on pathways that did not guide its development.”