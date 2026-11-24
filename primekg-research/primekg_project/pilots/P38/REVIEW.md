# P38: can a five-input student learn from a better-informed teacher? Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. Planned, coded and run by another AI
assistant working for Carol; not run by Claude. Stored unedited in `received/` (see `received/SOURCE.md`).
Its own account is `received/P38_Five_Clue_Student_Results.docx`; its plan is `received/P38_Protocol.md`.

## In plain language

**The idea.** P37 showed that the frozen ranker does much better when it is given two extra true members of
the pathway. Nobody has those at prediction time. P38 asks whether a small network that sees only the usual
five proteins can be *taught* by that better-informed ranker: during training it is shown which of two
candidates the teacher prefers, and it tries to reproduce those preferences.

**What was compared.** Three identical students: one taught by the true labels only, one also taught by the
genuine teacher, one also taught by a teacher given two non-members instead (to check that any gain comes
from the teacher's extra knowledge and not from having a second lesson at all).

**What it found.** The teacher is better informed (51.1% against 47.2% on training pathways). The student
taught by it scored 41.90% against 41.95% for the current system: no gain. It was 0.14 points above the
labels-only student and 0.07 above the substitute-teacher student, both within noise.

**What it means.** A teacher's advantage that comes from extra inputs did not transfer to a model without
those inputs. Pooling the rule list with P37's trained list put more hidden members on the list (75.1%
against 70.8%) without raising the score, as in P31 and P37.

**How far to trust it.** Every reported contrast recomputes exactly. One fold of five, exploratory.

## Figure (drawn by Claude from the pilot's per-pathway table)

![Against the current system](figures/fig1_against_current_system.png)

## Design, confirmed from the protocol and code

- **Scope.** Fold 1 held out: 150 pathways in 87 overlap groups. Fitted on the other four folds (596
  pathways). Development and reserved pathways unused.
- **Starting point.** The current system (rules, fine-tuned MOTIF, path-evidence scorer) refitted for this
  fold with reference seed 11, under nested exclusions, and frozen.
- **Candidates.** The union of the 256-candidate rule list and P37's trained 256-candidate list, about 386
  proteins per query. The student scores the union, keeps its best 256 and returns 20.
- **Student** (`student.py`), 877 weights. For each candidate: six features (the current system's
  standardised score, list ranks and list membership) and the eight kinds of path evidence per supplied
  protein. The evidence is encoded per supplied protein (8 to 12, ReLU), then averaged and maximised over the
  supplied proteins, then a head (30 to 24 to 1) gives a correction bounded at two score units and added to
  the current system's score. The correction starts at zero.
- **Teacher.** The same frozen ranker given seven inputs: the five plus two further true members (genuine),
  or plus two matched non-members (substitute). All four extras are removed from the candidates and targets.
- **Training.** Two questions per pathway (one with a wrong input, one all genuine); 1,182 usable. Label
  loss: 256 member against non-member pairs per question. Teacher arms add 0.5 times a cross-entropy on 256
  candidate pairs against the teacher's preference, averaged over two draws. AdamW, learning rate 0.002,
  batches of 24, 15 passes, seeds 11, 17, 31.
- **Declared rule.** Advance only with a gain of at least 1.5 points over the current system with the
  interval above zero, above both control students, and a clean-input loss of at most 0.5.

## Results (recomputed here)

| Recall@20, fold 1 | One input wrong | All genuine |
| --- | --- | --- |
| Current system | 41.95% | 44.68% |
| Pooled list, frozen ranker | 41.81% | 44.66% |
| Student, labels only | 41.77% | 44.68% |
| Student, genuine teacher | 41.90% | 44.58% |
| Student, substitute teacher | 41.83% | 44.68% |

| Contrast, one input wrong (points) | Estimate |
| --- | --- |
| Genuine-teacher student minus current system (**primary**) | −0.05 [−0.35, +0.35] |
| Genuine-teacher student minus labels-only student | +0.14 [−0.01, +0.34] |
| Genuine-teacher student minus substitute-teacher student | +0.07 [−0.06, +0.23] |
| Pooled list with the frozen ranker minus current system | −0.14 [−0.51, +0.31] |

Decision by the declared rule: not advanced.

## What was checked

| Check | Result |
| --- | --- |
| Package manifest | 170 of 170 files match. |
| 28 published Recall@20 contrasts, recomputed from `per_pathway.csv.gz` | Identical (largest difference 1.5e-15). |
| Weight count | 877, from the model code. |
| Reference against the project's record | The pilot reports 1,158 of 1,200 hit counts equal. The refit differs from the record as in P37. |
| Not checked | No model was re-run. |

## Cautions

1. One fold and one reference seed. Levels on fold 1 (about 42%) are the lowest of the five folds in the
   project's own record (41.79%), so they should not be compared with other pilots' levels.
2. The students see two questions per pathway, against four in P37, P39 and P40.
3. The +0.14 over the labels-only student has an interval that nearly excludes zero. Among 28 contrasts on
   one fold this is not evidence of transfer.

## What it adds

A fourth result that a longer or pooled candidate list does not raise the final score with this ranker
(P30, P31, P37, P38), and a clean negative for teaching by preference: more information in the teacher did
not become more skill in the student.
