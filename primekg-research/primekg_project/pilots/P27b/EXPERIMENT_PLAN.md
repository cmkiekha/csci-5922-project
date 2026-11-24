# P27b: experiment plan

Written 21 November 2026, before any arm was fitted.

## In plain language

**Where we are.** P27a showed that path evidence adds about a point when a small model uses it to adjust the
network's finished answers. The network itself was frozen.

**The question.** Does the same evidence help more if the network can use it while it works? In a graph
network each protein holds a set of numbers that is updated by exchanging messages with its neighbours. In the
"late" design the evidence only adjusts the final score. In the "inside" design the evidence is added to each
candidate's own numbers before the last two rounds of message passing, so it can also influence the candidates
that are linked to it.

**Why a fair test needs care.** If the inside design also trains the network and the late design does not, a
gain could come from the extra training and not from where the evidence enters. So here every design trains
the network in exactly the same way. They differ only in what is added.

| System | What is trained | Path evidence |
| --- | --- | --- |
| Frozen P27a (reference) | Nothing new | At the end, using held-out scores |
| Joint, no evidence | Last two layers, scoring head, rule scorer | None |
| Joint, late evidence (comparator) | The same | Added to the final score |
| **Joint, inside (primary)** | The same, plus an input layer | Added to each candidate's node before the two trainable layers |
| Joint, inside, scrambled (control) | The same | Another candidate's evidence |

**What it cannot show.** Only two layers are trainable, so evidence can spread one step. A null result here
would not rule out deeper integration. Like P26 and P27a, this is a comparison on training pathways.

## Record

- **Experiment:** P27b, the third of the sequence P26, P27a, P27b, reserved-pathway confirmation.
- **Data and policy:** 746 training pathways in 436 overlap groups; the five P24 folds, each held out once;
  seeds 11, 17, 31; clue draws 20 to 23; strict evidence policy `strict-v1`. No development or reserved pathway
  is read.
- **No nesting is needed.** The rule scorer and evidence module are trained together with the network on the
  training folds, and everything is scored on the held-out fold.

### The model (frozen)

- **Network.** Pretrained MOTIF. The last two entity layers and the scoring head are trained with the P18
  recipe: AdamW, learning rate 1e-4, weight decay 1e-4, four passes over draws 20 to 23, gradient clip 1.0,
  the same query-balanced ranking loss. Every trained arm starts from the pretrained checkpoint.
- **Rule scorer** (all trained arms): a layer of 16 units over four rule features (standardised score and rank
  fraction of vote and walk). Its output is added to the network's score.
- **Evidence reader** (evidence arms): the P27a reader. It turns each (candidate, supplied protein) row of
  eight path counts into eight features and pools them over the five supplied proteins by mean and maximum.
- **Late:** the rule scorer also reads the 16 pooled evidence features.
- **Inside:** a linear layer maps the 16 pooled features to the width of a node state (64). The result is added
  to the candidate's node as a standing input to both trainable layers, the place where the model already puts
  the query.
- **Scrambled:** the inside model with each candidate's evidence replaced by that of a candidate of similar
  connectivity, by the P27a procedure, in training and in evaluation.
- **Initialisation.** The rule scorer's last layer and the input layer start at zero, so every arm starts
  from exactly the pretrained network's scores.
- **New parts** learn at rate 1e-3 with the same weight decay, and are clipped separately at 1.0. Chosen in
  advance; no tuning.
- **Parameters added** to the 50,049 trained in the network: 97 (no evidence), 425 (late), 1,193 (inside and
  scrambled). The inside arms carry 768 more than late; exact matching is not possible because the evidence
  must be widened to the node state.

### Decision rules (declared before any arm is fitted)

- **Primary.** joint_inside minus joint_late, hard input, paired within pathway: the 95% interval is above
  zero. Half a point is the planning value only.
- **Control.** joint_inside minus joint_scrambled: interval above zero.
- **Clean-input safeguard.** joint_inside minus joint_late on clean input: lower end above −0.5 points.

| Outcome, checked in this order | Reading and next action |
| --- | --- |
| Primary passes, control fails | Inside beats late but not through correctly assigned evidence. No claim for integration |
| Primary passes, control passes, clean-input safeguard fails | Gain on hard input only. Do not advance |
| Primary, control and safeguard all pass | Integration inside the network adds value. Proceed to the evidence-deletion test and confirmation planning |
| Primary interval wholly below zero | Late evidence is better. Keep the late form |
| Primary interval includes zero and lies within half a point either side | No advantage for inside evidence. Keep the simpler late form |
| Primary interval includes zero and reaches beyond half a point | Unresolved. Run the predefined extension once |

**Which system is carried forward.** A jointly trained system replaces the frozen P27a system only if its own
paired interval against frozen P27a is above zero on hard input. Otherwise frozen P27a remains the best
system, whatever the primary contrast shows.

**Predefined extension.** Four further clue draws (24 to 27), everything else unchanged. At most once.

### Secondary, descriptive

Late and inside evidence each against no evidence under the same training; scrambled against no evidence;
joint training with no evidence against the frozen cross-fitted baseline; each trained system against frozen
P27a; all of these on clean input; the primary by seed.

### A known asymmetry

A scorer trained together with the network sees the network's answers to its own training questions, which
look better than its answers to new ones. It may learn to rely on the network more than it should. Frozen P27a
avoided this by training its scorer on held-out scores. Both trained evidence arms share the problem, so the
primary contrast is fair, but either may fall short of frozen P27a for this reason. That is why the rule for
the system carried forward is separate.

### Software gates, run before any arm is fitted

1. **Self-test** (`results/selftest.json`). The new row builder reproduces the saved strict records and the
   P27a evidence tables. At initialisation every arm gives exactly the pretrained network's scores. Every new
   tensor and every trained network tensor receives gradient within a few steps, with one expected exception:
   the final bias of the scoring head, because a ranking loss ignores a constant added to every score. Changing
   one candidate's evidence moves only that candidate's score in the late arm, and moves other candidates'
   scores in the inside arm (22 of 119 in the test query).

   Recorded in full: the first run of the self-test failed because it required gradient on that final bias
   too. Its gradient was exactly zero in one arm and rounding noise in the others. The check was corrected to
   exclude that one tensor and now reports its gradient.

   Recorded after the results (21 November 2026, from an external review): the corrected check still required
   gradient on the final bias of the rule scorer, which adds a constant to every compared score in the same
   way and cannot receive gradient from a ranking loss. It had passed on rounding noise (2e-9 to 7e-9). The
   check now excludes that tensor as well and reports its gradient. No fitted model is affected.
2. **Pipeline gate** (`results/pipeline_gate.json`). With nothing added, the new rows and training loop
   reproduce the committed strict MOTIF hits on all 1,584 rows of fold 0.

### What has already been seen

Everything in P26 and P27a, including the addendum. No result of any jointly trained arm.

### Precision to expect

Contrasts between two separately trained networks are noisier than contrasts between two small scorers on
fixed inputs. From `P26/planning/power.py`, a contrast of that kind on these pathways has a standard deviation
of about 0.07 to 0.15 points. Half a point should be detected; a quarter point may not be.

### Compute

Rows for 2,984 hard and about 600 clean queries per fold, 60 training runs. About 40 minutes on two CPU cores.

## Files

`p27b.py`, `protocol.json`, `results/`. After the run: `recheck.py`, `figures.py`, `RESULTS_NOTE.md`.
