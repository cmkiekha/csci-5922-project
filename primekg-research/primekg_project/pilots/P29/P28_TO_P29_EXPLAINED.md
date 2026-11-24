# From P28 to P29: what we learned, what we are testing, and what the words mean

> **Where this text comes from.** It is an edited and checked consolidation, prepared by Claude (Anthropic) on
> 21 and 22 November 2026 at Carol Kiekhaefer's request, of three texts written by an OpenAI assistant with
> OpenAI Codex assistance: its evaluation of P28 with the P29 proposal, its illustrated overview
> (`P28_REVIEW_AND_P29.html`), and its answers to Carol's follow-up questions. The originals are kept unedited
> in `review_sources/`. Section 9 lists what was changed and why. A statement marked **(checked)** was
> verified here against files in this repository or by running code on the real study data. Anything not so
> marked is the external reviewer's reasoning, which I agree with unless section 8 says otherwise.

## 1. In one page

**What P28 showed.** When our best system lifts a protein into its top 20 because of path evidence, that
prediction usually depends on a few database records. Deleting three such records lowered the protein's lead
over the top-20 cutoff by 1.07 units more than deleting three comparable records elsewhere on its paths
[1.02, 1.13]. One record was enough to move 82% of these proteins out of the top 20, against 13% for a
comparable record. **(checked)**

**What P28 did not show.** It did not improve prediction. It did not show that the records are wrong, that
depending on them is a fault, that they are enough on their own to explain the prediction, or that any
prediction is biologically correct.

**What P29 asks.** Several paths to a candidate often run through the same record. Our current evidence
scorer only sees totals of path weight. P29 trains a small graph neural network on a picture of the evidence
in which every record is an object of its own, so that the network can see which paths share which records.
The question is whether that improves pathway completion.

**Where P29 stands.** The first stage has been run on the real data. The shared-record network gained
+0.14 points of Recall@20 over our best system [−0.03, +0.31], which is not a demonstrated gain, and a plain
summary model of the same size did equally well. Training was a quarter of what the plan declared, so this is
not the last word. Details: `STAGE1_RESULTS.md`.

## 2. What P28 tells us

| Result | What it supports |
| --- | --- |
| Named minus matched deletion, three records: +1.07 [1.02, 1.13] | The named records matter more to these predictions than comparable records do. |
| One named record: 82.3% leave the top 20; one matched record: 12.5% | Strong sensitivity to **targeted** removal, for this selected population. |
| Records chosen by path weight alone do as well as records chosen with the trained scorer (difference −0.04 [−0.07, −0.01]) | The simpler way of choosing records is a reasonable one to carry forward. It is not shown to be better for every purpose. |
| The effect appears both when only the evidence table is recomputed and when everything is rescored | The dependence is a property of the predictor, not of a display step. |

Four points of reading, all from the external review and all accepted:

1. **Units.** The 1.07 is in units of the spread of a query's scores. It is not 1.07 percentage points of
   Recall@20. The measure also moves when competitors' scores move, so it is not a pure effect on the
   candidate.
2. **Who was studied.** 2,211 prediction instances: 745 pathways, three training seeds each where a
   promoted protein exists. They contain 1,547 distinct pathway-and-protein pairs and 1,115 distinct proteins,
   in 436 overlap groups. Their median rank was 17th and their median lead 0.18 units, so most sat close to
   the cutoff. **(checked against `P28/results/selected.csv`)** The comparison with matched records is
   persuasive because the matched records face the same closeness. The absolute rates (82%, 94%) should not
   be applied to confidently ranked proteins.
3. **Targeted removal is not a database error rate.** A record can be correct and highly informative, and a
   prediction that changes when it is removed is then behaving properly. My P28 note said that "one database
   error can create or remove" such a prediction. That goes beyond the evidence and is withdrawn (see the
   correction appended to `../P28/RESULTS_NOTE.md`). The supported wording is: *these evidence-promoted
   predictions often depend strongly on a small number of high-weight records.*
