# Research question and experimental approach

## The question

Can a learned graph model recover missing members of a biological pathway from a few supplied proteins, and retain that ability when evidence is incomplete?

A pathway is a recorded collection of proteins associated with a biological process. The task is useful as a controlled test of biological inference: the hidden annotations provide answers against which predictions can be compared. Success may help prioritize future hypotheses, but recovering a database annotation does not establish that changing a protein will improve patient outcomes.

## One question from input to result

We select five recorded members from an eligible pathway. In the standard hard-input condition, one is replaced with a similarly annotated protein that is not recorded as belonging to the pathway. The model receives four recorded members and that replacement; it is not told which input was replaced. “Not recorded” does not prove the protein is biologically unrelated.

Two fixed retrieval rules nominate candidate proteins. A **shortlist** is the union of their top-64 nominations; overlap means this usually contains fewer than 128 candidates. These rules use permitted pathway memberships, protein interactions and molecular-function annotations. Hidden answers are never inserted just to ensure that the model can recover them.

The ranker orders eligible candidates. We compare the first 20 with the hidden recorded members. **Recall@20** is recovered hidden members divided by all scored hidden members, including those that never entered the shortlist. The historical scoring mask sets aside all five original genuine starting proteins, even when one is replaced, so the denominator is pathway size minus five.

## Why similar pathways stay together

Suppose one pathway records proteins A, B, C, D and another records A, B, C, E. If the first is a test question and the second's membership remains visible, the model may infer C using almost the same list of proteins. That can make the evaluation easier than its description suggests.

We connect pathways sharing at least half their combined distinct members and keep each connected group within a single split. These are computational groups based on membership overlap, not automatically biological disease families. For training questions, the entire group's membership rows are masked before retrieval, graph construction, relation-motif construction and caching. Development and reserved pathway memberships are not background training facts. Protein identities can still occur across splits: this is held-out pathway completion, not an all-new-protein benchmark.

## What learns

The fixed rules do not fit neural weights. MOTIF learns representations of relation patterns and uses them in graph message passing. In our partial fine-tuning reference, its relation encoder and first four entity layers remain frozen. The last two entity layers and existing scoring head adapt to the training questions—50,049 parameters in total.

The scoring head is the final small network converting a candidate representation into a ranking score. Training rewards recorded hidden members scoring above eligible candidates without that membership annotation. Those unrecorded candidates are benchmark negatives, not confirmed biological negatives.

Comparing partial fine-tuning with head-only training asks whether changing graph computations adds value. Comparing a new gate with the same ungated model asks whether the gate adds value. Equal candidates, masks and schedules make the interpretation clearer; report compute cost when architectures differ.

## The innovations under investigation

**Message weighting** changes how strongly incoming graph information contributes to an update. The P20 extension weights aggregated messages by relation and receiving node; it is not ordinary individual-edge graph attention. Its primary comparison did not show a gain.

**Graph dropout** removes graph connections before representations are computed, then trains the model under those conditions. It differs from hiding numbers supplied after a graph model has already produced its features. Count-matched random deletion controls help determine whether an effect depends on which evidence was removed.

**A JEPA-inspired objective** adds a task of predicting numerical representations supplied by a teacher network. P22 compared aligned targets with ranking alone and shuffled targets. It did not establish an improvement over ranking alone. This motivates a diagnostic of what information the teacher supplies before another architectural expansion.

## What a convincing next result would require

Fix one hypothesis and its primary comparison in advance. Use the same permitted evidence and candidate policy, repeat prescribed seeds, measure both recall and candidate coverage, and retain every attempted scientific comparison. Use internal training-group validation for optimization. Treat further results on the repeatedly used development pathways as exploratory. Freeze the final protocol before evaluating the 125 reserved pathways.

See [the experiment index](EXPERIMENTS.md) for completed findings and [the paper links](../README.md#references) for architectural background.
