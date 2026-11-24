# P39b: five-fold confirmation of the candidate-message network, with message controls

Plan written by Claude on 23 November 2026, before any P39b code is run. Requested by Carol Kiekhaefer after
the review of the external pilots P39 and P40.

## In plain language

P39, a pilot by another assistant, let the 256 candidate proteins of a query exchange messages along three
biological relations and gained about 0.7 points of Recall@20 over the current system on one fold. P40
repeated that on a second fold. A check on the delivered model suggested the gain depends on those messages.
P39b asks three things on all five folds: does the gain hold, does it need the messages, and does it need the
neighbours to be the real ones.

## Question and declared comparisons

All on the 746 training pathways (436 overlap groups), five outer folds, hard and clean input on draws 20 to
23. Development and reserved pathways are not read.

| | Comparison | Declared reading |
| --- | --- | --- |
| Primary | Network with real messages minus the frozen current system | Supported if the lower end of the 95% interval is above zero on hard input and the clean-input lower end is above −0.5 points (the project's rule since P27a). |
| Secondary 1 | Real messages minus the same network trained and tested with messages switched off | The gain is attributed to messages only if the hard-input lower end is above zero. |
| Secondary 2 | Real messages minus the same network trained and tested with each candidate's neighbours replaced by random other candidates | The gain is attributed to the biological relations only if the hard-input lower end is above zero. |
| Descriptive | Messages off minus current system; random neighbours minus current system; the real-message model scored with messages off at test | Reported, no decision attached. |

Intervals: paired, pathway-macro, draws and seeds averaged within pathway, 5,000 resamples of overlap groups,
seed 20261119, percentile ends. Seed-level differences are reported beside them.

## What is run

- **Model and training: P39's, unchanged.** The delivered `joint39.JointRanker` (666 weights) in its plain
  version (`disabled`: every neighbour has weight one), the delivered input construction (`graphs39.py`) and
  the delivered training loop: four questions per training pathway, 256 pairs per question, pairwise logistic
  loss, AdamW at 0.002, weight decay 0.0001, batches of 16, 15 passes, final checkpoint, ranker seeds 11, 17
  and 31. The feedback versions are not run; P39 did not show them above the plain version.
- **Three arms, identical except for the neighbour lists** given to the network in training and at test:
  real (as P39); off (all neighbour weights zero); random (each candidate's 24 neighbour slots point at
  uniformly drawn other candidates, fixed per query by a seeded generator, weights unchanged).
- **Frozen reference: the project's recorded system, seed 11.** Test-fold scores use the recorded fold
  network and the recorded path-evidence scorer, so "current system" is the recorded P31-B for seed 11.
  Training-query scores use the recorded network for the pair of folds held out (outer fold and the query's
  own fold) and a scorer fitted, by the delivered code, on scores from networks that hold out a third fold.
  The ten three-fold networks are new and are fitted with the package's own `fine_tune`, seed 11.
- **Nesting.** For a training query the reference never saw its fold; the scorer behind that reference never
  saw the fold it is applied to. The held-out fold's memberships and the query's own overlap group are
  masked from every relation, by the delivered code, which raises an error if any survives.

## Departures from the proposal in P39's review, declared here

1. **One reference seed (11), not three.** Each extra reference seed repeats the nested refits. The recorded
   system's spread between seeds on five folds is 0.04 points on hard input (46.18% for seed 11 against
   46.14% for three seeds). A supported result is therefore a result about the seed-11 system.
2. **No feedback arms.**

## Gates, before any contrast is read

1. With real messages and the same rows, this pilot's training function returns the same weights as the
   delivered `joint39.fit`.
2. "Current system" hit counts on the test folds equal the project's recorded seed-11 rows
   (`crossval_strict_rows.csv.gz`, arm `motif_rules_evidence_256`) for hard and clean input.
3. Every outer fold contributes all of its pathways, 8 hard-and-clean queries each, and three seeds per arm.

If gate 2 fails for a small share of rows the share is reported and the analysis proceeds against the
pipeline's own frozen scores, which every arm shares. If gate 1 or 3 fails the run stops.

## What a result would and would not mean

- Supported primary with both secondaries: a change inside the network, isolated to messages along real
  biological relations, improves the seed-11 system on five folds. It becomes the leading candidate for the
  next system. The recorded current system does not change in this experiment.
- Supported primary without secondary 1: the gain comes from re-scoring with the small network, not from
  messages.
- Primary not supported: P39's and P40's single-fold gains are not confirmed.
- In no case is anything confirmed on untouched pathways. The 72 comparisons of the reviews are not adjusted
  for; this plan declares three.

## Compute

Two cores. Ten network fits, thirty scoring blocks, ten scorer fits, about 19,500 query constructions and 45
fits of the 666-weight network. Inputs are built one outer fold at a time and deleted after scoring to stay
within the disk available; per-query results and all ranker weights are kept.