4. **Necessary under this test, not sufficient.** The check that kept only the named records broke most
   paths, because a path needs two or three records. A future test has to keep whole paths and has to say
   what happens to competitors.

## 3. The idea behind P29

Take two routes to a candidate protein X:

| Route | Connections |
| --- | --- |
| From supplied protein A | A, then H, then X |
| From supplied protein B | B, then H, then X |

Both routes use the record "H is connected to X". They are two routes, but they are not two separate pieces
of support. P27a's scorer adds up the weight of both and cannot tell this case from two routes that share
nothing.

P29 draws the evidence as a small graph for each candidate. Proteins, function terms and pathways are one
kind of node. **Each database record is also a node**, linked to the two things it connects. In the example,
"H is connected to X" appears once, with both routes attached to it. A graph neural network then passes
information along these links for six rounds and produces an adjustment to the candidate's score:

> new score = score from our current best system + learned adjustment from the evidence graph

- **What is trained:** every weight of the new network, 4,657 in all **(checked by running the code)**.
- **What is not trained:** MOTIF and the P27a scorer. Their weights stay exactly as they were ("frozen").
- **What kind of result it can give:** P29 is a *hybrid*. It adds to the existing predictor. It does not
  replace MOTIF, and a gain would not show that it could.
- **What the idea is not:** a rule that separate routes are better. A shared record may be very informative.
  The network has to learn whether the arrangement helps.

Making each fact a node is an existing idea. REIFM (Pradel, 2026, an arXiv preprint) turns every fact of a
knowledge graph into a node and shows that ordinary graph networks then transfer across graphs. P29 borrows
the representation for a different purpose. Its possible contribution is the adaptation to this task and the
controlled comparison, not the idea of fact nodes.

## 4. The five designs and what each comparison can show

| Design | What it is | What a difference from it would mean |
| --- | --- | --- |
| Frozen P27a | Our current best system. | The new part adds something. This is the primary comparison. |
| Summary model | A plain network of the same size (4,591 weights **(checked)**), given 30 summary numbers about the same evidence, including how concentrated the weight is on single records. | The gain is not just extra capacity or obvious statistics. |
| Shared-record network | The proposal. | |
| Same network, separate copies | Identical network and paths, but each path gets its own copy of the records and intermediate nodes. | Letting paths meet at shared nodes is what helps. |
| Same network, exchanged evidence | Each candidate is given another candidate's evidence graph. | The gain needs each candidate's own evidence. |

**A point the reader should know (mine).** The comparison with separate copies is narrower than it sounds.
In both versions every node carries one number: the share of path weight that passes through it. So the
separate-copies network already knows how heavily each record is shared. The two differ only in whether
messages can meet at a shared node. If they tie, that would not show that sharing is unimportant. It would
show that merging the nodes adds nothing beyond that number.

**Limits built into the design.** The network sees at most four complete paths for each supplied protein and
path type: the two heaviest and two more chosen by a fixed rule that does not look at answers. On real
queries that is an average of 66 paths per candidate out of 1,102, and they carry 85% of the total path
weight **(checked over all 11,936 prepared queries; a 20-query sample had given 91%)**. Each candidate has its own graph, so the network cannot compare candidates.

## 5. What has been run, and what has not

| Step | What it means | Status |
| --- | --- | --- |
| Software checks | Does the code compute correctly on small made-up cases where the answer is known? | 20 of 20 pass, rerun here **(checked)** |
| Real-data adapter | Convert the study's prepared questions and saved model outputs into the form the new network needs. | Run here on the real files. The rebuilt reference matches P27a's committed hit counts on every exported query **(checked)** |
| Twenty-query timing check | Measure the cost on real questions before committing to the full run. | Run here: 0.32 s per query per training step |
| Amendment | Adjust the plan to what this machine can run, before any accuracy is seen. | `AMENDMENT_1.md`, committed before any fit |
| Stage 1 fits | Primary comparison and the summary control, five folds, three seeds. | Run. Shared-record network minus best system: +0.14 [−0.03, +0.31]. Screen not passed at the reduced budget (`STAGE1_RESULTS.md`) |
| Stage 2 fits | The two structure controls. | Not run. Needed only to attribute a gain to shared structure, and stage 1 showed no gain to attribute. |
| Reserved-pathway confirmation | The final examination on 125 untouched pathways. | Deliberately not done. |

