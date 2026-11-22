# Finding missing members of biological pathways

> Reader guide • Reviewed through P31 at commit `b7cf87f` • P32 proposed.

Start with the overview below. Use the experiment sections for the evidence, and expand the presentation script only when preparing to speak. Original plans, code and results remain in their existing locations.

[Open the visual presentation](https://chatgpt.com/space/page_3b6fd750509081918b6a1370ff08bf63). Access to that presentation may require separate sharing.

## Finding missing members of biological pathways

Carol Kiekhaefer and collaborators • 22 November 2026 • Reviewed results through P31. P32 is proposed.

### The research question

We know only part of a biological process. Can a model use the surrounding network to find the parts we have hidden—and show which connections support its answers?

A knowledge graph is a map of objects and named relationships. PrimeKG brings together biological and medical information in this form. A protein is a working molecule in a cell. A pathway is a group of molecules involved in a process, such as producing energy. We show the model a few proteins from a pathway and ask it to identify additional members.

### The starting model and why we use it

MOTIF is a published graph neural network framework: a model that learns patterns in connected data. Its name refers to recurring connection patterns, or motifs. We use MOTIF as our baseline—the established model against which we compare a new method. It was chosen because it can work across graphs with different objects and relationship types, has publicly released code and trained parameters, and can be adapted to our pathway task.

### What we are accomplishing

| Aim | What we do |
| --- | --- |
| Learn from a partial picture | Supply only a few pathway proteins, hide other known members, and test whether network connections help recover them. Also test an input containing one protein absent from that pathway’s recorded list. |
| Identify improvements fairly | Give competing methods the same starting proteins and allowed graph information. Change a specified component, then compare their results on the same questions. |
| Make supporting evidence traceable | Identify the recorded connections linking an input protein to a proposed answer. Remove selected records and check how the prediction changes. |

Recall@20 is the percentage of hidden recorded members found among the first 20 predictions. Graph learning improved this measure by about six percentage points over our learned combination of two graph rules. More detailed connection evidence added about one further point. The following pages explain these comparisons and the architectural tests.

This research is developing a tested way to reconstruct incomplete pathway knowledge and prioritize proteins for further investigation. A separate collection of 125 pathways is reserved to evaluate the final chosen method.

## The essential words with examples

We use the same example throughout: the database lists A–J as ten members of a pathway. Letters represent proteins; they are teaching examples rather than a real experimental result.

| Term | Meaning in this project |
| --- | --- |
| Recorded member | A protein listed as belonging to a pathway in the database. The list is our reference answer for the experiment. |
| Input or supplied protein | A protein shown to the model at the start. The code also calls these proteins clues. For example, the model may receive A, B, C, D and E. |
| Input draw | One selection of the starting proteins. A second draw might supply B, D, F, H and J from the same pathway. This tests sensitivity to which members are initially known. |
| Background graph | The other objects and connections the model can examine: protein interactions, function labels and allowed membership records from other pathways. |
| Evidence policy | The rules specifying which records may be used. Our strict policy removes membership records for the held-out pathway groups before any relevant calculation. |
| Eligible protein | A protein represented in the study’s search universe that is allowed to be an answer to this question. Input and other explicitly excluded proteins are removed. In the P30 setup, about 10,843 remain. |
| Candidate shortlist | The smaller set of eligible proteins passed to the detailed ranking model. A protein outside this set cannot be returned by that ranking step. |
| Rule and rule score | A fixed calculation for ordering proteins. A rule score is the number that calculation assigns to a candidate. Our rules use shared pathways and movement through graph connections. |
| Scorer and candidate score | A scorer is a calculation or trained model that assigns one number to each candidate. Higher numbers place a candidate earlier in the list. The number is a ranking signal, not automatically a probability. |
| Recall@20 | Hidden recorded members found in the first 20 predictions ÷ all hidden recorded members. If 3 of 5 hidden members are found, recall is 60%. |
| Baseline | The reference method a proposed change must beat. We use informed graph rules, adapted MOTIF, and then the strongest established combination appropriate to each experiment. |

A percentage point describes an absolute difference: increasing recall from 45% to 46% is a one-point gain. Throughout the guide, pilot recall means the average of pathway recalls, with each pathway receiving equal weight.

## One pathway question from beginning to end

### Two versions of the same question

| Condition | Proteins supplied | Answers we ask the model to recover |
| --- | --- | --- |
| Five-member input, called clean in the code | A, B, C, D, E — all five are recorded members. | F, G, H, I, J |
| Four members plus one unlisted protein, called hard in the code | A, B, C, D, X — X replaces E and is absent from this pathway’s recorded list. | F, G, H, I, J |

The database lists no membership of X in this pathway. That makes X a deliberate extra input for the experiment. Biology may be incompletely documented, so we say “unlisted protein” rather than asserting that X can never participate in the process. “Clean” simply means all five supplied proteins are recorded members.

We exclude A–E and X from the answers in both versions. In particular, E does not become an extra target when it is replaced. Thus both versions are judged against exactly the same five hidden members, F–J.

### The graph shown to the model

The pathway’s own membership list is hidden. Other records can remain: for example, A interacts with I, or B and G have the same function label. The model uses these connections to rank possible answers. During training, the learning algorithm keeps the hidden membership list separately to calculate mistakes. During evaluation, the hidden list is used only to assess predictions after they have been made.

### The three pathway collections

| Collection | Purpose |
| --- | --- |
| 746 training pathways | Examples used to fit model parameters. We also subdivide these pathways to compare experimental methods without fitting a model on the particular group it is evaluating. |
| 134 development pathways | A separate collection used earlier to assess proposed changes and guide model choices. Development means the model-building stage. Once results influence those choices, this collection is no longer a fully untouched final test. |
| 125 reserved pathways | A collection set aside to assess the final procedure after its architecture, training and evaluation plan have been selected. |

Pathways with many shared members stay in the same group. Otherwise, hiding one pathway while leaving an almost identical membership list visible could make the task artificially easy. Removing the held-out groups’ lists before retrieval, scoring and training provides a fairer comparison.

## MOTIF and the origin of its trained parameters

### What the graph model learns

A graph neural network represents objects using vectors—lists of numbers. In a processing layer, an object collects numerical information from connected objects. Learned transformations change and combine these messages. Repeating this operation lets the model use information from farther away in the graph. MOTIF also models recurring patterns among relationship types, allowing its learned computations to be applied to graphs with new names and types of connections.

### Where the starting weights came from

Weights are the adjustable numerical parameters learned during training. Our starting file is motif_3g.pth, released in the authors’ official MOTIF repository for the ICML 2025 paper “How Expressive are Knowledge Graph Foundation Models?” The authors report training it for 40,000 steps on FB15k237, WN18RR and CoDExMedium, three general knowledge-graph benchmarks. We use that released checkpoint as our starting point.

The project pins the original code to commit 30b2ff3c64892a14f1715b3e929855fc1abd2c81 and records the checkpoint’s SHA-256 fingerprint beginning 0f2e4f7d. These identifiers allow the team to verify which starting model was used. The source links are in the reference section.

### What adapted network means

The adapted network is that starting MOTIF model after additional training on our pathway-completion examples. We update its last two entity-processing GNN layers and its final score-producing neural network. The relationship-processing network and first four entity layers retain their pretrained values. This additional task-specific training is called fine-tuning.

| Model state | What changes |
| --- | --- |
| Released pretrained MOTIF | Starts with parameters learned by the original authors. |
| Adapted or fine-tuned MOTIF | Some parameters are updated using our training pathways so the model learns to recover hidden members. |
| Frozen adapted MOTIF | Uses those updated parameters without changing them again during the experiment. It still calculates new representations and scores for each new question. |

This makes MOTIF a useful baseline: it supplies an established method for learning graph structure, while allowing us to test whether our biological-evidence features or architectural changes add value on the same task.

## How one training example changes the model

Continue with supplied proteins A–E and hidden recorded members F–J. The model receives A–E and the allowed background connections. It is not given the F–J membership list as an input feature.

| Step | What happens |
| --- | --- |
| 1  Build the allowed graph | Remove the held-out membership records. Keep the permitted interactions, function labels and other pathway records. “Permitted” means the evaluation policy allows the model to use them. |
| 2  Form candidate descriptions | Message passing turns the relevant connections into vectors of numbers for the proteins being considered. These vectors are computed from the graph and the supplied proteins. |
| 3  Produce candidate scores | The final scoring network reads each candidate’s numerical description and outputs one ranking number. Sorting those numbers determines the candidate order. |
| 4  Measure an ordering mistake | Illustrative example: recorded hidden member G scores 1.2, while unlisted candidate Z scores 2.1. The ranking loss is larger because G falls below Z. These numbers illustrate the idea; they are not measured pilot scores. |
| 5  Adjust the trainable weights | Backpropagation calculates how small parameter changes would change the loss. The optimizer uses these calculations to adjust the selected weights, seeking lower loss across training examples. |
| 6  Repeat across pathways | Repeated examples develop a learned scoring function that can be applied to a new pathway question. It must then be evaluated on questions excluded from that fit. |

### What the training labels mean

The database tells us that G is a recorded member and that Z has no recorded membership in this pathway. Training generally encourages G to rank above Z because we are testing recovery of recorded knowledge. Some unlisted proteins may later prove to be real members. We therefore interpret the output as a priority ranking for further investigation, with membership evidence evaluated separately.

### From a score to a reported result

If G moves from rank 24 to rank 18, it enters the first 20 predictions and can increase Recall@20. Changing its score without moving a hidden member across that cutoff may leave Recall@20 unchanged. Scores and recall measure different aspects of the system.

## The two rules and the meaning of a wider list

### Rule 1  Weighted votes from other pathways

Suppose another allowed pathway contains A, B, G and H. Because A and B are supplied proteins, that pathway gives support to G and H. Pathways sharing a larger proportion of their membership with the supplied set give stronger votes. The calculation adjusts for pathway size, so a huge pathway does not automatically provide the strongest match.

### Rule 2  Movement through the graph

Imagine repeatedly moving from a supplied protein along a connection to another object, while often returning to the starting protein. Proteins receiving stronger support through these graph walks receive higher scores. The implementation combines support from the different starting proteins and adjusts for connectivity, so simply having many neighbors is less rewarding.

These rules are fixed calculations: their formulas are chosen in advance. A small learned combiner can then learn how to mix the two scores. The rules are useful baselines because shared pathway membership and proximity in the graph already contain meaningful information.

### How about 115 candidates are selected

Each rule proposes its highest-ranked proteins, originally up to 64 from each rule. We combine the two lists, remove repeated entries and apply the experiment’s exclusions. Because many proteins appear in both lists, the final shortlist averages about 115 distinct proteins. Those are the candidates the detailed ranker considers.

### What a wider rule list means

A wider rule list contains more proteins chosen using the same rule-based evidence. In P30, the longer list contained 256 candidates rather than about 115. This gives proteins below the earlier selection boundary a chance to be considered by the ranker. It expands the set of possible answers; it does not add new biological relationships to PrimeKG.

At the same search budget, two retrievers may each send exactly 256 proteins to the downstream ranker. A retriever is the procedure that selects that list. The methods can differ in which proteins they choose. Runtime and memory are measured separately, because an equal list size does not imply equal computational effort.

## P27a and the final scorer explained

### What we added to the adapted graph network

P27a keeps the adapted MOTIF network fixed and adds a small trained final scorer. This scorer combines three sources: MOTIF’s candidate score, the scores produced by the two rules, and summaries of the recorded routes connecting each supplied protein to each candidate. Its output is a revised number used to order the candidates.

### How the scorer reads the path summaries

For each candidate, there are five supplied proteins and eight predefined route patterns. The evidence therefore begins as a table of 5 × 8 = 40 values. Each value summarizes the strength of recorded paths of one pattern from one supplied protein to that candidate. A zero means no counted path of that pattern was found; a larger value reflects more or more strongly weighted routes.

A small neural layer reads each supplied protein’s row. The model then combines the rows using their average and maximum, before producing the final candidate score alongside the model and rule information. This retains information about the contribution of individual supplied proteins while making the result independent of the order in which the five inputs are listed.

### What out-of-fold scores mean

To train a reliable combiner, we give it predictions made on examples that the predicting model was not fitted to. For example, divide the training pathway groups into five portions. Fit MOTIF using four portions, then score the fifth. Repeat until every portion has predictions from a model that excluded it. These are out-of-fold scores.

The final scorer learns from those predictions and the known answers. A further held-out group is used to evaluate the complete system. The project uses nested groups for these roles: the evaluation pathway’s group stays out of both fitting stages. Relevant membership records are removed throughout. This prevents the scorer from learning only how to combine unrealistically easy predictions on examples MOTIF already fitted.

### Why these definitions matter

Frozen refers to fixed parameter values, not a fixed output for every question. Scorer means the learned score-producing calculation. Rule scores are the numerical outputs of the two fixed rules. A path-type summary is a weighted total for one connection pattern, rather than the full list of records. The next page lists all eight patterns.

## The eight connection patterns used in P27a

A is a supplied protein, X is a candidate, and I is an intermediate protein. A function label describes an activity a protein can perform. A visible pathway is another pathway whose membership records are allowed by the experiment’s evidence policy.

| Code | Pattern in ordinary language | Illustrative route |
| --- | --- | --- |
| P | A interacts directly with X. | A — X |
| PP | A and X interact with the same protein I. | A — I — X |
| F | A and X share a molecular-function label. | A — function — X |
| M | A and X belong to the same allowed background pathway. | A — pathway — X |
| PF | A interacts with I; I and X share a function label. | A — I — function — X |
| FP | A and I share a function label; I interacts with X. | A — function — I — X |
| PM | A interacts with I; I and X share an allowed pathway. | A — I — pathway — X |
| MP | A and I share an allowed pathway; I interacts with X. | A — pathway — I — X |

The lines here mean recorded connections, not necessarily directions of biological influence. F and M are two-edge routes even though each has a one-letter code. PF and FP are different because the interaction occurs at opposite ends relative to the supplied protein.

### How a summary value is calculated

The code counts paths matching each pattern and gives less weight to paths passing through highly connected objects. This reduces the influence of a protein or function label connected to very many objects. The weights along a path are multiplied; weights from qualifying paths are added. Values are then rescaled before entering the scorer. These are weighted evidence totals, not probabilities.

### Why eight patterns

The declared P27a protocol selected four basic patterns and four mixed extensions, all using the permitted interaction, function and membership records. The set keeps routes short and interpretable while preserving the distinction between which kind of evidence appears near the supplied protein and near the candidate. Eight is the fixed design of this pilot; it is not a biological constant or an experimentally established optimal number.

The rationale for this manageable set is that the same evidence can be tested in several forms: kept by type and input protein, combined into totals, or assigned to the wrong candidate as a control. Longer or different patterns would require a separate comparison.

## The two architectural designs we tested

Architecture means the arrangement of the model’s computational parts: what information they receive, how they exchange it and where a score is produced.

### P27b  Let path evidence influence graph processing

In P27a, the graph network finishes its work before the path summaries are combined with its score. P27b tested supplying the summaries earlier, as additions to candidate representations before the last two graph-processing layers. This lets evidence affect how information moves between connected objects, instead of affecting only the final ordering.

The comparison trained both versions under the same joint-training procedure: evidence entering the graph layers versus evidence added at the end. The earlier-entry design changed Recall@20 by −0.08 points relative to the late design, with an interval from −0.20 to +0.05. This tested insertion method provided no demonstrated advantage, so we retained the simpler P27a procedure.

### P29  Show the model when routes share a record

Several paths can reuse the same database record. For example, routes starting at A and B may both eventually pass through the same interaction I—X. P27a’s summaries can add the support from those routes without explicitly showing the shared record as an object.

P29 built a small evidence graph containing records and intermediate objects so the new network could represent that sharing. It was compared with a similarly sized neural model that received summary numbers instead. This asks whether the explicit graph arrangement provides useful information beyond the summaries.

The shared-record network differed from the summary model by −0.01 recall points [−0.15, +0.13]. Its difference from P27a was +0.14 [−0.03, +0.31]. Under the reduced training budget used, the extra graph structure did not demonstrate a performance advantage.

### What these experiments accomplished

They tested two concrete architectural ideas and identified a strong, economical reference for the next study: adapted MOTIF with the P27a evidence scorer. Future architectures should be compared with that reference under the same experimental conditions. Other ways to use graph structure remain testable.

## The principal performance findings

The main outcome is average pathway Recall@20: the percentage of hidden recorded members recovered among the first 20 predictions. Paired comparisons mean both methods answer the same pathway questions.

| Experiment and question | Finding | What it tells us |
| --- | --- | --- |
| P26 strict comparison — does graph learning add useful information? | Learned rule combination: 38.63%. MOTIF + rules: 44.65%. Paired gain: +6.03 points [5.23, 6.81]. | The adapted graph network contributes beyond an informed rule-based system. The paired gain uses unrounded values. |
| P26 — does the chosen backbone matter? | MOTIF + rules exceeds ULTRA + rules by +0.77 points [0.50, 1.04]. ULTRA is an earlier related graph-learning framework. | The graph-versus-rules gain is much larger than the difference between these two tested model pipelines. Training recipes still matter. |
| P27a — do detailed path summaries help? | Recall rises from 44.65% to 45.68%: +1.03 points [0.72, 1.41]. | The final scorer benefits from richer use of the permitted connection evidence. |
| P27a — is the correct evidence pairing important? | Giving each candidate another candidate’s evidence produces −0.01 points [−0.09, +0.07] versus baseline. | The improvement depends on supplying relevant evidence, rather than merely adding trainable parameters. |
| P27a — which evidence matters? | Molecular-only gain: +0.75. Pathway-only: +0.07. Keeping all eight types exceeds molecular-only by +0.28 [0.11, 0.45]. | Interactions and shared functions supply much of the gain; the full set is retained because it performs better than molecular evidence alone. |

### What a modest benefit means

A 1.03-point increase means roughly one additional recovered member per hundred hidden members under the equal-pathway average. It is a useful incremental improvement over a strong reference. Its practical importance depends on consistency across runs, computational cost and the intended research use.

The intervals quantify uncertainty in paired development comparisons. They are not the result of the final reserved-pathway evaluation. P27a and P27b reused the same pathway questions, so their agreement is consistency across designs rather than a separate population replication.

## What explanations and candidate selection taught us

### P28  Test whether the named records matter

For predictions that path evidence lifted into the first 20, deleting three named records removed 94% from the first 20, versus 14% after matched deletions on other supporting routes. This tests the model’s dependence on recorded evidence. The analysis covered 2,211 prediction instances involving 1,115 distinct proteins. The additional score drop of 1.07 uses standardized score units, not recall points.

### P30  Establish the next comparison

Small trained candidate selectors reached 58.41% coverage versus 63.35% for the rules at the same list size: −4.94 points [−6.30, −3.54]. These selectors were not GNN retrievers. A wider rule list showed a +0.77-point final-recall gain on one input draw. P31 then evaluated all four draws.

### P31  Keep 256 candidates with the original scorer

| System | Hard input: four members + one unlisted protein | Clean input: five recorded members |
| --- | --- | --- |
| A. About 115 candidates; original scorer | 45.68% Recall@20 | 49.19% Recall@20 |
| B. 256 candidates; original scorer | 46.14% | 49.75% |
| C. 256 candidates; refitted scorer | 46.13% | 49.67% |

The wider list improved hard-input recall by +0.46 points [0.24, 0.71] and clean-input recall by +0.57 [0.26, 0.94]. Refitting the final scorer added −0.01 [−0.15, +0.13] on hard input. System B is the new reference procedure. Each pathway’s result averages four input draws and three seeds; this remains development evidence.

The wider list contains 72.92% of hidden members versus 63.35% previously. About 9.9% of newly listed member instances enter the reported 20. The net gain is smaller because recovery among members from the original list decreases. The roughly 5% ratio of net recall gain to coverage gain is a different measure; it is not the percentage of newly listed proteins recovered.

On one input draw, allowing additional candidates under identical scores added +0.70 points [0.41, 1.02]. Changed graph context and feature scaling contributed +0.08 [−0.18, +0.34]. This diagnostic favors the larger answer pool as the main explanation on that draw; its small context effect remains uncertain.

## Earlier experiments and the next architectural question

| Stage | What the work contributed |
| --- | --- |
| Early audits through P17 | Checked which information was visible, whether similar pathways offered answer shortcuts, how inputs affected results and which proteins reached candidate lists. |
| P18 | Training the last graph layers improved recall over training only the score-producing component by +1.53 points [0.76, 2.32] in that setting. |
| P19–P21 | Training with missing connections helped compared with ordinary training, but a special advantage for deleting whole evidence categories over a stronger random-deletion control remained uncertain. |
| P20 | A learned message-weighting addition did not improve the reference: −0.07 points [−0.20, +0.05]. |
| P22–P23 | An additional objective learned to predict hidden numerical representations. P23 added +0.45 points to MOTIF, but offered little advantage over simpler additions. A unique benefit from the JEPA-inspired objective was not established. |
| P24–P25 | Examined input quality and combined graph-model scores with rule scores. The rules retained complementary information. A claim attributing the gain specifically to ranking loss was later corrected. |
| P26 strict rerun onward | Removed held-out membership lists throughout candidate selection, graph construction and fitting. The graph network’s advantage persisted under this stronger comparison. |

### What P31 changes

Both stages have substantial room to improve. With 256 candidates, ideal ordering of the available members would reach 63.68% Recall@20, compared with the actual 46.14%. The overall top-20 ceiling is 79.35%, because some pathways have more than twenty hidden members. These are calculated upper bounds, not scores achieved by a model.

Thus approximately 15.7 points separate the global ceiling from the list’s ceiling, and 17.5 points separate the list’s ceiling from the actual score. A new graph model should be tested both for choosing candidates and for using its information to order them. Improving list coverage alone is insufficient.

P31’s hard-input totals are 81,343 versus 82,025 recovered member instances, a net gain of 682 across repeated draws and seeds. These are not 682 distinct discoveries. In the descriptive code, the reported 1,880 “lost” is a net reduction in hits among proteins on the original list; individual gained and displaced identities need a separate set-based comparison.

## P32: learn which proteins deserve consideration

Proposed architectural pilot, not a completed experiment. Question: can a graph network improve the final twenty answers by learning which proteins to consider, which to prioritize, or both? The reference is P31 system B, with 256 rule-selected candidates and the original adapted MOTIF-plus-evidence scorer.

### How the proposed model works

Place an input signal at each supplied protein. Pass and transform those signals through allowed interactions, function links and training-pathway membership records. A small relation-aware GNN produces a score for every eligible protein. Add its learned correction to the existing rule ordering. Start the final correction at zero, while retaining nonzero internal parameters, so the initial candidate list exactly matches the rules. This starting condition does not guarantee that later training will improve it.

| Arm | How candidates are selected | How the same 20 output places are assigned |
| --- | --- | --- |
| Reference | Existing rules select 256 | Original frozen final scorer |
| Retrieval only: primary | Rules plus the learned graph correction select 256 | Original frozen final scorer |
| Ranking only: secondary | Existing rules select the same 256 | Original score plus a learned use of the graph score |
| Both: secondary | Rules plus the graph correction select 256 | Same graph-score addition used for ranking |

Use the same trained graph model across roles. For the ranking addition, train only a small added component on predictions made outside the fitting data; retain the original scorer. Include a matched addition without the new score and a similarly sized summary-feature model without message passing. These controls test whether improvement comes from graph computation rather than an extra fitting opportunity.

### Training, decision and feasibility

Include recorded members beyond the old list in training. Compare them with unlisted candidates near the selection boundary and a sample from elsewhere. Hold the loss, sampling and fitting budget constant across graph and summary models. Use the strict grouped evidence policy, five folds, four input draws and three seeds. Any added ranking component requires nested out-of-fold scores.

Primary outcome: final Recall@20 for retrieval-only versus system B, with a clean-input safeguard. Report coverage, attainable Recall@20, candidate turnover and runtime separately. A gain over the summary control is needed to attribute value specifically to message passing. Settle interval calibration and freeze the decision rule before scoring P32.

First benchmark the exact implementation on the intended accelerator, including memory and full training cost. The existing CPU probe measures a generic family member only. NBFNet supplies precedent for query-conditioned propagation; A*Net motivates learned selective expansion if full-graph computation is too costly. The proposed application and controls require testing; no architectural priority claim is made.

## Interpretation, study value and responsible use

### How uncertainty is assessed

The study compares methods on matched pathway questions. It averages the specified starting-protein selections and training runs, then repeatedly resamples groups of overlapping pathways to calculate an uncertainty interval. A training seed sets the random choices for one run; repeating seeds shows whether results depend strongly on those choices.

An interval containing zero means the data do not clearly establish the direction of the difference. It does not prove two methods identical. Intervals excluding zero can support an incremental improvement, but its size, computational cost and stability still matter. The earlier model-selection history is another reason to use the reserved pathways for the final fixed evaluation.

### Positioning the research

PrimeKG provides integrated evidence. TxGNN investigates treatment prediction; BioPathNet learns from biological paths; ULTRA and MOTIF provide transferable graph-learning models. Our study brings these ideas to recovery of pathway members from partial, sometimes conflicting input, with controls that separate candidate selection, ranking and dependence on recorded evidence.

The intended value is to help investigators prioritize proteins and the supporting records for subsequent study. Database coverage varies: well-studied proteins often have more connections and annotations. We therefore assess predictive performance alongside input quality, evidence availability and the reasons for a prediction.

### AI assistance and scientific responsibility

Suggested disclosure: “AI tools assisted with literature search, code development or review, analysis discussion, and preparation of explanations and presentation materials. The investigators retain responsibility for verifying references, code, study design and reported results.” The final disclosure should reflect the team’s actual use.

### Using the master presentation

The twenty-slide deck provides a longer presentation with a complete speaking script and a final metric-explanation slide for discussion. A future three-minute selection can focus on the knowledge-graph idea, the pathway task, the strongest graph-learning result, path evidence and the architectural next step. Rehearse the shorter script separately rather than speaking the longer notes faster.

Keep measured findings and planned tests visually distinct. The P31 results now define the reference procedure. P32’s architectural comparisons remain proposed until the protocol, implementation and measurements are complete.

## Sources

- **PrimeKG:** [Chandak P, Huang K, Zitnik M. Building a knowledge graph to enable precision medicine. Scientific Data 10, 67 (2023).](https://doi.org/10.1038/s41597-023-01960-3)
- **TxGNN:** [Huang K et al. A foundation model for clinician-centered drug repurposing. Nature Medicine 30, 3601–3613 (2024).](https://doi.org/10.1038/s41591-024-03233-x)
- **BioPathNet:** [Hu et al. Enhancing link prediction in biomedical knowledge graphs with BioPathNet. Nature Biomedical Engineering 10, 1747–1769 (2026).](https://doi.org/10.1038/s41551-025-01598-z)
- **ULTRA:** [Galkin et al. Towards Foundation Models for Knowledge Graph Reasoning. ICLR 2024. Official project and paper.](https://github.com/DeepGraphLearning/ULTRA)
- **MOTIF:** [Huang et al. How Expressive are Knowledge Graph Foundation Models? ICML 2025, PMLR 267:25021–25058.](https://proceedings.mlr.press/v267/huang25a.html)
- **MOTIF_weights:** [Official MOTIF repository, checkpoint documentation: motif_3g.pth and its three-graph pretraining mixture.](https://github.com/HxyScotthuang/MOTIF#checkpoints)
- **P27a_code:** [P27a implementation: evidence(), TYPES and EvidenceRanker; eight weighted path patterns.](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27a/p27a.py)
- **P27a_plan:** [P27a declared experiment plan: eight path patterns and nested fitting procedure.](https://github.com/cmkiekha/csci-5922-project/blob/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27a/EXPERIMENT_PLAN.md)
- **Study:** [Study findings through P31 at commit b7cf87f; development evidence.](https://github.com/cmkiekha/csci-5922-project/blob/b7cf87fd588fc51556efc0a29afcd68d1e7acc88/primekg-research/CURRENT_FINDINGS.md)
- **P26:** [Study P26 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P26)
- **P27a:** [Study P27a protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27a)
- **P27b:** [Study P27b protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P27b)
- **P28:** [Study P28 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P28)
- **P29:** [Study P29 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P29)
- **P30:** [Study P30 protocol, tables and results at the reviewed snapshot.](https://github.com/cmkiekha/csci-5922-project/tree/6eb7da5e5da51e786125a3ee9974673015c23554/primekg-research/primekg_project/pilots/P30)
- **P31:** [P31 plan, code and result tables at the reviewed commit b7cf87f.](https://github.com/cmkiekha/csci-5922-project/tree/b7cf87fd588fc51556efc0a29afcd68d1e7acc88/primekg-research/primekg_project/pilots/P31)
- **NBFNet:** [Zhu et al. Neural Bellman-Ford Networks. NeurIPS 2021.](https://arxiv.org/abs/2106.06935)
- **AStarNet:** [Zhu et al. A*Net: A Scalable Path-based Reasoning Approach for Knowledge Graphs. NeurIPS 2023.](https://arxiv.org/abs/2206.04798)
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

A pathway is a group of molecules involved in a process, such as producing energy. We take a pathway whose membership is recorded, show the model a few proteins and hide the remaining membership records. Imagine that the database lists proteins A through J. In the five-member input, the model receives A through E. In the harder input, X replaces E, and X is not listed in this pathway. Both versions are asked to recover the same remaining members, F through J. The code calls these clean and hard inputs. These names describe our experimental setup. The objective is to learn from a partial picture, test the effect of an extra unlisted protein, and identify the connections supporting each prediction.

Sources: Study

### Slide 5 — First choose candidates. Then rank them.

Our system makes two decisions. First, a retriever selects a shortlist: the proteins allowed to proceed to the detailed ranking step. In this experiment, about ten thousand eight hundred proteins are eligible, meaning they belong to the study's search universe and have not been excluded as supplied proteins or by the evaluation rules. Two fixed graph calculations propose candidates. Their original combined list contains about one hundred fifteen distinct proteins. The ranker assigns numbers that put these candidates in order, and returns twenty. A missed member might never reach the shortlist, or it might be ranked below twentieth. A wider rule list keeps two hundred fifty-six candidates selected using the same rule-based evidence. The search budget is the number of candidate places.

Sources: P30

### Slide 6 — Keep the hidden answer out of the graph

The background graph is the information available beyond the supplied proteins. Our evidence policy specifies which of its records can be used. We remove the membership lists of held-out pathway groups before selecting candidates, scoring or fitting models. We keep protein interactions and other allowed evidence. Pathways sharing many members stay together, which prevents one list from revealing a nearly identical held-out list. Five-fold testing rotates which fifth of the training groups is excluded from fitting. Three seeds repeat training with different random choices. The separate development collection was used to assess earlier model choices; development means the model-building stage. One hundred twenty-five reserved pathways provide a later evaluation after the final procedure is chosen.

Sources: P26, Study

### Slide 7 — Two simple rules worth beating

The first rule is a weighted pathway vote. Suppose another allowed pathway contains A, B, G and H. Because A and B are supplied proteins, that pathway supports G and H as possible answers. The weight reflects the amount of overlap while accounting for pathway size. The second rule is a restarting graph walk. It spreads support along connections, repeatedly returning to each supplied protein, and adjusts for how many neighbors a candidate has. Each rule produces a score: a number used to order proteins. A small learned combiner mixes these scores in our strongest rules-only comparison. These are meaningful baselines because shared pathway membership and network proximity already provide useful information. A new model should improve on that informed starting point.

Sources: Code, P26

### Slide 8 — What does the graph network learn?

MOTIF is our baseline: a published graph neural network framework that learns recurring connection patterns. A graph neural network describes objects using lists of numbers and updates them by exchanging information along connections. We chose MOTIF because its computations can transfer between graphs with different objects and relationship types, and its code and pretrained parameters are available. We start from the authors' released motif_3g checkpoint, trained on three general knowledge graphs. We then adapt it by training its last two entity-processing layers and final scoring network on our pathway examples. Earlier parts stay fixed. The adapted network is simply MOTIF after this additional training. Its scorer produces a ranking number for each candidate. Repeating training examples adjusts the selected parameters to improve the ordering.

Sources: MOTIF, MOTIF_weights, P26

### Slide 9 — Graph learning contributes about six points

Here is the foundation result under the stricter evidence policy. Learned rules alone recover about thirty-nine percent of the hidden recorded members. MOTIF with the rules recovers about forty-five percent. The paired gain is six point zero three percentage points, with a ninety-five percent interval from five point two three to six point eight one. This supports a useful contribution from graph learning in our tested pipeline. MOTIF also exceeded the older ULTRA pipeline, but by less than one point. That smaller comparison does not establish that MOTIF is universally the better architecture: ULTRA used a recipe selected for MOTIF. The important result is that learned graph computations add value beyond an already informed rules-based comparator.

Sources: P26

### Slide 10 — Keep the route, not just its total score

A path is a chain of recorded connections from a supplied protein to a candidate. For example, A and X may connect through a shared function label. Another route might connect B to X through an interacting protein. A path-type summary is one numerical total describing the strength of routes with the same pattern. P27a uses eight patterns, fixed in the protocol: direct interaction, a shared interaction partner, shared function, shared pathway, and four short combinations of these. Each candidate has eight values for each of the five supplied proteins. This forty-value evidence table lets a small final scorer combine detailed support with the graph model and rule scores. Eight is a manageable pilot design choice, rather than a known optimal number.

Sources: P27a_code, P27a_plan

### Slide 11 — Detailed evidence adds about one point

We evaluate predictions using Recall at twenty: the fraction of hidden recorded members appearing among the first twenty candidates. P27a increased this average from forty-four point six five to forty-five point six eight percent: a gain of one point zero three percentage points. That corresponds to about one extra member recovered per hundred hidden members under our equal-pathway average. The final scorer was trained using out-of-fold predictions: scores produced for a pathway by a model that had not fitted that pathway's group. When candidates received other candidates' path evidence, the gain disappeared. This supports the usefulness of the correctly assigned evidence. Molecular interactions and shared functions supplied much of the gain, while keeping all eight types performed better than using molecular evidence alone.

Sources: P27a

### Slide 12 — Two ways to use path evidence

Architecture means how the model's processing parts are arranged. We tested two changes. P27b supplied path summaries before MOTIF's final graph layers, allowing that information to influence message passing. The comparison supplied the same evidence only at the end. Earlier entry did not improve recall under the matched training procedure. P29 represented shared database records in a separate small graph network. If routes from A and B both use the same interaction record, that shared dependence can be represented explicitly. The comparison used a similarly sized neural model receiving summary numbers. Their results were essentially level under the reduced training budget. These experiments identified an economical reference for the next study: the adapted graph network with P27a's final evidence scorer.

Sources: P27b, P29

### Slide 13 — Remove a cited record. Does the answer change?

Traceable evidence means we can name the recorded connections supporting a prediction. P28 asked whether those records affect the result. We selected prediction instances that detailed evidence had moved into the first twenty. After removing three named records and recomputing the scores, ninety-four percent left that group. Removing three comparable records on other supporting routes produced fourteen percent. The prediction therefore depends strongly on the named records in these selected cases. This makes the explanation testable and helps investigators see which information the model relies on. A separate biological study would assess whether the suggested protein truly participates in the process. The simplest record-selection method worked at least as well as the learned alternative. The graph shows percentages leaving the top twenty, not a gain in recall.

Sources: P28

### Slide 14 — Considering 256 candidates improves final recall

The rule list contains the proteins chosen for detailed ranking. P31 considered two hundred fifty-six instead of about one hundred fifteen, across four selections of starting proteins and three training seeds. The share of hidden members available rose from sixty-three point three five to seventy-two point nine two percent. Final recall rose from forty-five point six eight to forty-six point one four percent, a gain of zero point four six percentage points. The ninety-five percent interval runs from zero point two four to zero point seven one. Clean input also improved. P30’s larger gain came from one of these four draws; this broader estimate now guides our decisions. The wider list helps, but most of its additional recorded members still finish below the first twenty.

Sources: P31

### Slide 15 — The trained retrievers did not beat the rules

P30 also trained small models to select candidates. At the same list size, the tested learned selector included about fifty-eight percent of hidden members, compared with about sixty-three percent for the rules. Across four selections of starting proteins, the deficit was four point nine four percentage points. These selectors used small scoring networks rather than GNN message passing for retrieval. That distinction matters when planning the architectural next step. We retain the rule-based selector as the current reference. A graph retriever would need to choose a more useful set of proteins at the same list size, with an identical final ranker testing how many of the extra recorded members reach the first twenty.

Sources: P30

### Slide 16 — The wider list helps; refitting adds no clear gain

These three versions separate the two proposed changes. A uses the original list and reaches forty-five point six eight percent recall. B considers two hundred fifty-six candidates with the original scorer and reaches forty-six point one four. C uses the same longer list but refits the final scoring component; it reaches forty-six point one three. The paired difference between C and B is minus zero point zero one points, with an interval from minus zero point one five to plus zero point one three. This gives little reason to retain that additional fitting step under this recipe. We keep B as the reference. The graph network itself was not retrained in P31. The next experiment tests a new graph computation that can help choose the list, and separately asks whether its score helps order that list.

Sources: P31

### Slide 17 — Learning which proteins to consider

The next proposed architecture receives the five supplied proteins and passes signals through the permitted graph to score all eligible proteins. It adds a learned correction to the rule ordering, starting with a correction of zero so the first list reproduces the rules. During training it includes hidden recorded members beyond the old list. The main comparison changes candidate selection and keeps the existing final scorer. A second comparison keeps the rule-selected list fixed and asks whether the same learned graph score helps final ranking. A third tests both uses. A similarly sized model receiving summary numbers, without message passing, tests whether the graph computation earns its added cost. Success means recovering more recorded members in the final twenty answers, not merely increasing the number somewhere on the candidate list.

Sources: Proposed, P31, NBFNet

### Slide 18 — Recover members and trace supporting records

The published literature provides a foundation for our question. PrimeKG integrates biological evidence; TxGNN investigates treatment prediction; BioPathNet learns from biological paths; and ULTRA and MOTIF provide models for transferring learned graph computations. We use MOTIF as the baseline because it offers a published, adaptable framework with available trained parameters. Our contribution is the experimental approach: recover pathway members from partial input, compare methods using the same information, and identify the recorded connections that support predictions. The experiments tell us which additions help and where remaining errors occur. That evidence directs the proposed retrieval architecture toward a specific problem—choosing more useful candidates for the final ranking step.

Sources: PrimeKG, TxGNN, BioPathNet, ULTRA, MOTIF

### Slide 19 — Recover knowledge. Trace support. Test the next idea.

Our work is developing a way to reconstruct incomplete pathway knowledge and give investigators a traceable basis for prioritizing proteins. The experiments show a substantial contribution from graph learning, an incremental benefit from detailed path evidence, and a modest but consistent benefit from considering two hundred fifty-six candidates. They also provide useful decisions about which tested architectural components to retain. The next objective is to test a graph model for candidate selection and ranking against this stronger reference. Scientific interpretation remains essential: database coverage favors well-studied proteins, and a protein absent from a membership list may still be biologically relevant. We will disclose AI assistance, verify the analysis, and use the reserved pathways for the final fixed evaluation.

Sources: Study, P31

### Slide 20 — Two numbers that are easy to misread

Recall at twenty asks: of all the hidden recorded members, what fraction appeared among the first twenty predictions? If there are ten hidden members and six are returned, recall is sixty percent. This does not mean sixty percent of the twenty predictions are correct: that fraction would be six out of twenty, or thirty percent, if those are the only recorded members returned. An improvement of one percentage point is an absolute change, for example forty-five to forty-six percent. Our paired intervals compare the methods on the same pathways and resample groups of overlapping pathways. An interval containing zero leaves the direction uncertain; it does not establish equality. These exploratory intervals also do not remove the uncertainty introduced by repeated model selection.

Sources: Study

</details>

## Updating this guide

P31’s protocol, implementation and result tables were reviewed. Add P32 results only after the same checks. Preserve unsuccessful experiments and distinguish proposed architectures from completed results. No experiment code or original result files were changed for this presentation.
