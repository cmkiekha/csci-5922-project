# P40: pretraining on hidden pathway members (JEPA style). Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. Planned, coded and run by another AI
assistant working for Carol; not run by Claude. Stored unedited in `received/` (see `received/SOURCE.md`).
Its own account is `received/P40_JEPA_Pathway_Results.docx`; its plan is `received/P40_JEPA_Protocol.md`.

## In plain language

**The idea.** Before learning to rank, let a network practise a different task: from the supplied proteins,
predict a code for four hidden members of the same pathway. The code to predict comes from a second copy of
the network that is updated slowly (the JEPA recipe). The hope is that this practice teaches the network
what a pathway "looks like", and that ranking then improves.

**How it was built.** An encoder turns the supplied proteins into 24 numbers. It is attached to P39's plain
ranker: each candidate gets a bonus for matching that code. Five versions were trained so that the effect of
the practice task could be separated from the effect of simply having a bigger model or training longer.

**What it found.** Practice did not help. With one input wrong, the pretrained model scored 45.48%, the
frozen current system 45.40% and P39's plain ranker without any encoder 46.16%. The pretrained model equalled
the same model trained on ranking alone, and the version pretrained on swapped hidden sets. The learned code
had collapsed onto a single direction.

**The more useful result is a side one.** P39's plain ranker, rerun here on a different fold, again beat the
frozen current system: +0.76 points [+0.19, +1.40]. See `../P39/REVIEW.md`.

**How far to trust it.** Every reported contrast recomputes exactly. One fold of five, exploratory.

## Figure (drawn by Claude from the pilot's per-pathway table)

![Against the current system](figures/fig1_against_current_system.png)

## Design, confirmed from the protocol and code

- **Scope.** Fold 3 held out: 136 pathways in 87 overlap groups. Fitted on the other four folds (610
  pathways; 2,438 usable questions). Development and reserved pathways unused.
- **Starting point.** The current system refitted for this fold (reference seed 11), frozen, on the fixed
  256-candidate rule list.
- **Model** (`model40.py`), 10,082 trainable weights on top of the frozen system:
  P39's plain ranker (666); an encoder of the supplied proteins (7,832): 66 features per protein (32 hashed
  function coordinates, 32 hashed interaction coordinates, two counts) projected to 32, one message-passing
  layer over direct interaction, shared function and shared pathway, then mean and maximum over the supplied
  proteins, projected to 24; and a projection of each candidate's 66 features to 24 (1,584, starting at
  zero). Score = P39 plain score + 1.5 tanh(code · projected candidate / √24).
- **Pretraining.** Six passes. A predictor (24 to 48 to 24) maps the code to the code of four hidden members
  produced by a copy of the encoder updated at 1% per step. Loss: one minus cosine, plus a penalty when a
  coordinate's spread falls below 0.5.
- **Ranking.** 15 passes with P39's pairs and loss. AdamW, learning rate 0.002, batches of 16, optimiser
  restarted between phases, seeds 11, 17, 31.
- **Arms.** P39 plain for 21 passes; encoder with ranking only for 21 passes; encoder with ranking only for
  15 passes; pretraining on genuine hidden sets then ranking; pretraining on hidden sets swapped between
  pathways then ranking.
- **Declared rule.** A gain of at least 1.5 points over the current system with the interval above zero,
  intervals above zero against the 21-pass ranking-only arm and the swapped arm, clean loss at most 0.5.

## Results (recomputed here)

| Recall@20, fold 3 | One input wrong | All genuine |
| --- | --- | --- |
| Frozen current system | 45.40% | 50.35% |
| P39 plain, 21 passes | 46.16% | 50.77% |
| Encoder, ranking only, 21 passes | 44.96% | 49.24% |
| Encoder, ranking only, 15 passes | 45.47% | 49.97% |
| Pretrained on genuine hidden sets | 45.48% | 49.95% |
| Pretrained on swapped hidden sets | 45.65% | 49.95% |

| Contrast (points) | One input wrong | All genuine |
| --- | --- | --- |
| Pretrained minus current system | +0.08 [−0.52, +0.72] | −0.40 [−0.94, +0.17] |
| Pretrained minus ranking only, 21 passes | +0.52 [0.00, +1.01] | +0.71 [+0.07, +1.27] |
| Pretrained minus ranking only, 15 passes | 0.00 [−0.35, +0.32] | −0.02 [−0.38, +0.31] |
| Pretrained minus swapped | −0.17 [−0.41, +0.05] | 0.00 [−0.25, +0.24] |
| Pretrained minus P39 plain | −0.68 [−1.12, −0.18] | −0.83 [−1.36, −0.29] |
| P39 plain minus current system | +0.76 [+0.19, +1.40] | +0.43 [−0.24, +1.26] |
| Ranking only, 21 passes, minus current system | −0.43 [−1.25, +0.47] | −1.11 [−1.97, −0.05] |

**The code itself** (the pilot's probe, from its tables): after pretraining it picked the true hidden set
over a decoy 59.74% of the time, against 59.44% for the swapped version and 80.15% for a plain average of
the inputs' descriptions. Its effective rank was 1.02 to 1.08 out of 24.

Decision by the declared rules: neither the ranking rule nor the representation rule was met.

## What was checked

| Check | Result |
| --- | --- |
| Package manifest | 215 of 215 files match (read from the archive without extracting the large folders). |
| 32 published Recall@20 contrasts, recomputed from `per_pathway.csv.gz` | Identical (largest difference 1.1e-15). |
| Weight counts | 666, 7,832 and 1,584, from the model code. |
| Reference against the project's record | The pilot reports 1,034 of 1,088 hit counts equal; its frozen system scores 45.40% against 45.34% on record for seed 11. |
| Not checked | No model was re-run. The representation numbers are quoted from the pilot's tables. |

## Cautions

1. **Bigger was worse.** The encoder adds 9,416 weights. Trained on ranking alone for 21 passes it fell below
   the frozen system, clearly so on clean input. The apparent benefit of pretraining over that arm (+0.52,
   +0.71) is the cost of six extra ranking passes, not a gain from pretraining: against 15 ranking passes the
   difference is zero.
2. **The pairing carried nothing.** Genuine and swapped pretraining are indistinguishable in ranking and in
   the probe.
3. One fold and one reference seed.
4. The comparison the user was given separately ("44.88% for the fixed-target approach" on these 136
   pathways) is not in this package or in P41's.

## What it adds

A fourth negative for latent prediction in this project (P22, P23, P40, P41), with controls that separate
the practice task from model size and training length. And an independent repeat of P39's gain.
