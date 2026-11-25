# Manuscript revision of 24 November 2026

**What this is.** An external editorial review of the first manuscript draft was received on 24 November 2026
(`review_sources/`). This note records what was checked, which recommendations were taken, which were changed,
and which were declined, with the reason for each. The revised paper is `neurips/main.tex`.

**Result.** The main text is nine pages (it was thirteen with references starting on page 12). References and
five appendices follow. No number in the paper changed except where the review found an error.

## Accuracy checks

| Claim in the review | Check | Outcome |
|---|---|---|
| The abstract attributed 82% against 13% to deleting one record on the heaviest path; the record gives 82.3% against 12.5% for the one-record *cited* selector | `pilots/P28/RESULTS_NOTE.md` | Correct. The error was in the abstract written for draft v1. Replaced by the prespecified three-record result, 94.0% against 13.8% |
| Core means 38.63, 44.65, 45.68, 46.14; gain of 6.03 [5.23, 6.81] | Recomputed by `make_tables.py` from the recorded rows and `P26/results_strict/contrasts.csv` | Correct |
| 325 of 746 pathways have more than 20 hidden members; ceiling 79.35% | Recorded in `CURRENT_FINDINGS.md` | Correct |
| P34b, P35, P37, P38, P39, P40 and P41 estimates | P34b's result files and each external pilot's `results_check/` | Agree with the recomputed values |
| `A_q` denotes both the five sampled members and the permitted pathways in Eq. 2 | `main.tex` | Correct; the second is now `B_q` |
| "One additional recovered member per 100 hidden members" misdescribes a pathway-macro measure | Definition of the measure | Correct; reworded |
| Deletion test ran on the earlier system with about 115 candidates | `pilots/P28/RESULTS_NOTE.md` | Correct; now stated in Section 3.8 |
| Graph-JEPA and DIAMOnD citations | Graph-JEPA checked against its published record (TMLR, 2025); DIAMOnD cited from the 2015 PLoS Computational Biology article | Both added to `refs.bib` |
| "Direct individual ranking" on 136 pathways (44.88%, 45.48%, 46.16%; fixed minus established -1.28) | An index to the run was received on 24 November; its result files were not. The 46.16 and 45.48 levels equal two arms already recomputed for P40 | **Fixed-target arm not verifiable.** Not used |
| P36 propagation audit, +3.65 points under perfect correction | The same index describes P36 as an opportunity calculation with no fitted model; the notebook was not received | **Not verifiable.** Not used |
| Course facts (15% deliverable due 4 December, learning objectives, no page cap) | Syllabus not available here | Not checked; taken as reported |

## Recommendations

| Recommendation | Decision | Reason |
|---|---|---|
| New title naming proteins and the incorrect input | Taken | Identifies the task |
| Replacement abstract | Declined, with the one correction above | The review predates P39b; the existing abstract reports it and stays within the record |
| Replace the provenance table in the introduction with sentences; move the table to an appendix | Taken | Appendix A |
| State that evaluation is against recorded membership | Taken | Introduction, third limit |
| Related work in two paragraphs with DIAMOnD and Graph-JEPA | Taken | Section 2 |
| Rename the permitted-pathway set in Eq. 2 | Taken | |
| Move equations, path formula, optimizer detail and the path dictionary to an appendix | Taken | Appendices B and C. The pairwise loss and the scorer equation stay in the main text |
| Table 1 as nested additions with a candidate-count column; MOTIF alone as a side row; reference points in the table | Taken | Table 1 |
| Evidence table reduced to real against scrambled and kinds against one merged count; "none" defined; no negative zero | Taken | Table 2; full controls in Table 6 |
| Training-length, input-reliability and negative-result tables out of the main text | Taken | Appendix D |
| Do not assign the whole 2.5-point residual to the missing fifth input | Taken | Section 4.3 |
| Contrast figure: uniform markers, no "only when" or "single positive change", note the off-scale 6.03 | Taken | Figure 3 |
| Architecture figure in three labeled stages with the training role and weight count of each part | Taken | Figure 2, redrawn |
| Merge the task figure into the architecture figure | Declined | The task figure was already redrawn and carries the one idea a reader needs first; the substitute is now stated to be hidden from the system |
| Replace the deletion schematic with measured rates | Changed | The schematic moved to Appendix B; the measured rates are in the abstract and Section 4 |
| Two-panel Results figure with a fixed-target panel | Declined | Rejected by the author; its second panel rests on the unverifiable 136-pathway run |
| Direct-ranking table and the conclusion drawn from it | Declined | Same unverifiable run |
| Single-fold pilots in an appendix with their own comparators | Taken | Appendix E, Table 10, from the recomputed contrasts |
| P39 reported as +0.86 with feedback adding +0.18 | Changed | Superseded by P39b on five folds with trained controls: +0.36 [0.16, 0.58]; Section 4.2 and Table 3 |
| Nominal intervals, reuse of the cohort, intervals conditional on fitted models | Taken | Section 5; the CAL1 coverage result is now in Section 3.7 |
| Remove unfinished instructions from the AI-use statement; state the roles actually performed | Taken | The sentence "No new model fits were performed" was removed because P39b was run after it was written |
| Source snapshot should cover the later experiments | Taken | Revision `dce547a90baa`, the merge of all 19 pull requests |
| Anonymous submission mode, checklist | Not applicable | The course paper is not anonymized; the checklist file is included and can be appended |
| Complete results register as an appendix | Declined | The register is in the repository (`docs/Experiment_Register.csv`); ten tables already cover every result the paper uses |

