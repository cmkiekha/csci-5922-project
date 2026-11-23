# P34: a small trained graph network that keeps the five inputs' signals separate

**Status: plan. Written and committed before any P34 code and before anything is measured.** Timing was
measured beforehand with throwaway code on ten queries (local graphs of about 900 nodes and 4,000 to 18,000
edges; one training step 18 ms with five signals, 6 ms merged, on one core).

Prepared by Claude (Anthropic) with Carol Kiekhaefer, 23 November 2026. The design follows an external
proposal (stored unedited in `../P33/review_sources/`) with the changes recorded in
`../P33/REVIEW_ASSESSMENT.md`.

## In plain language

**The situation.** The current system chooses 256 candidate proteins and orders them. Its graph network,
MOTIF, treats the five supplied proteins as one combined question: it cannot tell which of the five a piece of
evidence came from. Separately, fixed path counts (P27a) do keep the five apart, and keeping them apart was
worth a quarter of a point there.

**The idea.** Add a small graph network that is trained from scratch for this task. Each of the five supplied
proteins sends its own signal through the biological connections among the candidates. The network learns how
signals should travel along interactions, shared functions and shared pathways, and then, for each candidate,
combines the five arriving signals into a small adjustment to the current system's score. It is trained only
on whether its adjustments move recorded members up the list. It is never told that an unusual input is
suspect (the lesson of P33).

**The test.** Three additions are trained in exactly the same way and compared with the current system and
with each other: the network with five separate signals; the same network with the five signals merged at
the start; and a model of the same size with no graph, which reads the path counts the system already has.
Keeping the sources separate is supported only if the first beats the second.

**What it cannot show.** The candidate list is fixed, so this is a test of ordering, not of finding proteins
the rules missed. The network sees only the candidates' local graph. The whole-graph version is P32.

## What is already known

| Source | Finding |
| --- | --- |
| P27a | Path counts kept by supplied protein beat summed counts by +0.26 points [+0.11, +0.42]. Fixed, not learned. |
| P11 to P15 | Five separate MOTIF passes against merged inputs: +0.41 to +0.56 with intervals including zero (134 development pathways, before the strict rule). |
| P27b | Path evidence inside MOTIF's last layers: −0.08 [−0.20, +0.05]. |
| P29 | A network over evidence records: +0.14 [−0.03, +0.31]; a same-sized summary model did as well. |
| P31 | Refitting the scorer alone on 256-candidate lists: −0.01 [−0.15, +0.13]. |
| P33 | Weighting inputs by agreement with each other lowers recall on both inputs. |

## Design

Reference: the frozen current system (P31-B), strict rule, 256 candidates, 20 answers. Every arm adds a
correction to the reference score: final score = reference score + correction. The last layer of every
correction starts at zero, so before training each arm is exactly the reference.

### The graph the new network reads

The package's query graph for the 256-candidate list, built from the masked data the query may see: the five
supplied proteins, the candidates, their function terms and the visible training pathways they belong to,
with interaction, function and membership edges in both directions (six relation types). The query node and
its links are removed; the supplied proteins enter as the starting points of the signals.

### Arms

| Arm | Correction |
| --- | --- |
| `base` | None. The reference. |
| `separate` | Three message-passing layers, 32 numbers per node and signal. Five signals, one started at each supplied protein, share all weights and travel independently. Each layer: for every relation type, a node averages the incoming values and applies that relation's learned transformation; the results are added to the node's own transformed value and to the starting signal, passed through ReLU and added to the previous value. At each candidate the five signals are pooled by mean and maximum (order cannot matter) and a 64-to-32-to-1 head returns the correction. |
| `merged` | The identical network with one signal started at all five supplied proteins at once. Same weights, same head (mean and maximum of one signal are that signal). |
| `nongraph` | No message passing. For each supplied protein a three-layer network (8 to 112 to 144 to 32) reads the eight scaled path counts the reference already uses; the same pooling and head follow. Sized to match the graph arms' weight count to within 2%. |

Weight counts and computation are reported separately. Five signals cost about three times the computation
of one at this size.

### Training (identical for the three corrections)

- Hard input only, as for every earlier stage. The model is given no indication of which input is the
  substitute.
