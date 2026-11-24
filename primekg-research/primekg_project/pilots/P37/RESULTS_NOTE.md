# Whole graph retrieval and teacher qualification

## Findings

The full learned set retriever did not meet the 1.5-point advancement criterion. Hard-input Recall@20 fell from 45.74% to 45.22%, a paired difference of −0.52 percentage points [−1.00, +0.03]. All three seed differences were negative (−0.36, −0.68, −0.53). Keep the current selector as the performance reference. A separate privileged-clue experiment found a material improvement for a better-informed teacher. Transfer to a five-clue student is the next research question.

| Selector | Hard coverage at 256 | Hard ideal Recall@20 | Hard achieved Recall@20 | Clean achieved Recall@20 |
|---|---:|---:|---:|---:|
| Current vote/walk | 71.61% | 63.45% | 45.74% | 49.23% |
| Pairwise co-occurrence | 65.23% | 58.28% | 43.31% | 46.94% |
| Learned pathway sets | 71.70% | 63.63% | 45.22% | 48.92% |
| Learned additive control | 71.62% | 63.58% | 45.28% | 48.89% |
| Protected current 192 plus 64 learned selections | 71.86% | 63.69% | 45.60% | 49.17% |

Primary design and fitting settings were [registered before fitting](PROTOCOL.md). There were 2,456 training examples from 614 pathways in 348 overlap groups, 132 evaluation pathways in 88 excluded groups, 1,320 distinct evaluation queries and 19,800 complete ranked lists. The 10,849-protein universe leaves 10,843 eligible candidates under the ordinary six-exclusion convention. Each five-arm comparison uses the same frozen P35 reconstruction per seed, with the scoring graph and input features rebuilt for each candidate list.

## Mechanism and error accounting

The set model improved hard recall over co-occurrence by +1.91 points [+0.85, +2.95] but differed from its matched additive relay by −0.06 points [−0.15, +0.02]. The learned arms shared 252.3 candidates per 256 on average. Multiple clues reached a single visible pathway on 289 of 528 distinct hard queries. Both arms also inherited the baseline rules, including a vote feature that already responds to clue overlap. These results apply to the particular count- and size-conditioned relay tested.

Across 1,584 hard query–seed evaluations, set retrieval admitted 2,043 recorded member instances and displaced 2,090. Of the incoming recorded members, 80 reached ranks 1–20, 399 ranks 21–60, 697 ranks 61–128, and 867 ranks 129–256. Fifty-five recorded members from the old top 20 were removed from the shortlist. On the pathway-macro scale the newly admitted top-20 members contributed +0.31 points, lost original top-20 members removed from the list cost 0.22 points, and changes in top-20 membership among shared candidates cost another 0.61 points. Repeated members are instances. Macro coverage rose by 0.09 points even as the unweighted net count fell because every pathway receives equal weight in the primary metric.

With three genuine clues only, the protected selector achieved 42.57% against 42.15% for current, +0.42 [+0.05, +0.94]. Its hard-input effect was −0.14 [−0.45, +0.14]. Omission testing used one draw. This secondary result calls for independent verification.

## Supplemental teacher experiment

The exploratory [teacher protocol](TEACHER_PROTOCOL.md) was committed after viewing P37 retrieval results and before scoring this diagnostic. Fold 0, draw 20 and seed 11 were used. The original five clues, the five plus two genuine extra proteins, and the five plus two matched unrecorded proteins were compared on the identical union of the current and learned shortlists. All four extra proteins were excluded from scoring in every condition. The two genuine extras were excluded from each recall denominator. The test used fresh graph scores and the same frozen ranking weights for each condition.

| Input | Recall@20 on common pool | Cross-list pair accuracy |
|---|---:|---:|
| Five original clues | 47.30% | 77.82% |
| Five plus two genuine proteins | 52.10% | 87.37% |
| Five plus two matched substitutes | 46.36% | 76.06% |

Across 132 pathways, genuine extras increased recall by +4.80 points [+2.51, +7.55] over five clues and by +5.75 [+3.42, +8.62] over matched substitutes. On 88 pathways with eligible cross-list pairs in 58 groups, the genuine-extra teacher increased pair-ranking accuracy by +9.55 [+6.23, +13.80] over the five-clue model. The teacher cleared the provisional threshold. It had privileged information. No five-clue student was trained in this test.

## Next experiment

P38 should test five-clue knowledge distillation on selector disagreements. Within outer training partitions, cross-fit both selectors and the teacher, obtain several genuine-extra teacher rankings per training input, and teach the student relative preferences on the common pool. Compare three identically sized students under ordinary labels, genuine-extra teacher supervision and matched-substitute teacher supervision. Score using only five clues, 256 candidates and 20 answers. Require an independent grouped evaluation with leakage-safe refits and compare to the strong end-to-end current reference. Prespecify the advancement margin before fitting. Retain the development and reserved cohorts for their designated use.

## Verification and limits

All 3,168 ordinary baseline orderings matched the saved P35 reconstruction at all 256 positions. P35 had 112 historical hit-count mismatches out of 3,168. The primary estimate also recomputed from verified raw membership hits. Intervals are paired exploratory 95% group-bootstrap summaries conditional on the models. They do not cover model selection across past pilots or variation across outer folds. Curated labels are incomplete. Methods and outputs are described in the [README](README.md).
