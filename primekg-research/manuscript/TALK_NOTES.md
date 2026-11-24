# Talk notes: state of the art, and why MOTIF

Written 24 November 2026 for the presentation of 2 December. Numbers are from the manuscript tables.

## The state of the art, in three sentences

1. For growing a set of proteins on an interaction network, the established method is network propagation, a random
   walk from the starting proteins. Our graph-walk rule is this method, and it is our non-neural baseline.
2. For predicting links in biomedical knowledge graphs, the strongest published results come from path-based neural
   reasoning: BioPathNet (Nature Biomedical Engineering, 2026), built on Neural Bellman-Ford networks.
3. For transfer to a graph the model has never seen, the leaders are knowledge-graph foundation models: ULTRA
   (ICLR 2024) and its more expressive successors MOTIF (ICML 2025) and TRIX (2025).

No published benchmark exists for our task, completing a pathway from five proteins when one is wrong. We therefore
report against the strongest baselines we could run: the propagation rules and two foundation models.

## Why MOTIF: script (about 75 seconds)

> Our task removes the pathway's own membership links before the model sees the graph. A model that learns one vector
> per node has nothing to stand on for a pathway it was never shown, so we need a model that reasons over the
> structure of the graph. That is the path-based family that starts with Neural Bellman-Ford networks.
>
> Within that family, the state of the art for transfer is the knowledge-graph foundation model. ULTRA learns how
> relations interact, not the relations themselves, so one pretrained model works on a graph it has never seen. MOTIF,
> from ICML 2025, proves that ULTRA's expressive power is limited because it looks only at pairs of relations, and it
> extends the idea to patterns of three relations. In its authors' tests the three-relation version beat the
> two-relation version on average across 51 datasets.
>
> We expected that to matter here. Our graph has only three kinds of link, so the signal is in how they combine:
> protein to function to protein, protein to pathway to protein.
>
> We did not take that on trust. Under one adaptation recipe, on the same 746 pathways, MOTIF recovered 0.77 points
> more than ULTRA, with an interval of 0.50 to 1.04. And the adapted network added 6 points over the two graph rules.
>
> Two cautions. The two published checkpoints had different amounts of pretraining, so this compares two adapted
> pipelines, not two architectures at equal cost. And we did not run TRIX or BioPathNet. So our claim is that MOTIF
> was the best-supported choice among the models we tested, not that it is the best possible model for this task.

## If asked

- **Why not BioPathNet?** It is trained for one graph and one task. With 746 training pathways we chose a pretrained
  model and fine-tuned 50,049 weights. BioPathNet is the first comparison we would add.
- **Why not TRIX?** It appeared in the same period as MOTIF with a different route to greater expressive power. We
  had MOTIF and ULTRA running under one recipe and did not add a third backbone.
- **How much of the result is MOTIF and how much is yours?** Of the 7.5 points gained over the rules, 6.03 come from
  adapting MOTIF, 1.03 from our path evidence and 0.46 from the longer candidate list. The task, the withholding
  protocol, the scorer and every control are ours.
- **What did you change inside the network?** Two changes held up under matched controls: a separate signal for each
  supplied protein (+0.13) and messages among candidates along recorded relations (+0.36).