- Pairwise ranking loss on the final score (each recorded member on the list above each unrecorded
  candidate), averaged within query and then over 64 queries per update. AdamW, learning rate 0.003, weight
  decay 0.0001: the combiner's recipe.
- **Number of passes chosen on inner validation.** For outer fold 0 only, each arm is trained on the queries
  of three of its four training folds and scored on the fourth after 5, 10 and 15 passes (seed 11). The
  number with the highest validation Recall@20 is fixed for that arm in every fold and seed (ties to the
  smaller). No outer fold is read for this choice. The choice is committed before the outer run.
- Nesting. For outer fold *o*, training queries come from the other four folds, each prepared with its own
  fold and fold *o* deleted from the graph, and scored by MOTIF networks fitted without both. Test queries
  are fold *o*'s, prepared with fold *o* deleted.

### Test inputs

Hard (primary), clean (safeguard), and one added stress condition:

**Graph-near substitute (`near`).** As hard input, except that the substitute is an interaction partner of
the member it replaces that is not a recorded member of the pathway. Among such partners, those closest to
the replaced member in the package's interaction-count and annotation-count bins are eligible and one is
drawn with a fixed seed. If the replaced member has no such partner, the standard substitute is used and the
case is counted. This is a harder, graph-based stress condition chosen by a rule fixed here. It is not a
simulation of real errors, and it is not chosen by what damages the model. No arm is trained on it.

## Measures and decision rule

Recall@20, macro over pathways; 746 training pathways, five grouped folds, four input draws, three seeds;
paired 95% percentile intervals from 5,000 resamples of overlap groups, seed 20261119. This is the procedure
used since P26. The second calibration (CAL2) has not been run; if it changes the procedure, P34's intervals
are recomputed and both versions are reported.

**Architectural claim (primary):** `separate` minus `merged`, hard input. Supported if the lower end of the
interval is above zero.

**Advancement as a system:** `separate` minus `base` on hard input with the lower end above zero, and on
clean input with the lower end above −0.5 points.

| Outcome | Conclusion |
| --- | --- |
| `separate` beats `merged` and `base`; safeguard passes | Keeping sources separate during learned propagation helps ordering. Carry the design into P32. |
| `separate` and `merged` both beat `base`, equally | A second trained graph network helps; source separation is not shown to matter. |
| `nongraph` matches `separate` | The gain comes from more trained capacity on the existing summaries, not from message passing. |
| No arm beats `base` | Retain P31-B. A bounded negative for learned propagation on the local candidate graph; it does not test the whole graph. |

**Secondary, declared:** each correction minus `base` on clean and near input; `separate` minus `nongraph`;
the current system on near input against hard input (how much more a graph-near substitute costs); P33's
estimator, refitted identically, applied to near substitutes (area under the curve; how often the lowest
score is the substitute). Recovered members by identity for `separate` against `base`. Secondary results
cannot by themselves justify adoption.

## Gates before the outer run

1. **Zero correction is the reference.** With the head at zero, final scores equal the reference scores, and
   the reference recomputed for every test query equals the recorded P31-B hit count (17,904 rows, hard and
   clean).
2. **Order invariance.** With a non-zero head, reordering the five supplied proteins changes no candidate's
   `separate` correction by more than 1e-4.
3. **Gradients reach the layers.** After three updates the message-passing weights have changed.
4. **Masking.** Asserted on every prepared query: no membership of the query's overlap group or of a
   held-out fold is visible.
5. **Near substitutes.** For every query: the substitute is not a recorded member; it interacts with the
   replaced member unless the fallback was used; fallbacks are counted.

## Known limits

- The correction is trained on the reference score. For training queries that score comes from a scorer (457
  weights) fitted on the same queries' shorter lists; for test queries it does not. No test information
  reaches the correction, so the comparison is valid; the correction may be slightly conservative.
- One size and depth are tested. A null result is a result for this size on the local graph.
- Training pathways only. Intervals are not adjusted for the number of experiments run on them. No
  development or reserved pathway is read.

## Compute

About 21,000 query preparations at 0.2 s and 48 fits: under three hours on two cores. No GPU.