## Changes made beyond the review

- Three authors and their affiliations, from the first and last slides of the October presentation.
- The backbone comparison is now reported with its number (MOTIF against ULTRA under the same recipe, +0.77 [0.50, 1.04]).
- Section 6 opens with a statement that every table and the contrast figure are generated from result files.
- Appendix floats are pinned beside their text (`float` package).

## Open items for the authors

1. Confirm the three affiliations and e-mail addresses.
2. Name the mentor and any funding in the acknowledgments; decide whether the mentor is an author.
3. Add AI model names and versions to the AI-use statement.
4. Supply the 136-pathway direct-ranking run and the P36 audit if they should be reported.

## Second round, 24 November 2026: Figures 1 and 2

Requested by the first author after reading the nine-page version.

- **Figure 1** is now three panels. (a) PrimeKG's ten kinds of node with the three kinds of node and link used here in
  color, drawn from PrimeKG's published list of 30 relation types: all 16 pairs of different kinds are drawn, and
  links within one kind are drawn only for proteins. (b) One query. (c) The answer and its score.
  Colors keep one meaning in every panel: blue protein, teal molecular function, purple pathway, amber hidden members,
  gray not used. The schema is redrawn, not copied from a published figure.
- **Figure 2** is reorganised by origin, following the architecture schematic in the mentor's design document
  (`primekg-pathway-completion/docs/Design.pdf`, page 2): a gray rail for what is reused unchanged and a blue panel for what
  was built here, with the graph network drawn as a split box. It is updated to the retained system (256 candidates, path
  evidence, evidence scorer, cited records) and carries the three measured gains from Table 1.
- First author's e-mail address changed to `ucdenver.edu`.
- Three sentences shortened to keep the main text at nine pages.

## Third round, 24 November 2026: state of the art, new references, figure proposals

Requested by the first author, who noted that the course instructor expects every project to name the state of the
art. A second set of external suggestions was received the same day (`review_sources/2026-11-24_external_*`).

### State of the art, as now stated in Section 2

| Line of work | Strongest published results | In this paper |
|---|---|---|
| Expanding a protein set on an interaction network | Network propagation (Cowen et al., 2017); DIAMOnD (2015) | The graph-walk rule is of this family and is the non-neural baseline |
| Link prediction on biomedical knowledge graphs | BioPathNet (Hu et al., Nature Biomedical Engineering, 2026), built on neural Bellman-Ford networks | Cited; not run |
| Transfer to graphs unseen in training | Knowledge-graph foundation models: ULTRA (ICLR 2024), MOTIF (ICML 2025), TRIX (LoG, PMLR 269, 2025) | MOTIF adapted; ULTRA compared under one recipe (+0.77 [0.50, 1.04]); TRIX not run |
| This task: completing a pathway from five proteins, one wrong | No published benchmark was found | First reported numbers; reserved pathways unread |

Section 5 now lists the models that were not run as a limitation.

