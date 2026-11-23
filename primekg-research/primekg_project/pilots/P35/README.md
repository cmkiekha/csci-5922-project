# Paired training for pathway completion

Read [the protocol](EXPERIMENT_PLAN.md) for the population, split and outcomes. The frozen reference uses the exact P31-B training recipe for outer fold 0. The P34b correction learns on one half of that fold's overlap groups and scores the other half, then the roles reverse. The held fold contributes no membership edges or fitting examples to its baseline. The ordinary and paired conditions have matched input records, candidate lists and update schedules.

In the existing PrimeKG environment, from the repository root, run:

```sh
python primekg-research/primekg_project/pilots/P35/run_pilot.py primekg-pathway-completion --workers 2
```

Use the pinned CPU software and MOTIF revision described in the package. Intermediate networks, scorer inputs and prepared query graphs go into the package's own `cache/p35_fold0_v1/`. The run compares archived hard and clean hit counts before fitting the experimental corrections. For a changed study configuration use a fresh worktree or cache location. Processing can resume after an interruption. The summary and the scored out-of-half predictions go in `P35/results/`.

Switch diagnostics credit an A-only versus B-only candidate pair when their order is correct in both matched views. The all-episode version counts missing comparisons as zero. The conditional version averages only episodes with candidates from both sides naturally retrieved. Stability is the Jaccard overlap of the two top-20 sets after changing the distractor. Both diagnostic rates are averaged by anchor pathway. Standard Recall@20 uses all eligible hidden members in the denominator. Overlap-group bootstrap intervals describe this selected outer fold conditional on fitted models. Repeated checkpoints, seeds and draws do not add independent pathways.

The per-query outputs preserve pathway, group, draw, seed, checkpoint, correction and supervision. Recovered IDs are protein indices in the reduced graph's sorted candidate array. Totals of gained and lost hits count repeated prediction instances. Raw fit times include evaluations at the three checkpoints and depend on execution hardware and concurrency.
