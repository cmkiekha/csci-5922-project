# P27a addendum 1: plan

Written 21 November 2026, before any of these fits. Requested after external review of the P27a results.

## In plain language

P27a showed that path evidence adds about a point. It did not show which evidence. The eight path types fall
into two families. Five use only molecular facts: which proteins interact and which share a function. Three
use the recorded membership of *other* pathways. If most of the gain comes from the second family, the honest
description is "structured transfer of recorded pathway knowledge". If the first family helps on its own,
the case for learning beyond pathway annotations is stronger.

A third version tests a separate point the review raised: P27a never removed the distinction between kinds of
path. Here the eight counts are added into one number, so the model sees how much support there is and from
which supplied protein, but not of what kind.

## Record

- **Status:** descriptive. No decision depends on it. P27a's verdict and the plan for P27b do not change.
- **Versions**, each the P27a module with evidence kept separate by supplied protein, refitted from scratch
  with the same recipe, nesting, seeds, queries and candidate lists:

| Version | Evidence | Parameters |
| --- | --- | ---: |
| evidence_molecular | P, PP, F, PF, FP | 433 |
| evidence_pathway | M, PM, MP | 417 |
| evidence_untyped | The eight degree-weighted counts added into one number | 401 |

- **Refitting, not ablating.** Removing inputs from a trained model would measure how that model reacts to
  losing inputs it expects, which is a different question.
- **Reported:** each version against the baseline and against the full P27a evidence arm, on hard and clean
  input; molecular against pathway. Paired group bootstrap as before. Intervals not adjusted for multiplicity.
- **Already seen:** all P27a results. None of these three versions.
- **Compute:** 45 fits, about 7 minutes.

Also in this commit: three corrections of wording appended to `RESULTS_NOTE.md`.