### References suggested and what was done

| Suggested reference | Check | Decision |
|---|---|---|
| BioPathNet | Published as "Enhancing link prediction in biomedical knowledge graphs with BioPathNet", Nature Biomedical Engineering, DOI 10.1038/s41551-025-01598-z; the publisher's release of January 2026 cites it as Hu et al., 2026. Volume and pages not found | Added to Section 2; author order and pages 1-23 now follow the record the first author supplied on 24 November |
| Leakage benchmark for biomedical link prediction | Verified as Brière, Stosskopf, Loire and Baudot, bioRxiv 2025, DOI 10.1101/2025.01.23.634511. The suggestion cites a 2026 Bioinformatics version; the journal page could not be opened from here | Added to Section 3.3. Now cited as Bioinformatics 42(8):btag608, 2026, from the record the first author supplied on 24 November |
| PINNACLE | Li et al., Nature Methods 21:1546-1557, 2024 | Added to Section 5 (context-specific limitation) |
| Reactome graph network study | Burkhart et al., Patterns 4(7):100758, 2023 | Added to Section 4.2 as precedent for a random-network control |
| Huttlin et al., Cell 2021 | Offered as a visual precedent only | Not cited |

Also added on our own check: TRIX and the network-propagation review.

### Figure proposals

| Proposal | Decision | Reason |
|---|---|---|
| Figure 1: draw all five supplied proteins alike, so the figure does not show which is the substitute | Changed | The figure must still show the substitute and the hidden members, or Recall@20 has nothing to refer to. The substitute is now filled like the other four and marked only by a dashed ring, with the note that the system is not told |
| Figure 1: second panel "evidence for one candidate" in place of the query and answer | Declined for Figure 1, used in Figure 4 | It explains the path evidence, not the task. The same idea, one candidate with its supporting paths, is the basis of the new Figure 4 |
| Figure 2: gray for adopted, a third color for fine-tuned, blue for project work | Already in v4 as a split box; no third color | Two colors and a split box carry the same three categories with one fewer legend entry |
| Figure 2: a row for the two architectural questions tested | Taken | "Tested inside a network": a separate signal per input +0.13, candidate messages +0.36, marked as not part of the retained system |
| Figure 4: the same candidate twice, cited deletion against matched deletion, with 94% and 14% | Taken | Redrawn as two arms with the measured bars; the caption gives the paired difference of 80.2 points [77.6, 82.4] from `pilots/P28/RESULTS_NOTE.md` |
| Add the 136-pathway direct comparison (44.88% against 46.16%) | Still declined | The result files have still not been received; see the first table |

### Other changes

- Omar Alsayed is named in the acknowledgments and in the Figure 2 caption.
- Backbone hashes, relation-type detail and one planned-evaluation sentence moved to Appendix C to hold the main text at nine pages.
- `TALK_NOTES.md` holds the state-of-the-art statement and a spoken script on the choice of MOTIF.

### Not verified

- MOTIF's 40,000 pretraining steps (Section 3.5) come from the first draft; ULTRA's 800,000 were confirmed from its repository.

## Fourth round, 24 November 2026: abstract and Introduction for a broad readership

Requested by the first author: open both sections with the place of knowledge graphs in precision medicine and drug
repurposing, make every term understandable to a reader outside the field, avoid a ledger of fractions of a point in
the abstract, and end each section with a statement of what the result means.

### Abstract

Rewritten over five exchanges and approved by the first author. It integrates her offered version
(`review_sources/2026-11-24_offered_abstract.md`): the two sources of uncertainty are hers almost word for word.

| Phrase in the abstract | Recorded value it stands for |
|---|---|
| "nearly half of the concealed members... out of almost 11,000 candidates" | 46.14% with one wrong input; 10,843 eligible proteins |
| "recovery is less than a tenth higher" when all five belong | 49.75% against 46.14%, a relative difference of 7.8% |
| "about four fifths of the improvement over the two simple measures" | 6.03 of 7.51 points (38.63% to 46.14%) |
| "the chains of links for most of the remainder" | 1.03 of the remaining 1.49 points; the longer candidate list supplies 0.46 |
| "their benefit disappeared" | Scrambled-evidence control, -0.01 [-0.09, +0.07] |
| "94% of the time... only 14%" | P28, three cited records against three matched records |

