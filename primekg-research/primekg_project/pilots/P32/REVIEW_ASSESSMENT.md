# Assessment of the external P32 review and protocol

Reviewed by Claude (Anthropic), 22 November 2026. The review was written with OpenAI/ChatGPT assistance and is
stored unedited in `review_sources/` (the protocol, the covering message and the Recall@20 figure). This file
records what was checked against the repository, what is accepted, and what is qualified. P32 itself is not
planned or run here; its plan will be a separate file committed before any P32 code.

## Statements checked against committed tables

| Statement in the review | Check | Result |
| --- | --- | --- |
| 325 of 746 training pathways have more than 20 hidden members | Pathway sizes in the package's data | Confirmed (325 have more than 25 members). |
| Metric cap 79.35%; list ceiling 63.68%; current system 46.14% | P31 results, package strict run | Confirmed. |
| Random selection of 20 from 10,843 gives 0.184% | Arithmetic | Confirmed. |
| Wider list: 77,139 kept, 4,204 lost, 2,324 + 2,562 gained, net 682 | `P31/results/identity_audit_all_draws.json` | Confirmed. |
| 21.4% of newly listed proteins in the top 20 are recorded members; 9.85% of newly listed members reach the top 20 | Same file | Confirmed; the review is right that these are two different rates. |
| No interval method met CAL1's full rule; path-evidence lower-end miss 3.15% | `CAL1/results/calibration.csv` | Confirmed. |
| CAL1 used 1,000 inner draws; production intervals use 5,000 | `CAL1/calibrate_intervals.py`, package config | Confirmed. |

## Accepted

1. **Begin P32 as the next architectural experiment.** Agreed. The reference system is now reproducible, and
   neither P27b, P29 nor P30 improved on it by adjusting the existing scorer.
2. **Name the architectural hypothesis: keep the source of each signal during propagation, and compare with a
   matched network that merges the five sources at the start.** Agreed, and it sharpens the design in
   Design.pdf section 11, which had no merged-source arm. Two earlier results bear on it and should be cited
   in the plan: path evidence kept by supplied protein beat summed evidence by +0.26 points [+0.11, +0.42]
   (P27a); and the five-view MOTIF design of P11 to P15 against merged inputs gave +0.41 to +0.56 with
   intervals that included zero, on 134 development pathways before the strict rule. Both point the same way;
   neither settles it.
3. **A matched refit control run alongside P32,** because P31's refit (−0.01) used a scorer with a different
   input size from the one P32 will fit.
4. **Report computation separately from weight counts.** Five source channels cost roughly five times the
   work of a merged network of the same size. The timing probe (1.05 to 3.25 s per step, merged, two CPU
   cores) therefore understates the source-preserving arm.
5. **A protocol identifier in P32 cache names,** so that changed settings cannot reuse old fits.
6. **CAL2:** repeat the calibration with the production calculation (5,000 inner draws, interpolated
   quantiles) for a 94-group design, and fix one primary interval procedure before P32's outer folds are read.
   This would replace CAL1's proposal to report at nominal 98% while deciding at nominal 95%; the review's
   objection (a success claim beside an interval that contains zero) is correct. Carol Kiekhaefer's decision.
7. **CAL1 wording.** The note's sentence about "a symmetric interval" is wrong as written: percentile
   intervals need not be symmetric, and unequal tail errors do not identify the cause. To be corrected in the
   CAL1 note.
8. **Recall@20 explanation and figure.** Correct and suitable for the opening of the presentation.

## Qualified

1. **"Development result."** The review calls 46.14% an "achieved development result" and says "all quoted
   gains are development results". In this project "development" names the 134 development pathways. The
   46.14% is cross-fitted on the 746 training pathways under the strict rule; the current system has not been
   scored on development pathways. The review's meaning (not a confirmation result) is right; the label is not
   ours.
2. **Prototype size.** A three-round, 64-unit network is proposed as a timing candidate. Three rounds match
   the path lengths P27a counts, which is a good reason. The size has to be set by the timing gate on the
   machine that will train it, with the inner-validation rule already in Design.pdf section 11.
3. **Order of work.** The review does not consider input reliability. P33 tested it on the frozen system
   the same evening (`../P33/RESULTS_NOTE.md`) and it is not adopted. Two of its results bear on P32. Perfect
   handling of the substituted input is worth +1.11 points [+0.92, +1.34], so that is the most a
   source-preserving design can gain from this route on hard input. And weighting sources by how well they
   agree with each other lowered recall on both inputs, because the least typical genuine input is the most
   informative. The review's step 3 (pool the five source representations by mean and maximum) should
   therefore be trained by the ranking loss alone, with no genuineness label.
4. **Development bridge.** Scoring P31-B and the selected P32 procedure once on the 134 development pathways
   is reasonable. It needs a declared protocol and Carol Kiekhaefer's decision; it is not run here.

## Small corrections proposed by the review

| Proposal | Status |
| --- | --- |
| Package README line 3 says the task ranks "all 10,849 proteins"; the system searches 10,843 eligible proteins, selects 256 and reports 20 | Accepted; to be applied to the package README on the refactor branch. |
| Lead the results page with 46.14% / 49.75% | Not applied: the page's headline is the mentor's version 1.0 result and the added sections state the current figures and why the two are not comparable. His decision. |
| "Unrecorded candidates" in place of "non-members" in audit labels | Accepted for new work; P31's committed file keeps its key names. |
| CAL1 described as a coverage shortfall with near-nominal lower-tail behaviour, no method passing | Accepted; consistent with the CAL1 note's table. |

## What P32 needs before it can start

- A machine: a GPU, or a many-core node on which the independent fits run side by side.
- Its own plan, committed first, with the arms of Design.pdf section 11 plus the merged-source arm and the
  matched refit control.
- The interval procedure fixed by CAL2.