The external review could not run the real-data steps because the prepared files exist only in the workspace
that produced P28. That was a practical obstacle, as the reviewer said, and it is now removed.

## 6. Words used

| Word | Meaning here |
| --- | --- |
| **Record** | One statement in the database: two proteins interact, a protein has a function, a protein belongs to a pathway. |
| **Path** | A chain of two or three records that joins a supplied protein to a candidate. |
| **Recall@20** | Of a pathway's hidden recorded members, the share that appear in the model's first 20 predictions. |
| **Lead** | A candidate's score minus the score it must beat to be in the top 20. Used in P28 only. |
| **Cache** | Saved intermediate work, such as a question's permitted graph and candidate list, so it is not rebuilt each time. |
| **Strict cache** | A cache prepared under the corrected rule of P26: every membership record of the held-out pathways is deleted before anything is computed. Using an older cache could bring back the shortcut that P26 removed. |
| **Checkpoint** | A file holding the numerical weights a model learned. It is not the code that describes the model. |
| **Frozen** | Weights that are loaded from a checkpoint and never changed. "The frozen scorer used in P28" is the P27a scorer; P28 trained nothing. |
| **Fold** | One of five groups of training pathways. Each group takes a turn being held out while models learn from the other four. Pathways that overlap heavily are kept in the same fold. |
| **Seed** | A number that fixes the random choices of a training run (starting weights, order of examples). We use 11, 17 and 31. The numbers mean nothing in themselves. |
| **Fit** | One complete training run of one model. Five folds times three seeds is 15 fits per design. |
| **Pass** | One trip through all the training questions. |
| **Optimiser step** | One adjustment of the weights. Several questions can be averaged into one step. |
| **Control** | A comparison model that differs from the proposal in one respect, so that a difference can be attributed to that respect. |
| **Capacity-matched** | Having about the same number of trainable weights. |
| **Hybrid architecture** | A new trainable part added to an existing predictor, as opposed to a replacement for it. |
| **System** | The whole prediction procedure: which records it may use, how candidates are chosen, which networks process the evidence, how they are trained, and how scores become a ranked list. Not a computer and not a clinical tool. |
| **Reserved pathways** | 125 pathways whose answers have never been used to choose or tune anything. They are scored once, at the end, to confirm or fail to confirm what the development experiments suggest. |
| **Bounded comparison** | A focused experiment: a small set of designs fixed in advance, the same data for all, and a limit on computation. |

Folds and seeds answer different questions. Folds ask whether a method works on pathways it has not learned
from. Seeds ask whether a result survives a different random start. The 15 fits of one design are not 15
independent studies: the same pathways appear in all of them. Results are averaged within a pathway first,
and uncertainty is computed by resampling groups of overlapping pathways.

## 7. Other architectural directions

| Direction | What changes | Status |
| --- | --- | --- |
| P29, explicit-record network | How evidence is represented and processed. | Stage 1 run: no demonstrated gain (section 5). |
| Flock | Learns from sequences of random walks on the graph instead of message passing. A published model (Kim et al., ICLR 2026) with released code. | Not implemented here. P29's separate-copies control is **not** Flock. Adapting it is a project of its own. |
| JEPA-style training | A training objective: predict the representation of a hidden part of the graph from the visible part (Graph-JEPA, Skenderi et al.). | Proposed as a separate experiment on a fixed encoder, so that a change of objective is not confused with a change of architecture. |

Robustness training (teaching the model to cope with deleted records) is also kept separate. P28 does not
imply that the model should learn to ignore influential records.

## 8. Where I differ from the external review