Two statements are left to the body of the paper: the two changes inside a network, and the 125 reserved pathways.
The abstract is 374 words.

### Introduction

Rebuilt from the offered Introduction (`review_sources/2026-11-24_offered_introduction.md`).

| In the offered text | Assessment | In the paper |
|---|---|---|
| Opening through drug repurposing to "one link in the chain of evidence" | Kept; it gives the paper its frame | First paragraph |
| "A second uncertainty" introduced without a first | Unclear | Both uncertainties named together in the second paragraph |
| The candidate with two recorded reasons | Kept and made concrete | Second paragraph, leading to the two questions asked |
| Task paragraph | Accurate against Sections 3.2 and 3.3; shortened, since Figure 1 carries the detail | Third paragraph |
| No description of the system or of the state of the art | Gap | Fourth paragraph: three parts, MOTIF placed among foundation models, ULTRA comparison |
| Four contributions with their numbers | Every number agrees with the record. Figure numbers did not match the manuscript | Four findings, each led by a plain statement; references by label |
| Messages reported as +0.31 over the same network with messages disabled | Correct, and a better matched comparison than +0.36 over the retained system | Adopted in the third finding |
| No statement of limits | Gap | Three limits, before the closing |
| Closing paragraph on what an explanation predicts | A rationale for the deletion test, not a conclusion | Replaced by a closing statement of what the findings mean for drug repurposing and precision medicine |

### Holding the main text at nine pages

The abstract and Introduction grew by about eighteen lines. To absorb them, protocol detail moved to Appendix C
("Protocol details"), the deletion-test population moved to Appendix B, and three closing paragraphs
(interpretation, reproducibility, conclusion) were shortened. No statement was removed from the paper.

## Fifth round, 24 November 2026: the mentor's change list

Source: `review_sources/2026-11-24_mentor_change_list.md` (Omar Alsayed, relayed by the first author). Each point
was checked against the code, the checkpoint and the result files before the text was changed.

| Request | Finding | In the paper |
|---|---|---|
| The abstract should say what kind of model makes the selection | The final ranking is made by a 457-weight neural ranking network; the earlier abstract named three "sources" and no selector | Abstract and Introduction describe three steps: two measures narrow 10,843 proteins to 256, fine-tuned MOTIF scores them, a small neural ranking network makes the final selection |
| State the metric in the abstract | Recall@20 was not named there | Defined in the abstract, with 46.1% and 49.8% |
| Keep the pool of candidates; state the selection space as a percentage | 20 of 10,843 is 0.18% | Abstract, closing paragraph of the Introduction, Conclusion |
| Say that a part is retained only if it improves the score | The rule was implicit | "kept the part only if it raised Recall@20 with a 95% interval that excluded zero" |
| "Fixed" should be "learned" | Correct for the baseline and the final ranking. The two rule formulas have no trained parameters, but `pathway_completion/fusion.py` combines their scores with a trained 16-unit network, and the final ranking network learns their weights | "Fixed rules" replaced by "rules with no trained parameters"; the rules-only baseline is called a learned combination throughout (text, Table 1, Figure 2) |
| Third finding disagrees with Figure 2 (0.13 against 0.36) | The figure shows both numbers; the text gave +0.31 for messages (against the same network with messages off) where the figure gave +0.36 (against the frozen system) | Text, figure and caption now give +0.13 (separate against merged signals) and +0.36 (messages against the frozen system) and name each comparator |
| Training is on a separate residual network, not inside the network | Confirmed in P34b and P39b: MOTIF and the ranking network stay frozen; a separate small graph network is trained from scratch and its output is added as a correction | Sections 4.1 and 4.2 retitled and reworded; third finding; Figure 2 row "Residual networks on top"; Table 3 and Table 7 captions |
| 50,049 trainable weights may be wrong | The count is correct; the description of the relation projection was wrong. Read from `upstream/ckpts/motif_3g.pth`: each fine-tuned layer holds 8,256 + 128 + 8,320 = 16,704 weights and the head 16,641, so 2 x 16,704 + 16,641 = 50,049. The projection is Linear, ReLU, Linear, as the mentor derived | Appendix C: the projection is a two-layer network, and a paragraph gives the count |
| American spelling throughout | British forms found in the text, figures, tables and generator | Corrected; color names in the figure sources renamed; serial commas made consistent |
| Section 3.5 repeats a pointer to Appendix C | Redundant | Removed; one pointer remains, to the layer equations and the weight count |
| Will readers understand the identifiers in Section 3.5? | No: `motif_3g`, FB15k-237, WN18RR and CoDEx-Medium were unexplained | The three pretraining graphs are described by their sources; the file names moved to Appendix C with the meaning of the suffix |
| Explain that a checkpoint is trained further | "Adapted" did not say this | Introduction and Section 3.5 define checkpoint and fine-tuning in one sentence each; Figure 2 caption |
| All results from one experiment, under one identifier in the results directory | Table 1 mixed values from the recorded rows with contrasts from three pilots' files | Table 1, the three gains in Figure 2 and two rows of Figure 3 are computed from `results/recorded/crossval_strict_rows.csv.gz`. `primekg-pathway-completion/results/paper/PC-STRICT-V1/` records every reported number with its source file, row and hash; `check_paper_numbers.py` checks the manuscript against it |
| Figure 3 uses different fonts and colors | Generated by pgfplots in the serif font with its own palette | Generated in the shared sans-serif font and palette |
| Darker gray in Figure 2 | The gray rail and the pale blue boxes were close in lightness | Gray darkened in the shared style file, which also serves Figures 1 and 4 |

