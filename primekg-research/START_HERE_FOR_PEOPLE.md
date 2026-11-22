# Finding missing members of biological pathways

> Reader guide • Reviewed through P30 at commit `6eb7da5` • P31 running, outcomes pending.

Start with the overview below. Use the experiment sections for the evidence, and expand the presentation script only when preparing to speak. Original plans, code and results remain in their existing locations.

[Open the visual presentation](https://chatgpt.com/space/page_3b6fd750509081918b6a1370ff08bf63). Access to that presentation may require separate sharing.

## Finding missing members of biological pathways

Prepared for Carol Kiekhaefer, mentor and student collaborators • 22 November 2026. Reviewed results through P30 at repository commit 6eb7da5. P31 is running according to the investigator; its results and current protocol were not supplied for this review.

### The question

We know only part of a biological process. Can a model use the surrounding network to find the parts we have hidden—and what makes its answers more trustworthy?

A knowledge graph is a map of objects and named relationships. PrimeKG combines public biological and medical information into such a map. We study proteins, the working molecules in cells, and pathways, groups of molecules involved in a process. We hide known pathway memberships, supply a few proteins, and ask the model to recover the remaining recorded members.

### What we have learned

| Finding | Meaning |
| --- | --- |
| Graph learning adds about six recall points beyond learned rules (P26). | The network contributes useful information under the stricter evidence policy. |
| Detailed connection evidence adds about one further point (P27a). | Keeping relationship types and their starting proteins helps the final scorer. |
| Two added architectural designs did not improve the best reference (P27b, P29). | These tested forms of added complexity have not earned an advantage. |
| A wider rule list improves final recall by 0.77 points on one input draw (P30). | Considering more candidates is promising; training for that wider list is the next practical test. |

### The research contribution

Our contribution is the tested approach to incomplete inputs, fair comparisons and traceable evidence—not the claim that we invented MOTIF or already discovered a superior architecture. A graph-based candidate selector is a proposed architectural direction. The immediate P31 experiment can establish the stronger comparison it would need to beat.

These findings recover database annotations. They do not establish new biological mechanisms, drug efficacy or patient benefit. The 125 reserved pathways remain unopened.

## The task and the fair comparison

### What the model receives

In the hard condition, the system receives four recorded pathway members and one protein not recorded as a member. We call these the supplied proteins. The added protein is conflicting input relative to the annotation—not a proven biological nonmember. In the clean condition, all five supplied proteins are recorded members.

The benchmark holds the evaluation targets constant across these conditions by excluding the five originally drawn true members and the substituted protein from candidate scoring. This prevents an apparent gain merely from changing which answers count.

| Stage | What happens | How it can fail |
| --- | --- | --- |
| Select candidates | Two rules search about 10,843 eligible proteins. Their original combined shortlist has about 115 candidates. | A hidden member never reaches the list. |
| Rank candidates | The graph model and final scorer order the shortlisted proteins. | A hidden member reaches the list but falls below rank 20. |
| Evaluate | Count recovered hidden recorded members among the first 20 and divide by all hidden recorded members. | A high recall does not establish biological truth or clinical usefulness. |

### How we prevent answer shortcuts

Pathways sharing many members are kept in the same group. For each held-out group or fold, its pathway membership records are deleted before retrieval, rule calculations, graph construction and model fitting. The protein objects and other permitted relationships remain. This blocks direct use of the hidden membership lists while preserving legitimate biological context.

Five-fold testing divides the training collection into five groups of groups: fit on four portions and evaluate on the remaining portion, then rotate. Three seeds repeat training with different random starts and sampling. Multiple input draws give each pathway different supplied proteins. These repetitions improve assessment, but do not create new independent pathways.

There are 746 training pathways, 134 development pathways used during earlier model exploration, and 125 reserved pathways for a final fixed comparison. Recent cross-fitted results within the training collection remain development evidence. They are not untouched confirmation.

### Why comparisons must stay within an experiment

Shortlists, evidence policies and input draws changed over the project. Do not place all absolute recall values on a rising timeline or add their gains together. Pair methods on the same pathways, inputs and candidate policy when interpreting a change.

## How the models use the evidence

| Method | What it actually does |
| --- | --- |
| Weighted pathway vote | Permitted background pathways that share supplied proteins vote for their other members. A size-adjusted overlap score determines the vote strength; the implementation squares that similarity. |
| Restarting graph walk | Spread support from each supplied protein through permitted connections, repeatedly returning to the start. Combine support across starts and correct for candidates with many connections. |
| Learned rules-only comparison | Keep those two evidence calculations fixed, but train a small model to combine their scores. This is stronger than an entirely untrained vote. |
| Adapted MOTIF | Start from published pretrained weights. Train the final two entity GNN layers and scoring head on pathway examples; keep earlier parameters fixed. Numerical messages move across relationships, and training adjusts their transformations. |
| Frozen P27a system | Use the adapted graph network without further weight changes. Train a small final scorer on out-of-fold network and rule scores plus eight path-type summaries for each supplied protein. |
| Proposed graph retriever | Use query-conditioned message passing before the shortlist is chosen. Learn a correction to the rule ordering, and then select the same number of candidates. This has not been tested by P30. |

### What training means

A training example contains supplied proteins, a permitted background graph and hidden recorded members. The model assigns candidate scores. A loss measures how poorly members are placed relative to comparison candidates; backpropagation adjusts the trainable parameters. Many repetitions teach a numerical scoring procedure. Unrecorded comparison candidates can include undiscovered true members, so their training role must not be described as verified biological negatives.

### What explicit path evidence means

A path is a chain of recorded connections. An illustrative route is supplied protein A → function label F ← candidate X. Another is A → interacting protein I → X. P27a retains which input started each route and which of eight relationship patterns it followed. These are model features summarizing database support, not experimentally verified mechanisms.

The simple rules are credible baselines because shared pathway membership and network proximity are already informative. A new component must improve over these informed comparisons using the same permitted evidence.

## The experiments that shaped the current study

This is a selective reading map, not a second archive. Earlier packages reused some pilot numbers; consult the central register for their original namespaces. Current decisions should use the later strict-policy comparisons.

| Experiments | Question and result | What changed in our thinking |
| --- | --- | --- |
| Early audits through P17 | Audited evidence exclusions, similar pathways, candidate lists, model adaptation and input quality. | The task needed clear answer hiding and separation of retrieval from ranking. Earlier headline values are not directly comparable with P26. |
| P18 | Does training graph layers help more than training only the final scorer? Adaptation added +1.53 points [0.76, 2.32] in that setting. | Graph computations were worth adapting. This is historical support, not an additional gain to add to P26. |
| P19–P21 | Train with missing evidence. Family deletion helped over ordinary training, but its advantage over a stronger random-deletion control was uncertain. | Missing-data robustness deserves testing; no special superiority of family deletion was established. |
| P20 | Add learned weights to aggregated messages: −0.07 points [−0.20, +0.05]. | A new weighting component did not automatically help. |
| P22–P23 | Train an encoder to predict hidden representations, a JEPA-inspired direction. P23 added +0.45 points to MOTIF, but only +0.06 over a comparable rule addition. | Latent prediction learned a useful signal; it did not establish a unique advantage over the strongest simpler additions. |
| P24–P25 | Diagnose imperfect inputs and combine model and rule scores. Development fusion gained +1.14 points [0.49, 1.91]. | The rules remained useful alongside MOTIF. The claim that ranking loss itself caused the gain was later withdrawn. |
| P26 correction | Remove held-out membership evidence everywhere, including retrieval and training context. | Earlier training-fold values had an evidence shortcut. The stricter rerun became the reference for subsequent work. |

### The overall inference

The early work changed the project from simply trying additional models to asking what information each component uses. It identified answer shortcuts, useful graph adaptation and limits imposed by candidate selection. Several proposed additions had uncertain or negative results; retaining those findings prevents the next study from repeating unsupported assumptions.

The earlier cold-drug experiments asked a different question—ranking drugs with little or no treatment-label history. Their scores should not be compared numerically with pathway-member Recall@20.

## The central results to present

| Study and objective | Main result | Interpretation and next decision |
| --- | --- | --- |
| P26 strict: does the GNN add value? | Rules: 38.63%; MOTIF: 43.66%; MOTIF + rules: 44.65%. Paired gain over rules: +6.03 points [5.23, 6.81]. | Graph learning adds useful predictive information. MOTIF + rules becomes the comparator. The rounded absolute values differ slightly from the unrounded paired contrast. |
| P26 backbone comparison | MOTIF + rules exceeds ULTRA + rules by +0.77 points [0.50, 1.04]. | A smaller pipeline difference than the graph-versus-rules gain. This does not establish the best possible architecture because the training recipe favored MOTIF. |
| P27a: preserve route type and source | Recall rises to 45.68%; +1.03 points [0.72, 1.41]. Scrambled evidence: −0.01 [−0.09, +0.07]. | Correctly paired evidence matters. Keep the richer late scorer. Approximately one extra recovered member per 100 hidden under equal pathway weighting. |
| P27a evidence breakdown | Molecular-only gain: +0.75; pathway-only: +0.07. All eight types beat molecular-only by +0.28 [0.11, 0.45]. | Molecular evidence carries much of the gain, but keep all eight types. Shared annotations can still overlap across sources. |
| P27b: put evidence inside the GNN | Inside minus late: −0.08 points [−0.20, +0.05]. Jointly trained variants also trailed frozen P27a. | This integration into the final graph layers did not improve performance. It does not rule out other integration architectures. |
| P29: represent shared records as a graph | Shared-record GNN: +0.14 [−0.03, +0.31] versus P27a; −0.01 [−0.15, +0.13] versus summary model. | No demonstrated advantage under the reduced training budget. Do not claim that all ranking architectures are exhausted. |

All differences here are percentage points of average pathway Recall@20. These are development comparisons, not independent confirmations. P27a and P27b reused pathways, folds and input draws. Their agreement is consistency across designs, not an independent replication.

### Why a one-point gain can still be informative

A small reproducible gain over a strong matched comparator can justify a cheap component, especially when controls identify the useful information. Its importance depends on uncertainty, seed variation, runtime and the use case. It does not become a major medical discovery because the interval excludes zero. Negative architectural results are also informative when they eliminate a specific, well-controlled design.

## Dependence on records and the retrieval opportunity

| Experiment | Result | What it means |
| --- | --- | --- |
| P28: delete records named in explanations | After three named records were removed, 94% of 2,211 selected promoted prediction instances left the top 20, versus 14% after matched other-path deletions. | Those selected predictions depend on the named records. The 2,211 instances represent 1,115 distinct proteins, not 2,211 discoveries. |
| P28 score statistic | Named deletion reduced the lead over the cutoff by 1.07 score-spread units more than matched deletion [1.02, 1.13]. | These are standardized score units, not recall points. The broken sufficiency test supports no sufficiency claim; this is not causal biology or a database-error rate. |
| P30 trained retrieval, four draws | At the original list size, rules cover 63.35% of hidden members; the tested trained selector covers 58.41%. Difference: −4.94 points [−6.30, −3.54]. | Keep the rule retriever. These were small scoring models, not GNN retrievers; graph-based selection remains untested. |
| P30 wider rule list, one draw | Coverage: 63.06% → 73.06%. Final recall: 45.11% → 45.88%; +0.77 points [0.38, 1.19]. | More available members produced a smaller final improvement. Weights stayed fixed, but graphs and features were rebuilt; this is a whole-procedure comparison. |

### Why coverage and recall are different

Coverage is the fraction of hidden members anywhere in the shortlist. Recall@20 is the fraction in its first 20 ranked positions. Even perfect ordering cannot return more than 20 proteins, so a pathway with many hidden members has a further limit. On all four P30 draws, original-list coverage was 63.35%, but its average best-possible Recall@20 was 57.50%. Never label coverage as the top-20 ceiling.

### The immediate experiment

P31 is running. A useful design compares A, the original list and scorer; B, 256 candidates with the existing scorer; and C, 256 candidates with the final scorer refitted while the GNN remains frozen. C minus B tests adaptation; C minus A tests the full change. This is a recommended explanation of the experiment, not a verified description of an unprovided P31 protocol.

Use paired results on the same input draws and seeds. Report recovered occurrences alongside equal-pathway recall, because their weighting differs. A final-recognition result should not be inferred from coverage alone.

## Architectural next step and plain-language terminology

### A graph model that learns which proteins to consider

After P31, a focused architectural hypothesis is a query-conditioned residual graph retriever. Start from the rule ordering. Add a GNN that passes messages from the supplied proteins through the permitted graph and learns a correction to each eligible protein’s retrieval score. Initialize the correction to zero so the starting system exactly reproduces the rules. Learning can still make it worse; validation must detect that.

Train only on training pathways, including hidden members beyond the original shortlist and challenging unrecorded comparison proteins near the selection cutoff. Compare rules, a learned summary-only correction, and the graph correction at the same 256-candidate limit, using the same downstream ranker. Report coverage, the top-20 ceiling, final recall, uncertainty, seed variation and actual compute. Freeze this bounded comparison before examining outcomes.

| Phrase to avoid without explanation | Say this instead |
| --- | --- |
| More elaborate processing of evidence | We inserted the evidence into graph layers (P27b), or built another GNN whose nodes represented individual records (P29). Neither tested design improved the best reference. |
| Value beyond simple rules | Better recovery than the trained mixture of weighted votes from overlapping pathways and a restarting graph walk. |
| Explicit path evidence | Recorded chains connecting a supplied protein to a candidate, summarized by relationship type and starting protein. |
| Modest benefit | About one additional recovered member per 100 hidden under the study’s average-pathway metric; not one more correct answer in every top-20 list. |
| Architectural experiment trains selection | Train a graph-based scoring component before the shortlist is made. Its improvement is a hypothesis to test. |
| Additional recorded members | Proteins already listed as pathway members in the database, hidden from model inputs and later recovered. These are recovered annotations, not new biological discoveries. |
| Same search budget | Both selectors may send the same number of proteins to the ranker. Also report time and memory; equal list size alone does not equal equal computing cost. |

## How to read uncertainty and present the work responsibly

### Recall, percentages and intervals

If 10 recorded members were hidden and 6 appear among 20 predictions, Recall@20 is 6/10 = 60%. Precision based on those recorded members is 6/20 = 30%. A change from 45% to 46% is one percentage point, about a 2.2% relative increase. Use the absolute point change first.

The study’s intervals compare each pair of methods on the same pathways, average prescribed draws and seeds, and resample whole groups of overlapping pathways. This preserves the most obvious dependence. These exploratory intervals are conditional on the fitted runs and do not correct for the complete history of model selection. Report seed ranges as well. An interval containing zero leaves the direction uncertain; it does not prove equivalence. Final confirmation needs the separately calibrated, fixed protocol.

### What is new relative to the literature

PrimeKG provides integrated data; TxGNN studies treatment prediction; BioPathNet develops path-based biomedical link prediction; ULTRA and MOTIF study transferable KG reasoning. Our distinctive emphasis is the combination of partial pathway completion, imperfect supplied proteins, strict membership exclusion, retrieval-versus-ranking diagnosis and traceable evidence controls. This is a defensible project focus, not a verified claim of being the first such study. The proposed retrieval architecture remains a hypothesis.

### Value and ethical limits

A better pathway-completion system could help investigators prioritize proteins for subsequent biological studies. Our benchmark does not demonstrate treatment benefit. Well-studied proteins and processes have denser annotations and may be easier to recover. Missing annotations are not verified negatives, and a named database path is not proof of causation. Report which groups benefit or lose performance and retain negative results.

Suggested disclosure: “AI tools assisted with literature search, code development or review, analysis discussion, and preparation of explanations and presentation materials. The investigators retain responsibility for verifying references, code, study design and reported results. Tool use and verification should be documented for each experiment.” Edit this to match the team’s actual use. This presentation-preparation pass reviewed repository material; it did not independently refit P26–P30.

### How to use the slides

Slides 1–19 provide a roughly 17–20 minute master talk at a deliberate pace, including pauses; slide 20 is a discussion aid. Rehearse to determine actual timing. A future 3-minute version can use slides 1, 4, 9, 11, 17 and 19 at roughly 20, 25, 30, 30, 45 and 30 seconds. Replace the proposed-architecture slide with measured results only when available. Never compress a pending experiment into a completed finding.

## Sources

- **PrimeKG:** [Chandak P, Huang K, Zitnik M. Building a knowledge graph to enable precision medicine. Scientific Data 10, 67 (2023).](https://doi.org/10.1038/s41597-023-01960-3)
- **TxGNN:** [Huang K et al. A foundation model for clinician-centered drug repurposing. Nature Medicine 30, 3601–3613 (2024).](https://doi.org/10.1038/s41591-024-03233-x)
- **BioPathNet:** [Hu et al. Enhancing link prediction in biomedical knowledge graphs with BioPathNet. Nature Biomedical Engineering 10, 1747–1769 (2026).](https://doi.org/10.1038/s41551-025-01598-z)
- **ULTRA:** [Galkin et al. Towards Foundation Models for Knowledge Graph Reasoning. ICLR 2024. Official project and paper.](https://github.com/DeepGraphLearning/ULTRA)
- **MOTIF:** [Huang et al. How Expressive are Knowledge Graph Foundation Models? ICML 2025, PMLR 267:25021–25058.](https://proceedings.mlr.press/v267/huang25a.html)
- **Study:** [Study findings at the reviewed P30 repository snapshot; all claims remain development evidence.](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/CURRENT_FINDINGS.md)
- **P26:** [Study P26 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P26)
- **P27a:** [Study P27a protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27a)
- **P27b:** [Study P27b protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27b)
- **P28:** [Study P28 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P28)
- **P29:** [Study P29 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P29)
- **P30:** [Study P30 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P30)
- [P23 results](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P23/RESULTS_NOTE.md)
- [P24 results](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P24/RESULTS_NOTE.md)
- [P25 results](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P25/RESULTS_NOTE.md)

## Full presentation script

<details>
<summary>Open the slide-by-slide master script</summary>

### Slide 1 — What is a knowledge graph?

A knowledge graph is a map of things and the relationships between them. Each circle represents something, and each line says how two things are connected. Here, a drug can target a protein; a protein can belong to a biological process; and another recorded relationship can connect it to a disease. A protein is one of the working molecules inside a cell. The labels on the lines matter: belonging to a process is different from interacting with another protein. This drawing is an illustration, not a real biological claim. The attraction of a knowledge graph is that we can combine scattered facts and follow connections that would be difficult to see in separate spreadsheets.

Sources: PrimeKG

### Slide 2 — PrimeKG brings the maps together

PrimeKG is a public biomedical knowledge graph developed by researchers in the Zitnik laboratory and collaborators. Its published version brings together twenty resources, with about four million relationships across ten major categories of biological and medical information. Its value is not simply size. It gives otherwise separate resources a shared framework, so a model can connect information about proteins, biological functions, pathways, drugs and diseases. Published studies, including TxGNN and BioPathNet, provide comparative work on drug repurposing and other biomedical prediction tasks. They make PrimeKG a useful research platform. Our current experiments use a carefully restricted part of this graph, not every relationship in the full database.

Sources: PrimeKG, TxGNN, BioPathNet

### Slide 3 — Different links offer different evidence

Suppose protein A is one of the starting proteins, and X is a possible answer. We might know that A interacts with X. Alternatively, both might carry the same recorded functional annotation: a label describing what a protein does. Or they might appear together in another pathway whose membership is permitted as background evidence. These are different reasons to consider X. Combining them could help when one source is missing. But three routes are not necessarily three independent confirmations: several may reuse the same database record. More links are therefore an opportunity, not a promise of better predictions. Our experiments ask which kinds of evidence help and whether the model actually uses them.

Sources: PrimeKG

### Slide 4 — Can we find the hidden team members?

A biological pathway is a collection of molecules involved in a process, such as making energy or repairing damage. Think of it as a working team, rather than necessarily a single straight chain. We take a pathway with known members, show the system a small number of proteins, and hide the rest of its membership records. Can it recover those hidden members from the surrounding network? In the harder version, four supplied proteins are recorded members and one is not recorded as a member. That extra protein represents imperfect input; it is not proof of biological irrelevance. Our aim is to learn from incomplete, partly conflicting evidence, identify what supports a prediction, and test architectural improvements fairly.

Sources: Study

### Slide 5 — First choose candidates. Then rank them.

The system does not initially compare every protein with an equally expensive graph calculation. First, a retriever chooses a shortlist: the proteins that the next model is allowed to consider. In this study, the eligible search space contains about ten thousand eight hundred proteins. The original two-rule shortlist contains about one hundred fifteen proteins after duplicate entries are combined. A ranker then puts these candidates in order and returns twenty. A hidden member can be missed in two ways: it never reaches the shortlist, or it reaches the list but is ranked below twentieth. These need different remedies. A same-size search budget means giving both retrievers the same number of candidate places. It does not automatically mean equal computer time.

Sources: P30

### Slide 6 — Keep the hidden answer out of the graph

To test learning, we must prevent the model from finding a disguised copy of the answer. Pathways that share many members are grouped together. When a group is held out, its membership records are removed before selecting candidates, calculating rule scores or building the model's graph. The proteins and permitted interaction records remain. Five-fold testing rotates which groups are held out; three training seeds repeat the fitting with different random starts and sampling. Our latest comparisons are development experiments within the training collection. They are useful for choosing a method, but they are not final confirmation. One hundred twenty-five reserved pathways remain unopened until the final system and evaluation plan are fixed.

Sources: P26, Study

### Slide 7 — Two simple rules worth beating

The first rule is a weighted vote. Other permitted pathways that share more of our supplied proteins cast stronger votes for their remaining members, with an adjustment for pathway size. The second rule is a graph walk: repeatedly move along permitted connections, return often to the starting proteins, and favor candidates that receive support without simply rewarding highly connected proteins. The formulas for these rules are fixed. In our strongest rules-only comparison, a small learned combiner decides how to mix their scores. These are reasonable comparisons because shared membership and network proximity already contain useful biological information. A new graph network should improve on this informed alternative, not merely beat random guessing.

Sources: Code, P26

### Slide 8 — What does the graph network learn?

A graph neural network stores each object as a vector of numbers. During message passing, a protein receives numerical information from its neighbors and transforms and combines that information. Training changes these transformations so hidden recorded members tend to receive higher scores than comparison candidates. We began with MOTIF, a published knowledge-graph learning framework that recognizes recurring relationship patterns. We adapted its last two entity-processing layers and its final scoring component to our pathway examples, while keeping earlier parameters fixed. That is more than training a final classifier, although it is not training the entire foundation model from scratch. A lower score for an unrecorded protein is a training convention, not proof that the protein cannot participate in the pathway.

Sources: MOTIF, P26

### Slide 9 — Graph learning contributes about six points

Here is the foundation result under the stricter evidence policy. Learned rules alone recover about thirty-nine percent of the hidden recorded members. MOTIF with the rules recovers about forty-five percent. The paired gain is six point zero three percentage points, with a ninety-five percent interval from five point two three to six point eight one. This supports a useful contribution from graph learning in our tested pipeline. MOTIF also exceeded the older ULTRA pipeline, but by less than one point. That smaller comparison does not establish that MOTIF is universally the better architecture: ULTRA used a recipe selected for MOTIF. The important result is that learned graph computations add value beyond an already informed rules-based comparator.

Sources: P26

### Slide 10 — Keep the route, not just its total score

A path is a chain of recorded connections from a supplied protein to a candidate. For example, A and X may connect through a shared function label; B may connect to X through an interacting protein. Explicit path evidence means preserving information about these routes: which supplied protein started the route and what kinds of relationship it followed. P27a summarizes eight predefined route types separately for each supplied protein, rather than reducing everything to the two rule scores. A small trained scorer reads those summaries alongside the network and rule scores. The graph network's weights stay frozen. This is a richer use of the same permitted evidence, not the discovery of eight new biological mechanisms.

Sources: P27a

### Slide 11 — Detailed evidence adds about one point

Adding this detailed evidence increased average recall by one point zero three percentage points, from forty-four point six five to forty-five point six eight. The paired interval is positive. Calling this a modest benefit means approximately one additional recovered member per hundred hidden members when averaging pathways equally. It is not one extra correct answer in every twenty predictions. When we exchanged candidates' evidence, the gain disappeared. That makes it less likely that the gain comes simply from adding another trainable component. Most of the improvement came from molecular interactions and shared functions, although keeping all eight evidence types performed better than using molecular evidence alone. These are development findings, not confirmation on the reserved pathways.

Sources: P27a

### Slide 12 — Two architectural ideas met a strong control

We also tested more elaborate ways to process the evidence. In P27b, we inserted evidence into the last graph layers so it could affect the network while messages were being passed, rather than only affecting the final score. This did not outperform adding evidence at the end. In P29, a new small graph network represented the individual records and the records shared between paths. It performed essentially the same as a comparably sized model that received summary numbers. These results do not show that new architectures cannot help. They show that these particular changes did not earn an advantage under the tested budgets. P29 used reduced training, which limits the conclusion. Architecture remains our research question, not an outcome we assume.

Sources: P27b, P29

### Slide 13 — Remove a cited record. Does the answer change?

Next we checked whether the records we would name in an explanation actually mattered to the model. We selected prediction instances that detailed evidence had moved into the top twenty. After deleting three named records and recomputing the pipeline, ninety-four percent left the top twenty. Deleting three matched records on other paths produced fourteen percent. This is evidence that the selected predictions depend strongly on the named records. It also reveals sensitivity to missing information. It does not establish a biological mechanism or measure a real-world database-error rate. The simplest record-selection method worked at least as well as the learned alternative. The separate score-drop statistic is in standardized score units; it is not a recall improvement.

Sources: P28

### Slide 14 — A longer list helps—but only a little at the end

P30 separated finding candidates from ranking them. Expanding the rule-selected list from about one hundred fifteen to two hundred fifty-six increased the fraction of hidden members available from sixty-three to seventy-three percent on this evaluation draw. Final recall rose much less: from forty-five point one one to forty-five point eight eight percent, a gain of zero point seven seven points. The model weights were unchanged, but the candidate graphs and some features were recomputed. This is therefore an improvement in the whole procedure, not proof that list length alone caused every recovered answer. More available answers do not automatically become better top-twenty predictions. That observation motivates adapting the final scorer to the wider lists.

Sources: P30

### Slide 15 — The trained retrievers did not beat the rules

The other part of P30 trained small candidate selectors. At the same list size, the better tested learned variant included about fifty-eight percent of hidden members, compared with about sixty-three percent for the rules. Across the full four-draw comparison, the deficit was four point nine four percentage points. These were small learned scoring models, not graph-neural retrievers, so this does not test or reject a new GNN retrieval architecture. Some fits were unstable, and the reasons for failure have not been isolated. The practical decision is to keep the rule retriever as our reference. A future architecture must first reproduce that strong starting point and then demonstrate a paired improvement under the same candidate limit.

Sources: P30

### Slide 16 — Can training make better use of the wider list?

The next experiment is running; there is no result to show yet. The central comparison should distinguish three procedures: the original list and scorer; a wider list with the scorer unchanged; and the wider list with the final scorer trained for that setting. Comparing the third with the second isolates the benefit of adaptation at the wider list size. Comparing the third with the first measures the total practical improvement. This is a training and pipeline experiment, not yet the new graph architecture. Its role is to establish a stronger reference before we spend time changing the model that selects candidates. Hard and clean inputs, repeated input draws, runtime and paired uncertainty should all remain visible.

Sources: Planned

### Slide 17 — A new architecture should improve the search

Our proposed architectural step moves graph learning earlier, into candidate selection. Start with the rule ordering, then let a query-conditioned graph network learn a correction from the supplied proteins and permitted connections. Initialize that correction to zero so the starting system reproduces the rules; this is a safeguard at initialization, not a guarantee after training. Train on held-out-member examples from training pathways, including members outside the old shortlist and difficult comparison candidates near its cutoff. At test time, both methods receive two hundred fifty-six candidate places, and the same final ranker assesses them. Success means including more previously hidden recorded members and improving final recall. A summary-only model is essential to show whether message passing, rather than added capacity, earns the gain.

Sources: Proposed, BioPathNet

### Slide 18 — Our contribution is the question and the tests

Published work gives us strong foundations. PrimeKG integrates the data. TxGNN studies treatment prediction, BioPathNet learns from paths for biomedical link prediction, and ULTRA and MOTIF study transferable graph reasoning. We do not claim to have invented graph learning, path evidence or biomedical knowledge graphs. Our focus is completing a partially observed pathway while separating candidate selection from ranking, preventing membership shortcuts, and testing whether traceable evidence changes performance and explanations. We compare each new component with simpler ways of using the same information. The proposed retrieval architecture would be an additional contribution only if those comparisons support it. We should describe it as a candidate research direction until the model and its controls have been evaluated.

Sources: PrimeKG, TxGNN, BioPathNet, ULTRA, MOTIF

### Slide 19 — Recover knowledge. Trace support. Test the next idea.

The current findings are useful but bounded. Graph learning improves on learned rules. Detailed paths add a smaller benefit and expose which records selected predictions depend on. Two tested architectural changes did not improve the strongest reference. A wider rule list offers a new, measurable opportunity. The medical value is a better way to prioritize biological hypotheses for investigation; these experiments do not establish new treatments or patient benefit. Annotation bias can favor well-studied proteins, and unrecorded members are not necessarily wrong. We will report these limitations, disclose AI assistance in coding and communication, and retain human responsibility for the analysis. The next goal is a model whose added complexity earns its place through a fair, interpretable test.

Sources: Study

### Slide 20 — Two numbers that are easy to misread

Recall at twenty asks: of all the hidden recorded members, what fraction appeared among the first twenty predictions? If there are ten hidden members and six are returned, recall is sixty percent. This does not mean sixty percent of the twenty predictions are correct: that fraction would be six out of twenty, or thirty percent, if those are the only recorded members returned. An improvement of one percentage point is an absolute change, for example forty-five to forty-six percent. Our paired intervals compare the methods on the same pathways and resample groups of overlapping pathways. An interval containing zero leaves the direction uncertain; it does not establish equality. These exploratory intervals also do not remove the uncertainty introduced by repeated model selection.

Sources: Study

</details>

## Updating this guide

Add P31 only after its protocol, result table, cohort and comparison have been checked. Preserve unsuccessful experiments and distinguish proposed architectures from completed results. No experiment code or original result files were changed for this presentation.
