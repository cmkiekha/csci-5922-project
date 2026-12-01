# Three-minute talk: script

Spoken words: 393 (about 2.8 minutes at 140 words a minute).

## Slide 1: Opening (0:00 – 0:20)

Good afternoon. I'm Carol Kiekhaefer, presenting with David Velarde and Miguel Ramirez. In the intensive care unit, I never acted on a recommendation I could not check. Today we ask the same of a graph neural network: can it make a prediction, and show the evidence it used?

*Delivery cue:* Stand still for the ICU sentence. Pause one beat after the question, then click.

*Words:* 48

## Slide 2: The task (0:20 – 0:50)

Here is the task. A pathway is the set of proteins that carry out one process in a cell, and pathway databases are incomplete. We give the system five proteins. Four belong to one pathway, one does not, and it is not told which. That pathway's own records are removed from the knowledge graph. The system must return twenty proteins, out of nearly eleven thousand, that are most likely the missing members.

*Delivery cue:* Point left to right: the five proteins, the graph, the twenty. Touch protein E when you say "one does not."

*Words:* 72

## Slide 3: State of the art and our system (0:50 – 1:25)

The state of the art for growing a protein set is network propagation. For reasoning over knowledge graphs, it is foundation models such as ULTRA and MOTIF. No benchmark exists for our task, so we built the comparison ourselves. Our system has three steps. Two simple rules narrow the field to 256 candidates. MOTIF, which we fine-tune on pathways, scores them. Then a small ranking network that we trained from scratch makes the final selection, using the chains of recorded links that join each candidate to the five proteins.

*Delivery cue:* Name the state of the art first, with your hand on the gray strip. Then walk the three steps left to right.

*Words:* 89

## Slide 4: Results (1:25 – 2:00)

We kept a part only if it beat a matched alternative. Random selection would find 0.18 percent of the missing members. The two rules find 39 percent. Adding fine-tuned MOTIF brings that to 45, and path evidence with a longer list brings it to 46. The key control: when each candidate was scored with another candidate's links, the gain disappeared. The network is using each candidate's own evidence.

*Delivery cue:* Step along the four bars as you say 39, 45, 46. Slow down for "the gain disappeared."

*Words:* 68

## Slide 5: Testing the evidence (2:00 – 2:35)

Then we tested the evidence itself. For proteins that entered the top twenty because of their links, we deleted the three records the system cited and scored again. The protein dropped out 94 percent of the time. Deleting three comparable records removed it only 14 percent of the time. The records the system cites are the ones its answers depend on.

*Delivery cue:* Give each number its own breath: ninety-four. Fourteen. Read the dark card as your last sentence.

*Words:* 61

## Slide 6: Closing (2:35 – 3:00)

So the system recovers nearly half of what the database is missing, from a partly wrong starting set, and its evidence can be checked. Two limits: these are recorded links, not verified mechanisms, and 125 reserved pathways remain unopened. A prediction that can be checked does not have to be taken on faith. Thank you.

*Delivery cue:* Slow down. Say the last sentence to the room, not to the screen, then stop. Optional final line for Professor Velasquez, in place of the limits sentence: "The fox tells the little prince that what matters most cannot be seen with the eyes. In medicine, our work is to make it visible."

*Words:* 55

## Slide 7: Questions (after 3:00)

(No script. Backup slides follow: why MOTIF, the limits we report, and the numbers.)

## Slide 8: Backup (if asked)

Our task removes the pathway's own links, so we need a model that reasons over the structure of the graph. Among those, the state of the art for transfer is the knowledge-graph foundation model. MOTIF extends ULTRA from pairs of relations to patterns of three, and under one recipe it recovered 0.77 points more than ULTRA on our pathways. The two checkpoints had unequal pretraining, and we did not run TRIX or BioPathNet.

## Slide 9: Backup (if asked)

These are the limits we state in the paper. The most important is the first: a recorded link is evidence that can be checked, not proof of a mechanism.

## Slide 10: Backup (if asked)

All four rows come from one recorded experiment, and each gain is a paired difference over the same pathways.
