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
| Move equations, path formula, optimiser detail and the path dictionary to an appendix | Taken | Appendices B and C. The pairwise loss and the scorer equation stay in the main text |
| Table 1 as nested additions with a candidate-count column; MOTIF alone as a side row; reference points in the table | Taken | Table 1 |
| Evidence table reduced to real against scrambled and kinds against one merged count; "none" defined; no negative zero | Taken | Table 2; full controls in Table 6 |
| Training-length, input-reliability and negative-result tables out of the main text | Taken | Appendix D |
| Do not assign the whole 2.5-point residual to the missing fifth input | Taken | Section 4.3 |
| Contrast figure: uniform markers, no "only when" or "single positive change", note the off-scale 6.03 | Taken | Figure 3 |
| Architecture figure in three labelled stages with the training role and weight count of each part | Taken | Figure 2, redrawn |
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
  colour, drawn from PrimeKG's published list of 30 relation types: all 16 pairs of different kinds are drawn, and
  links within one kind are drawn only for proteins. (b) One query. (c) The answer and its score.
  Colours keep one meaning in every panel: blue protein, teal molecular function, purple pathway, amber hidden members,
  grey not used. The schema is redrawn, not copied from a published figure.
- **Figure 2** is reorganised by origin, following the architecture schematic in the mentor's design document
  (`primekg-pathway-completion/docs/Design.pdf`, page 2): a grey rail for what is reused unchanged and a blue panel for what
  was built here, with the graph network drawn as a split box. It is updated to the retained system (256 candidates, path
  evidence, evidence scorer, cited records) and carries the three measured gains from Table 1.
- First author's e-mail address changed to `ucdenver.edu`.
- Three sentences shortened to keep the main text at nine pages.