1. **"Our earlier studies established…"** in the suggested mentor paragraphs is stronger than the evidence.
   Everything so far is development evidence on the 746 training pathways. I would write "on our development
   data, graph learning helps and explicit evidence adds a further point".
2. **The declared amount of training was never costed.** The plan's 60 fits need roughly 47 to 150 core-hours
   on the machine that holds the data. This is why the run is staged (`AMENDMENT_1.md`). The review's design
   is sound; its budget was not checked against a real query.
3. **The separate-copies comparison is narrow** (section 4). The review calls it the key architectural
   control. It is the cleanest one, but a tie would say less than the review suggests.
4. **An open-ended series of architecture experiments has a cost.** Every experiment is judged on the same
   746 pathways. Each further look makes it a little more likely that an apparent gain is an accident of
   those pathways. I would fix, now, how many more development experiments precede the reserved-pathway
   confirmation, and settle the interval's calibration first, which is still open from P26.
5. **Order of the other directions.** I agree that Flock and a JEPA objective need not wait for P29 to
   succeed. I would not start either before deciding what P29's stage 1 means (item 6).
6. **After stage 1.** Three different attempts to get more from the same path evidence (P27b, the summary
   model, the shared-record network) have each stayed within about 0.15 points of the simple P27a scorer. I
   read that as a sign that rescoring a fixed candidate list with these path counts is close to exhausted.
   Only 63% of hidden members are on the candidate lists at all, which caps any rescoring method at 57.5%.
   The larger unexplored quantity is which proteins reach the list, and a learned retriever would be an
   architectural question in its own right.

## 9. What was changed relative to the originals

| Change | Why |
| --- | --- |
| "Established" replaced by "development evidence" wherever it described our results | Nothing has been confirmed on the reserved pathways. |
| "Frozen P28 scorer" replaced by "the P27a scorer saved by P28" | P28 trained nothing. The reviewer corrected this in its second message. |
| "Shared versus independent paths" replaced by "shared records versus separate copies" | Separate records are not independent experiments. The reviewer's own correction, applied throughout. |
| Status of the real-data steps updated | They have now been run here. |
| Figures for parameter counts, kept paths, weight retained and timing added | Measured here on real queries. |
| The caveat on the separate-copies control added | From reading the code: both versions carry the same per-node weight share. |
| The cost of the declared plan and the staging added | From the timing gate. |
| The three texts merged, with the glossary moved to one table | The second message repeated and refined the first. |
| Citations checked | REIFM (arXiv 2609.11347) and Flock (ICLR 2026, arXiv 2510.01510) were confirmed by search on 21 November 2026. HYPER and Graph-JEPA are cited as the reviewer gave them and were not re-read. |
| My own P28 wording about database errors withdrawn | The reviewer is right that targeted removal does not estimate sensitivity to errors. |

## 10. References

- Pradel C. *Reification as a Transferable Vocabulary: Zero-Shot Link Prediction with Vanilla GNNs.*
  arXiv:2609.11347 (2026). Preprint.
- Kim J, Huang X, Olejniczak K, Min K, Bronstein M, Hong S, Ceylan İİ. *Flock: A Knowledge Graph Foundation
  Model via Learning on Random Walks.* ICLR 2026. arXiv:2510.01510.
- Huang X, Galkin M, Bronstein MM, Ceylan İİ. *HYPER: A Foundation Model for Inductive Link Prediction with
  Knowledge Hypergraphs.* ICLR 2026. As cited by the reviewer.
- Skenderi G, et al. *Graph-level Representation Learning with Joint-Embedding Predictive Architectures.*
  arXiv:2309.16014. As cited by the reviewer.
- Amara K, et al. *GraphFramEx.* Learning on Graphs Conference 2022, PMLR 198.

AI disclosure: the external review, the P29 plan and the P29 model code were prepared with OpenAI Codex
assistance. This document, amendment 1 and the stage scripts were prepared by Claude (Anthropic). Neither is
independent validation; a human investigator should inspect the plan, the code and the outputs.
