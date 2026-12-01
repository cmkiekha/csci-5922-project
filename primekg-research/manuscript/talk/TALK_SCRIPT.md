# Three-minute talk: script

Spoken words: 415 (about 3.0 minutes at 140 words a minute). Slide 4 is shown in four builds, 4a to 4d.

## Slide 1: Research question (0:00 – 0:17)

I'm Carol Kiekhaefer, with David Velarde and Miguel Ramirez. Our question: can a graph neural network rank the right nodes of a knowledge graph when one input is wrong, and can we verify the evidence behind each answer?

*Delivery cue:* Read the question exactly as it is on the slide. Pause one beat, then click.

*Words:* 38

## Slide 2: The problem (0:17 – 0:40)

The problem is set completion on a knowledge graph. The input is five proteins: four belong to one pathway, one does not, and nothing says which. The data is PrimeKG, a public biomedical graph, with the target pathway's membership edges removed so nothing leaks. The output is twenty proteins, ranked from 10,843 candidates.

*Delivery cue:* Point left to right: input, data, output. Touch node E when you say "one does not."

*Words:* 53

## Slide 3: State of the art (0:40 – 1:09)

The state of the art has three strands: network propagation for expanding a seed set, BioPathNet for biomedical graphs, and foundation models, ULTRA, MOTIF, and TRIX, for transfer across graphs. No benchmark exists for our task. We adopted PrimeKG and MOTIF's published weights. Ours are the task with its leakage controls, the fine-tuning recipe, a small ranking network that reads path evidence, and the tests that isolate each gain.

*Delivery cue:* Hand on the gray strip for the three strands. Then left card, "adopted"; right card, "ours."

*Words:* 69

## Slide 4a: The method, build 1 of 4 (1:09 – 1:13)

Here is the method. In gray, what we reuse.

*Delivery cue:* Start with the gray rail only: the two things we did not build.

*Words:* 9

## Slide 4b: The method, build 2 of 4 (1:13 – 1:26)

In teal, four steps with no trained weights: form the query, withhold the pathway's edges, retrieve 256 candidates with two rules, and collect the paths linking each candidate to each input.

*Delivery cue:* One step per phrase; trace the arrows with your hand.

*Words:* 31

## Slide 4c: The method, build 3 of 4 (1:26 – 1:41)

Then the trained parts. MOTIF's first four layers stay frozen; we fine-tune the last two and the head, fifty thousand weights. A ranking network of 457 weights, trained from scratch, makes the final selection.

*Delivery cue:* Point at the hatched half for "frozen" and the teal half for "fine-tune."

*Words:* 34

## Slide 4d: The method, build 4 of 4 (1:41 – 1:45)

Each part is labeled with the Recall it adds.

*Delivery cue:* Touch the three rounded labels, then click straight on.

*Words:* 9

## Slide 5: Scoring and results (1:45 – 2:16)

Recall at 20 is the share of a pathway's hidden members found among the twenty answers. Twenty of 10,843 is 0.18 percent of the pool, so chance scores 0.18 percent, and a perfect system only 79, because many pathways hide more than twenty members. We score 46: 250 times chance. Fine-tuned MOTIF adds six points over the learned rules. Path evidence adds one, and it vanishes when evidence is swapped between candidates.

*Delivery cue:* Walk the scale left to right: chance, rules, ours, ceiling. Slow down for "it vanishes."

*Words:* 72

## Slide 6: Testing the explanation (2:16 – 2:37)

Is the explanation faithful? For proteins that entered the top twenty through their paths, we deleted the three records the model cited and scored again. Ninety-four percent dropped out. Deleting three comparable records removed only fourteen percent. The records the model cites are the ones its answers depend on.

*Delivery cue:* Give each number its own breath: ninety-four. Fourteen. Read the dark card as your last sentence.

*Words:* 49

## Slide 7: Conclusion (2:37 – 3:00)

To close: 46 percent recovered from a partly wrong query, with evidence that can be checked. Two cautions: the data favor well-studied proteins, and a ranked protein is a hypothesis to test, not clinical evidence. A prediction that can be checked does not have to be taken on faith. Thank you.

*Delivery cue:* Slow down. Say the last sentence to the room, not to the screen, then stop.

*Words:* 51

## Slide 8: Questions (after 3:00)

(No script. Backup slides follow: why MOTIF, architecture details, limits, ethics and AI use, and the numbers.)

## Slide B1: Backup (if asked)

Our task removes the pathway's own links, so we need a model that reasons over the structure of the graph. Among those, the state of the art for transfer is the knowledge-graph foundation model. MOTIF extends ULTRA from pairs of relations to patterns of three, and under one recipe it recovered 0.77 points more than ULTRA on our pathways. The two checkpoints had unequal pretraining, and we did not run TRIX or BioPathNet.

## Slide B2: Backup (if asked)

MOTIF has about 181 thousand weights. We update about 50 thousand: the last two entity layers and the scoring head. The ranking network has 457 weights of its own and is invariant to the order of the five inputs, because it pools over them.

## Slide B3: Backup (if asked)

These are the limits we state in the paper. The most important is the first: a recorded link is evidence that can be checked, not proof of a mechanism.

## Slide B4: Backup (if asked)

The study uses only public data and makes no predictions about people. Bias enters through the data: well-studied proteins have more links, so they are easier to rank highly. The main risk of misuse is reading a ranked protein as a proven mechanism.

## Slide B5: Backup (if asked)

All rows come from one recorded experiment, and each gain is a paired difference over the same pathways.
