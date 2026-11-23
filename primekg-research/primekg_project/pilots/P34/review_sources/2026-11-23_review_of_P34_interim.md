<!--
SOURCE: External review of draft pull request 15 (P34, interim) with a proposed controlled follow-up
Provided by Carol Kiekhaefer on 23 November 2026; written with OpenAI/ChatGPT assistance.
Original: pasted chat message
Stored unedited below this header. Claude's assessment is in ../REVIEW_ASSESSMENT.md.
-->

**I recommend completing P34 exactly as declared, then running one controlled follow-up before committing to the full whole-graph experiment.** The partial results are encouraging: this is now an actual architectural experiment, with newly trained graph computations. However, my review of the code identified two design issues that limit how confidently we can attribute its apparent gain to the architecture.

I reviewed [draft pull request 15](https://github.com/cmkiekha/csci-5922-project/pull/15), including the protocol, implementation, training-length selection and interim tables. I have not resumed or independently rerun the experiment.

**What P34 has accomplished**

P34 introduces a trainable network with approximately **23,745 parameters**—the adjustable numbers learned during training.

Its central question is understandable and scientifically useful:

> When five proteins provide evidence about a biological pathway, does it help to preserve which protein supplied each piece of evidence while the network processes the graph?

The two graph models differ in when they combine the inputs:

- **Separate signals:** each supplied protein starts its own signal. The network processes those signals separately, then combines what arrives at each candidate.
- **Merged signals:** the five proteins start one combined signal. The network processes that mixture.

Both use the same learned parameter count. The non-graph comparator has approximately **24,033 parameters**, making it a reasonable check against simply adding more adjustable numbers.

This is a substantive architectural investigation. Its contribution would be the demonstrated benefit of preserving evidence sources in this task—not merely attaching a new model name to the existing system.

**How I interpret the interim findings**

These comparisons concern only the first **400 of 746 pathways**:

| Comparison | Interim change in Recall@20 | Interpretation |
|---|---:|---|
| Separate versus merged signals | **+0.23 points** | A promising indication that preserving source information helps. |
| Separate signals versus current system | **+0.36 points** | A small improvement in the complete prediction procedure. |
| Separate signals versus non-graph model | **+0.19 points**, interval **−0.02 to +0.40** | The current evidence does not clearly distinguish the graph addition from the non-graph addition. |

The separate-versus-merged improvement is positive for each reported seed: **+0.32, +0.25 and +0.11 points**. That consistency is encouraging, although seeds reuse the same pathways and therefore are not independent biological replications.

The size is modest. On these pathways, the current system scores **44.356%**, and the separate-input model scores **44.714%**. Those are the appropriate matched values; we should not compare this partial result with the **46.14%** calculated across all 746 pathways.

A small gain can still support a useful architectural insight if a carefully controlled experiment identifies its cause. At present, that causal attribution needs strengthening.

**The most important issue: the training-length selection is not fully nested**

The code chooses training length using:

- Folds 1–3 for training.
- Fold 4 for validation.
- Fold 0 excluded.

It then applies that selected training length to **every outer fold**, including fold 4.

Consequently, fold 4 helps choose the training recipe before later being treated as a test fold. The choice also depends on training using folds 1–3. The selection is properly separated from fold 0, but not independently nested within every subsequent outer fold.

In everyday terms:

> Some questions help decide how long the model should study, and those questions later contribute to its reported examination score.

Committing the choice before the main run is good practice, but it does not remove that information overlap. This is the reason nested validation keeps *all* recipe selection inside each outer training partition. [scikit-learn 1.9.1 documentation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html?utm_source=chatgpt.com)

P34 remains useful exploratory evidence. It should not be described as a fully nested estimate of the complete model-selection procedure.

**The second issue: training duration differs substantially**

The selected training lengths were:

| Model | Passes through training examples |
|---|---:|
| Separate signals | **15** |
| Merged signals | **5** |
| Non-graph model | **5** |

Choosing different lengths can be reasonable when comparing individually tuned procedures. However, it means the present contrast does not isolate architecture while holding training duration fixed.

The selection was also quite sensitive: for the separate model, validation recall was **49.0557% after five passes** and **49.0645% after fifteen**—a difference of only **0.0088 percentage points**.

That tiny selection difference led to three times as many training passes. The reported average fitting times were about **925 seconds versus 116 seconds** for separate and merged models, respectively. Thus, the practical cost of the selected procedures also deserves reporting.

I would preserve this run, then explicitly test whether the advantage persists under matched training.

**Two further interpretations should remain cautious**

First, an interval including zero for separate versus non-graph does **not** establish that the models are equivalent. The protocol’s decision-table statement that a match means “the gain comes from more trained capacity” is too strong. The defensible wording is:

> We have not yet demonstrated an advantage of this graph addition over the tested non-graph addition.

Second, the graph-near substitute result is informative. On these folds, it did not produce worse performance than random substitution. A protein connected to the replaced member might preserve useful information, but that explanation remains untested. Continue calling this a **graph-near condition**, rather than assuming it is harder or more realistic.

**The next experiment I would implement**

After finishing P34, I would run **P34b: a controlled test of preserving input sources**.

The question would be:

> Does preserving the five evidence sources improve ranking when the models receive the same training opportunities and every evaluation pathway is excluded from recipe selection?

The implementation should have five features:

1. **Keep the existing task fixed.**  
   Use the same 256 candidates, permitted background graph, input selections and frozen reference scores. This prevents candidate selection from explaining an apparent architectural gain.

2. **Match training duration for the architectural comparison.**  
   Give separate and merged models the same number of optimizer updates. Record performance at prespecified checkpoints, such as five, ten and fifteen passes. Do not select the winning checkpoint using outer-test results.

3. **Correct the validation arrangement.**  
   If training length is selected, select it separately within each outer training partition. Any upstream fitted component used during inner validation also needs appropriate separation. Alternatively, use a common fixed budget and present the comparison explicitly as a development experiment.

4. **Retain the non-graph comparator.**  
   Report separate versus merged as the source-preservation test, and separate versus non-graph as the additional test of learned graph processing.

5. **Report gains alongside their cost and stability.**  
   Include paired group intervals, individual seeds, recovered and lost member instances, and training time. Complete the interval-calibration decision before treating a borderline interval as a reason to advance.

The current plan also notes that the correction’s training scores come from a final scorer fitted on those training examples. That does not automatically invalidate an outer test, but it creates a training-versus-test difference. Its effect could be favorable or unfavorable; “slightly conservative” is not established.

**What should happen immediately**

Yes—my recommendation to the investigator running P34 is to **resume the remaining two folds without changing the models, training lengths or decision thresholds**, and document the issues above separately.

The final analysis should require all five folds, all planned seeds and input draws, and reproduction of all **17,904 hard/clean reference rows** before issuing an adoption decision. The current analysis code can calculate decision fields from incomplete fold files, so an explicit completeness check would help prevent accidental overinterpretation.

Finishing P34 preserves the declared experiment. P34b then answers the architectural question more cleanly. We should keep the reserved pathways closed throughout this development work.

If the controlled advantage persists, the next extension is broader graph context: allow signals to travel through additional permitted intermediate proteins while initially keeping the 256 possible outputs fixed. That separates the benefit of **seeing more connections** from the benefit of **considering more answers**, before combining both in P32.

**The Mac software correction is partly right**

I confirmed that the package specifies **PyTorch 2.8.0 and NumPy 2.3.5**, along with other pinned dependencies. Those should be our starting point for reproducing the recorded research.

My earlier PyTorch 2.2.2/NumPy 1.26.4 environment was intended to diagnose and resolve the incompatibility in your existing installation. It should remain a diagnostic environment, not become the authoritative research environment.

Two qualifications matter:

- Matching versions helps reproducibility but does not guarantee identical results across Linux, macOS, CPU and GPU. Cross-platform comparison is still meaningful when numerical differences are measured and reported. [PyTorch 2.8 documentation](https://docs.pytorch.org/docs/2.8/notes/randomness.html?utm_source=chatgpt.com)
- The repository’s `setup.sh` explicitly targets Linux and compiles an extension. We should adapt and test the setup for your Mac rather than run it unchanged.

Also, downloading a Python file from this chat does not make it run in Linux. When you invoke it in your Mac’s Terminal, it runs natively on your Mac—as your readiness output demonstrated.

For your mentor, I would summarize the position this way:

> **We are now testing a specific architectural idea: preserving the origin of biological evidence during graph processing. The partial results suggest a small benefit. Our next controlled comparison will determine whether that benefit survives matched training and properly separated model selection, providing a sound basis for scaling the architecture to the full graph.**