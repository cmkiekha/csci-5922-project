# External review of P28, with the proposal for P29 (original text)

> **Source.** A message written by an OpenAI assistant (it discloses OpenAI Codex assistance) in response to the P28 results. Carol Kiekhaefer received it on 21 November 2026 and passed it to Claude (Anthropic) the same day.
> The text below the line is reproduced verbatim and has not been edited. Its statements are the external reviewer's,
> not checked results of this repository, unless `../P28_TO_P29_EXPLAINED.md` says they were verified.
> Links of the form `sandbox:/...` pointed into the reviewer's own workspace and do not resolve here.

---

**P28 provides strong evidence that selected predictions depend on identifiable database records. It does not yet show that those records are sufficient explanations, that the predictions are biologically correct, or that dependence on them is undesirable.**

I reviewed the committed code and tables, recalculated the population counts, and created **P29: an architectural experiment that learns from shared biological records**.

The materials are in **[draft pull request #9](https://github.com/cmkiekha/csci-5922-project/pull/9)**:

- P28_REVIEW_AND_P29.html[P28_REVIEW_AND_P29.html](sandbox:/workspace/scratch/94952591798e/p28_architecture_review/repository/primekg-research/primekg_project/pilots/P29/P28_REVIEW_AND_P29.html) — illustrated, four-tab overview.
- [Detailed critique of P28](https://github.com/cmkiekha/csci-5922-project/blob/experiment/p29-shared-evidence-gnn/primekg-research/primekg_project/pilots/P29/P28_REVIEW.md).
- [P29 protocol, code and run instructions](https://github.com/cmkiekha/csci-5922-project/tree/experiment/p29-shared-evidence-gnn/primekg-research/primekg_project/pilots/P29).

**What P28 tells us**

The strongest finding is the comparison with matched deletions. Removing three named records damaged the selected candidate’s position much more than removing three comparable records elsewhere on its supporting paths.

The **+1.07 [1.02, 1.13]** difference measures the additional fall in its lead over the top-20 cutoff, in units of the original query’s score standard deviation. **It is not a 1.07-percentage-point improvement in recall.** P28 evaluated dependence; it did not improve prediction.

Three qualifications are particularly important:

| Finding | Interpretation |
|---|---|
| One named record removed approximately 82% of selected predictions from the top 20 | These predictions are sensitive to **targeted removal of influential evidence**. This does not estimate their sensitivity to a random database error. |
| Path-weight selection slightly outperformed trained sensitivity on the primary margin measure | Carrying forward the simpler method is reasonable. It does not establish superiority across every explanation method or outcome. |
| The sufficiency check failed | We cannot claim that the named records alone preserve the prediction. Future sufficiency tests must retain complete paths and account for changes to competitors and normalization. |

There is also a useful correction to the population description. The selection table contains:

- **2,211 prediction instances**, across pathways and training seeds.
- **1,547 distinct pathway–protein pairs**.
- **1,115 distinct proteins**.
- **745 pathways**, spanning 436 overlap groups.

These were usually marginal top-20 predictions: their median rank was **17th**. Thus, the matched comparison is persuasive, but the absolute exit rates should not be generalized to every prediction.

I would also soften “one database error could create or remove such a prediction.” A record can be **correct and highly informative**, making a change after its removal entirely appropriate. The supported wording is:

> “These evidence-promoted predictions often depend strongly on a small number of high-weight records.”

**The architectural experiment P28 now motivates**

P28 suggests a sharper hypothesis:

> **Can a GNN improve pathway completion by learning which supporting paths share the same records and intermediate proteins?**

Imagine two routes connecting supplied proteins to a candidate. Both routes might reuse one crucial interaction. They are two routes, but they do not represent two completely separate sources of support.

The proposed GNN keeps that overlap visible. It represents individual database records alongside biological objects and learns through connections between them. Explicit fact-node representations have precedent in REIFM; our contribution under test is their application and controlled evaluation in this pathway-completion setting. [arxiv.org](https://arxiv.org/abs/2609.11347?utm_source=chatgpt.com)

**P29 has five arms**

| Arm | Purpose |
|---|---|
| **Frozen P27a** | Strongest current reference. |
| **Additional summary model** | Tests whether extra parameters and simple evidence-concentration statistics suffice. |
| **Shared-record GNN** | Tests the proposed architecture. |
| **Identical GNN with separate path copies** | Tests whether preserving shared records and intermediates actually helps. |
| **GNN with exchanged evidence** | Tests whether correctly assigning evidence to candidates matters. |

The **shared-versus-separate-path comparison is the key architectural control**. Both networks receive the same paths, node attributes and training procedure, with identical parameter counts. They differ in whether records and intermediate objects are shared across paths.

The new GNN has **4,657 trainable parameters**. The summary control has **4,591**, approximately 1.4% fewer. All new graph-processing and scoring weights are trained; MOTIF and the existing P27a scorer remain frozen.

This first experiment tests a **hybrid architecture**. If it contributes useful information, the next comparison can determine whether it also works independently of MOTIF.

**What would constitute an informative outcome?**

A convincing architectural result would:

1. Improve Recall@20 over frozen P27a.
2. Improve over the capacity-matched summary model.
3. Improve over the identical network processing separate path copies.
4. Depend on correctly assigned evidence.
5. Preserve performance with five genuine supplied proteins.

If it improves over P27a but ties the controls, we would report useful additional processing without attributing the benefit specifically to shared-record structure.

I would keep robustness training and JEPA as **separate subsequent experiments**. Combining them immediately would make it difficult to determine which change caused the result. P28 also does not imply that the model should learn to ignore influential records.

**What is completed, and what remains**

The protocol was committed before fitting. The implementation passed **20 software checks**, including permutation invariance, forbidden-record rejection, independent edge-by-edge score and gradient agreement, and training of the new encoder. A temporary artificial pipeline test also independently rechecked 20 saved-score rows.

**These are software tests—not PrimeKG performance results.** The real-data adapter, timing gate and full fits remain unrun because the current strict caches and frozen P28 scorer are absent from this workspace. The README provides the commands for running them in the original research environment. I did not independently rerun P28’s deletion computations.

For your mentor, I would introduce the next step this way:

> “Our earlier studies established that graph learning helps and that explicit biological evidence adds useful information. P28 shows that selected predictions depend on a few influential records. We now ask whether a network learns better when it can see how supporting paths share those records. Our controls will distinguish architectural value from extra model capacity or simple evidence statistics.”

I recommend completing this bounded architecture comparison **before selecting the system for reserved-pathway confirmation**. The reserved pathways remain closed.