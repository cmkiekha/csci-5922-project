# P35 results on learning which supplied proteins distinguish pathways

November 23, 2026. Exploratory cross-fitted results on 132 training pathways in 88 overlap groups.

**Decision. Keep ordinary training as the benchmark.** Adding the paired loss reduced hard-input Recall@20 by 0.18 percentage points and clean-input recall by 0.34 points. The learned six-view model assigned nearly equal weights to all interpretations. In the missing-clue test, the frozen baseline had the highest recall at each input length. These results favor testing the information available to graph propagation before investing in a larger view selector.

## Paired supervision on P34b

Every trained arm saw the same examples, including both members of each constructed pair. The ordinary loss ranks recorded hidden members above unrecorded candidates. The paired loss adds supervision about when changing one clue should reverse a preference and when a different distractor should preserve it. The frozen reference, four clue draws, three seeds and numbers of parameter updates were matched.

| Correction and supervision | One incorrect clue, Recall@20 | Five genuine clues, Recall@20 | Switch correct on both views | Distractor-change top-20 overlap |
|---|---:|---:|---:|---:|
| Reconstructed P31-B | 45.74% | 49.23% | 41.30% | 73.00% |
| Source-preserving GNN, ordinary | 45.77% | 49.41% | 40.39% | 74.12% |
| Source-preserving GNN, paired | 45.59% | 49.07% | 40.06% | 74.13% |
| Path evidence without added graph propagation, ordinary | 44.08% | 47.45% | 37.65% | 70.29% |
| Path evidence without added graph propagation, paired | 44.22% | 47.56% | 37.69% | 69.75% |

| Paired difference in Recall@20, points | One incorrect clue | Five genuine clues |
|---|---:|---:|
| Paired minus ordinary, source-preserving GNN (primary on hard inputs) | -0.18 [-0.38, -0.01] | -0.34 [-0.57, -0.17] |
| Paired minus ordinary, no added graph propagation | +0.15 [-0.04, +0.36] | +0.11 [-0.07, +0.33] |
| Source-preserving GNN minus no added graph propagation, paired training | +1.37 [+0.53, +2.01] | +1.51 [+0.68, +2.20] |
| Paired GNN minus reconstructed P31-B | -0.15 [-0.65, +0.22] | -0.16 [-0.64, +0.20] |
| Difference in the paired-training effects between architectures | -0.32 [-0.58, -0.12] | -0.45 [-0.76, -0.21] |


The primary hard-input difference was −0.18 points. Across seeds 11, 17 and 31 the differences were +0.02, −0.29 and −0.25 points. At 5, 10 and 15 passes they were −0.07, −0.21 and −0.26 points. On the 4,752 matched hard-input prediction instances across seeds, draws and checkpoints, paired training gained 854 recorded-member hits and lost 972. Individual proteins and pathways recur in these counts. Independent recomputation from saved hit counts reproduced the primary difference and both interval bounds to within 10⁻¹⁰.

The auxiliary objective was intended to improve the pathway switch while keeping the top 20 stable after a distractor change. Switch correctness fell from 40.39% to 40.06% and stability rose by 0.004 percentage points. In a post-hoc check, the hard-input recall differences were −0.16 points in the 67 pathways with a switch partner and −0.20 in the other 65. Both subgroup intervals included zero. The ordinary GNN surpassed the ordinary nongraph correction by 1.69 hard-input points [0.92, 2.28], yet gained only 0.02 points over the frozen reference [−0.33, +0.30]. The nongraph correction itself lost recall in this small training regime.

Per fit including scoring, mean elapsed time for the source-preserving correction was about 323 seconds with ordinary supervision and 319 seconds with paired supervision. Concurrent CPU workloads influenced timing. The full five-fold P34b training regime has more correction-training pathways per fit.

The switch diagnostic used 134 paired episodes from 67 anchor pathways in 44 distinct anchor groups. All 134 naturally retrieved at least one A-only and one B-only recorded candidate on the common list. It credits a comparison only when the order is right in both matched views. The stability diagnostic used 264 episodes from all 132 pathways and measures the Jaccard overlap of the two top-20 sets. The diagnostic percentages average within anchor pathways. A pathway can also appear as another anchor’s partner.

![Paired group-resampled contrasts](results/comparisons.png)

## Six-view GNN

The new 2,856-parameter network propagates each supplied protein’s signal separately, summarizes the full set and five one-omission views, conditions a second graph layer on the selected view, and learns a query-level weighting of candidate scores. All three readouts used the same training data and paired loss. Each architecture fit used seed 11, five passes and the same two grouped training/evaluation rotations. The full-view, equal-weight and learned-weight controls share the same parameterization.

| Readout | One incorrect clue | Five genuine clues |
|---|---:|---:|
| Full view only | 45.85% | 49.34% |
| Six views weighted equally | 45.84% | 49.33% |
| Six views with learned weights | 45.84% | 49.33% |

