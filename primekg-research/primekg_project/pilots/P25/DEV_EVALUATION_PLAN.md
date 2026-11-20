# P25 development evaluation: plan

Approved by Carol Kiekhaefer on 20 November 2026 ("Please run the single development evaluation of the frozen fusion against MOTIF alone"). Written and committed before any development pathway is scored for P25.

## In plain language

Stage A found, on training pathways, that a small combiner which reads MOTIF's score together with the two fixed rules ranks about one more point of hidden members into the top 20 than MOTIF alone. Training pathways were also used to fit the models, so that figure could be optimistic. The 134 development pathways were used for neither. This step asks one question, once: **does the gain hold on pathways that nothing in the pipeline has been fitted to?**

Nothing is tuned here. The method, its settings and its inputs were fixed by Stage A. The decision rule was written into the Stage A plan before Stage A ran.

## What is frozen

- **Method:** small pairwise network (16 hidden units, learning rate 0.003, 15 passes, 64 queries per step, weight decay 1e-4), full set of 13 features. Selected by the Stage A rule.
- **Training data for the combiner:** the 2,984 training queries with their out-of-fold MOTIF and encoder scores from Stage A. One combiner per seed (11, 17, 31), paired with the MOTIF model of the same seed.
- **Development inputs:** the saved P18 MOTIF scores (three seeds), the vote and walk scores stored in the cached development rows, and the P23 latent and supervised encoders trained on all training pathways (seed 11, as in Stage A).
- **Queries:** 134 development pathways, draws 110 to 112, hard and clean input; 804 queries, three seeds.

## Primary contrast and decision rule

Frozen fusion minus MOTIF alone, Recall@20, hard input, paired within pathway. As declared in the Stage A plan: **the fusion adds value if the difference is at least 1.0 point and its interval is above zero.** Either way the frozen fusion becomes the comparator for the integration experiment.

## Secondary contrasts (descriptive; they select nothing)

Scored in the same single pass so that the development pathways are not revisited:

1. *Loss.* Pairwise minus pointwise for the linear model; LambdaRank minus pointwise for the trees.
2. *Encoder features.* Frozen fusion with, without, and with shuffled encoder features.
3. *The fixed rules.* The same network given only MOTIF's score and the two rules, against MOTIF alone and against the full fusion.
4. *Clean input.* Frozen fusion minus MOTIF alone when all five inputs are genuine. The combiner was fitted on hard input only.
5. *Earlier combination.* Frozen fusion minus P23's single-weight "MOTIF plus latent" and "MOTIF plus rules", on the same rows.

## Gates

- **Before any development row is opened:** on training pathways, the feature code reproduces the Stage A table exactly and each refit reproduces the saved Stage A hit counts for fold 0, seed 11.
- **Before anything is reported:** MOTIF alone must equal the saved P18 hit counts on all 2,412 query-seed rows. If not, the run stops and reports nothing.
- **Once only:** the code refuses to run if `results/dev_predictions.csv` exists.

## Uncertainty

`analyze_next.interval`: 5,000 paired bootstrap resamples of whole overlap groups after averaging draws and seeds within pathway. Seed-by-seed differences are reported.

## Not done

The 125 reserved pathways stay closed. No input-weighting rule is evaluated: none passed Stage A. No setting is changed after seeing development results.