### Consequences of computing Table 1 from one file

Two interval ends changed in the second decimal place, because the bootstrap draws differ from those in P31's own
file: the longer list gains 0.46 [0.23, 0.70] with one input wrong (previously [0.24, 0.71]) and 0.57 [0.26, 0.92] with none
(previously [0.26, 0.94]). No estimate changed.

### What is not one run

Stated in Appendix C and in the bundle's README. The path-evidence controls (P27a, P27b), input reliability (P33) and
the residual network with separate signals (P34b) add arms to the recorded system under the same protocol and
confirm that they reproduce it. Three results lie outside it: candidate messages (P39b, reference seed 11, whose
baseline equals the seed-11 mean of the recorded rows), the deletion test (P28, earlier candidate list) and the
single-fold pilots of Appendix E.

### Other changes in this round

- Section 6 (reproducibility, ethics, AI use) removed as a section. Its reproducibility content was already in
  Appendix C; the statement of intended use is the last paragraph of Section 5; the statement on AI tools is in
  the acknowledgments and disclosure block, which does not count toward the nine pages.
- Two displayed equations (pathway overlap, the ranking network's score) are now inline, and the symbols of the
  second are defined.
- "Genuine" inputs are called "no input wrong"; table headers follow.
- Three results stated only in the text are now in the record: candidate coverage of the two lists and the gap left
  after the wrong input is identified.
- MOTIF's 40,000 pretraining steps, previously unverified, were confirmed in Table 16 of the MOTIF paper.

### The first author's closing paragraph (version 9)

Her Overleaf copy was compared word by word with version 7. It differs in two places: "optimiser" corrected to
"optimizer", and a rewritten closing paragraph of the Introduction
(`review_sources/2026-11-24_first_author_closing_paragraph.md`). Version 9 adopts her paragraph with three changes.

| In her paragraph | Assessment | In the paper |
|---|---|---|
| "because of three recorded links, deleting three comparable links does so only 14% of the time" | A clause is missing: "does so" has nothing to refer to, and the 94% result is absent | "deleting those links removes the protein 94% of the time; deleting three comparable links does so only 14% of the time" (P28, three cited against three matched records) |
| "says a protein belongs in a pathway" | The test covers proteins that entered the top twenty because of their links | "ranks a protein in its top twenty" |
| "twenty out of 11,000 candidates" | The mentor asked for the selection space as a percentage | "twenty of 10,843 candidates (0.18% of the selection space)" |

Her sentence "The records it cites are the ones its answers depend on" is kept word for word. The comparison with
random selection ("about 250 times") left the Introduction with version 8's paragraph; the abstract and Table 1
still state the chance level.

### Still open

- A rerun of the candidate-message experiment on all three reference seeds needs a declared plan and about
  four to five hours of computation.