Learned six-view minus full-view was −0.015 points on hard inputs (95% group interval −0.110 to +0.080). The separately trained uniform and learned readouts had identical hit counts on every ordinary query. As a post-hoc check on the learned model itself, forcing equal weights left every top-20 set unchanged on all 1,056 hard and clean queries. Its most heavily weighted view across all inputs received 16.79%, very close to the 16.67% of a uniform share.

Individual views did sometimes recover different proteins. On 22.5% of hard queries the hit counts differed across views. An answer-informed choice among the six individual views and the model’s own combined ranking could add 0.80 hard-input points. That retrospective figure measures the choices available in the fitted rankings. It cannot be used to select a view on a new pathway.

## Missing genuine clues

The stress test used one draw, one seed, and the six-view weights frozen above. For every pathway, the model saw five, four or three genuine proteins. Removing an input triggered fresh retrieval and scoring. Every unshown member counted, including each deliberately removed protein. Only displayed clues were excluded. The 5-clue comparator therefore uses a slightly different candidate rule and draw from the primary experiment.

| Genuine clues supplied | Frozen Recall@20 | Learned six-view Recall@20 | Removed proteins recovered by six views |
|---:|---:|---:|---:|
| 5 | 49.75% | 49.55% | — |
| 4 | 46.30% | 45.99% | 56 of 132 |
| 3 | 42.46% | 42.06% | 104 of 264 |

With three clues the GNN recovered 104 of the 264 deliberately omitted protein instances, compared with 101 for the frozen reference. Overall recall was lower than the reference. The denominator includes all unshown pathway proteins, which explains how these two observations can coexist. Random omissions were tested. Structured loss of all clues from one biological branch is still unmeasured.

## Retrieval and ordering opportunity

On hard inputs the reference recovered 45.74% of all hidden recorded members. Its 256 candidates contained 71.61%. A perfect ordering of that list would yield 63.45% Recall@20. Ranking the entire eligible universe perfectly could reach 77.64%, given the 20-answer budget. These yield 17.71 points of ordering opportunity and 14.19 further points from perfect search. Both figures are idealized upper bounds on this cohort.

## Reference qualification and uncertainty

The historical fold-0 output and the local rerun agreed on the number of correct top-20 proteins in 3,056 of 3,168 paired records. Hard-input Recall@20 was 45.733% in the archive and 45.744% locally. Clean-input recall was 49.287% and 49.233%, respectively. In a separate check, the local reconstruction of the seed-11 backbone exactly matched the original package’s unmodified training routine on this machine. The standalone narrow-list MOTIF arm already differed from its historical archive on 34 of 1,584 checks. The origin of the historical numerical drift remains unresolved. Every comparison reported here uses frozen local scores shared by all arms. The original strict checkpoints and P33 scorer would enable the historical replay.

The baseline excluded the entire selected outer fold. Corrections learned from either 48 or 84 pathways and were scored on the other half. Draws, seeds and the 5-, 10- and 15-pass checkpoints were averaged within pathways for P35. Intervals use 5,000 overlap-group resamples conditional on these fitted models. This one-fold pilot shares pathways with earlier research. The development and reserved cohorts were not scored. The biology labels record curated pathway membership. Additional retrieved proteins are hypotheses for review.

## Decision and materials

Retain ordinary source-preserving training and P31-B as controls. The current six-view readout supplies too little variation to justify scaling this weighting rule. The next architectural experiment should add up to 16 intermediate proteins that connect a supplied clue to candidates via permitted interaction edges. Hold the 256 answers-in-contention, the final 20 outputs, training schedule and masks fixed. Cross the original versus expanded context with merged versus separate source signals. Compare real intermediate connections with a degree-preserving shuffle and a direct path-count control. Evaluate hard-input recall first, then clean inputs and genuine omissions. This would test whether extra biological routes improve ranking beyond the information already encoded by the frozen path counts.

A teacher or a JEPA-style objective becomes more informative once a privileged training view demonstrably orders the same eligible candidates better. The exact historical replay and five-fold confirmation are outstanding, and the reserved cohort remains available.

The protocol, reference amendment, six-view protocol and omission protocol are stored with the implementation. The repository contains per-pathway and per-seed summaries, reference checks, diagnostic scores and computational settings. The separate P35_Trained_Models_and_Detailed_Results.zip file delivered to the project owner includes the final trained weights, primary per-query recovered member IDs, full reference audit, pair results and a named-protein table of every gain and loss at the stated endpoints. [Experiment instructions](README.md) · [Primary contrasts](results/contrasts.csv) · [Six-view contrasts](results/six_view/contrasts.csv) · [Omission contrasts](results/omission/contrasts.csv) · [Reference check](results/reference_audit_summary.csv) · [Independent checks](results/checks.json).
