# Second review of the mentor's refactored package (original text)

> **Source.** A message written by an OpenAI assistant after reviewing the mentor's refactored package
> (`primekg-pathway-completion.zip`). Carol Kiekhaefer received it on 22 November 2026 and passed it to Claude
> (Anthropic) the same day, with that assistant's `Results.html` and `Design.pdf`. Reproduced verbatim below the
> line; not edited. `../Refactor_review_and_additions.md`, section 6, says what was checked and what was merged.
> The two documents are not stored here.

---

I recommend **keeping your mentor’s compact structure**. It makes the project much easier to follow. I updated his documents while preserving the historical figures, data and model settings.

- primekg-pathway-completion.zip[**primekg-pathway-completion.zip**](sandbox:/workspace/scratch/94952591798e/mentor_refactor/deliverables/primekg-pathway-completion.zip) — complete updated folder, approximately 1.8 MB.
- Design.pdf[**Design.pdf**](sandbox:/workspace/scratch/94952591798e/mentor_refactor/primekg-pathway-completion/docs/Design.pdf) — original five pages retained; **pages 6–8** contain the findings, alignment review and proposed next experiment.
- Results.html[**Results.html**](sandbox:/workspace/scratch/94952591798e/mentor_refactor/primekg-pathway-completion/docs/Results.html) — updated headline results, P31 chart, expanded experiment register and next steps.

**The most important finding is a difference between the historical code and the current research procedure.**

The compact package implements the earlier P26 approach. It excludes held-out pathways from training questions, but some of their membership records remain available in the background graph. The subsequent **strict P26 rerun** removed those records before constructing retrieval scores, training graphs and other inputs.

This is the previously identified evidence-policy issue—not evidence that your mentor introduced a new defect. However, the package should not yet be described as reproducing the latest strict experiments.

Two more components need transferring:

| Component | Mentor’s current package | Latest retained procedure |
|---|---|---|
| Final scorer | Combines MOTIF and two rule scores | Also uses eight kinds of path evidence, separately for each starting protein |
| Candidate selection | Combines two top-64 lists, producing roughly 115 candidates | Uses P31’s specific rule ordering to select 256 candidates |

Simply increasing a list-size setting would not reproduce the full P31 procedure.

I also corrected the documentation’s count of **125 reserved pathways: they form 94 overlap groups**. The protein counts reconcile: 10,849 proteins in the dataset become 10,843 eligible answers after six query-specific exclusions.

**What the accumulated experiments support**

| Finding | Interpretation |
|---|---|
| Strict P26: network adds **6.03 points** [5.23, 6.81] | Learning from the graph contributes substantially beyond learned combinations of the rules. |
| P27a: path evidence adds **1.03 points** [0.72, 1.41] | Keeping information about the type and source of recorded connections adds useful information. |
| P27b and the tested P29 design show no additional advantage | Those particular architectural additions have not earned their extra complexity. P29’s reduced training budget limits its conclusion. |
| P31: wider list adds **0.46 points** [0.24, 0.71] | Considering more proteins helps modestly; retraining the final scorer did not improve that benefit. |

The historical **48.85%** and current **46.14%** should not be read as a decline: they concern different pathway sets and procedures. I explain this prominently in the revisions.

**My recommended next step is to align the implementation, then run P32.**

First, transfer the strict masking, P27a evidence scorer and exact P31 candidate selection into these existing modules. Require agreement with saved P31 candidate scores, rankings and recovered-member counts. This establishes a dependable starting point without another rewrite.

Then test the architectural question:

> **Can a graph network learn which proteins deserve consideration—and is its information more useful for selecting candidates or ordering the final answers?**

The proposed network starts by reproducing the existing rule selection and learns corrections to it. Compare three uses of the same trained network:

1. **Selection:** choose the 256 candidates; retain the frozen final scorer.
2. **Ordering:** retain the rule-selected candidates; add the network’s score to the final ranking.
3. **Both:** use its score in both places.

Include a comparable non-graph model to determine whether message passing itself helps. Judge success primarily by **hidden members recovered in the final 20**, with coverage, uncertainty, seed variation and computational cost also reported.

This offers a concrete architectural contribution aligned with your course objectives: learning guided by transparent graph rules, evaluated against a strong existing procedure.

**Verification completed:** I recomputed historical averages and headline intervals from the supplied 77,136 result rows. I also strengthened the comparison checker so missing or duplicated archived queries cannot silently escape verification. The targeted checks passed. Full neural-network refits and the complete test suite were not run because the required dependencies and checkpoints are absent from this workspace; that distinction is documented explicitly.
