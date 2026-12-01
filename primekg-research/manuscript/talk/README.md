# Three-minute talk, 2 December 2026

| File | Content |
|---|---|
| `Traceable_Evidence_3min_Talk.pptx` | Eight timed slides, a thank-you slide and five backup slides, in the look of the October deck. Slide 4 is Figure 2 of the manuscript in four builds. Slide 6 is David Velarde's. The script is in the speaker notes. |
| `TALK_SCRIPT.md` | The same script with timings and word counts (413 words). |
| `build_talk.js` | Generator for both files. Every number on the slides is in `primekg-pathway-completion/results/paper/PC-STRICT-V1/paper_numbers.csv`, except those on slide 6 (see the third version below). |
| `make_fig2_stages.py` | Renders `../neurips/figures/architecture.tex` as four cumulative stages in the deck's colors. The drawing itself is unchanged. |
| `assets/` | Background images from the October deck and the four stages of Figure 2. |

The study supplement (a detailed explanation of each slide and twelve questions with answers and references) is a
Claude document: https://claude.ai/artifact/DpjnQmQJdHCE7xnmCKp3he

To rebuild:

```
python make_fig2_stages.py ../neurips/figures/architecture.tex <work directory> assets
node build_talk.js <pptx skill directory> assets Traceable_Evidence_3min_Talk.pptx TALK_SCRIPT.md
```

The generator needs `pptxgenjs` and the `apply_theme.js` script of the pptx skill.

## Second version, 30 November 2026

Restructured on the research mentor's guidance (`../review_sources/2026-11-30_mentor_talk_guidance.md`):
the research question opens the talk; the state of the art comes third, with what is adopted set against what is new;
Figure 2 carries the method; Recall@20 is explained against the pool of 10,843, the chance level and the attainable
maximum; the framing is algorithmic; ethical considerations are on the closing slide and a backup slide.

The state-of-the-art statement and the longer answer on the choice of MOTIF are in `../TALK_NOTES.md`.

## Third version, 1 December 2026

Adds slide 6, "Reproduced, and what fine-tuning adds", spoken by David Velarde (39 words, about 19 seconds with the
two hand-overs). The deletion test, the conclusion and the thank-you slide become slides 7, 8 and 9.

Source of slide 6. Every number is computed from
`davids folder/baseline_gnn/results/per_query_fold0_seed11.csv` on the branch `davidsbranch` (commit 5709d30,
28 November 2026) and from the team's record, `primekg-pathway-completion/results/recorded/crossval_strict_rows.csv.gz`
(arm `motif_alone`, seed 11, fold 0, condition `hard`). Intervals use `pathway_completion.evaluate.interval`
(5,000 resamples of the 88 pathway groups, seed 20261119). These numbers are not in the PC-STRICT-V1 bundle and are
not in the manuscript.

| On the slide | Value | How it is computed |
|---|---|---|
| Two rules, fused by rank | 30.92% | pathway-macro Recall@20 of his arm "fixed graph rules (no GNN)" |
| MOTIF as published | 34.42% | his arm "MOTIF pretrained (not fine-tuned)" |
| MOTIF fine-tuned | 42.77% | his arm "MOTIF fine-tuned (BASELINE)" |
| Team's record | 42.81% | recorded `motif_alone`, same fold, seed and queries |
| 518 / 528 | 98% | queries whose hit count equals the record's; of the other 10, 7 are one hit lower and 3 one hit higher |
| +8.35 | 5.25 to 11.31 | fine-tuned minus published, paired by pathway |
| 6 of 15, and 9 | | his worked example, "SUMOylation of transcription factors", draw 20 |
| 37% | 37.06% | 100 minus the pathway-macro mean of `on_list / hidden` |

Scope. One of five folds and one of three seeds, one input wrong, candidate list of about 117 proteins. The result is
a replication and a single-fold estimate; it does not change any number in the manuscript.

Changes to the first author's script, made to keep the talk at three minutes (415 words before, 413 now, with one
change of speaker): slide 2 opens "The problem is set completion."; slide 3 names the three strands in one shorter
sentence; build 4a opens "The method."; build 4b drops "with two rules"; build 4d is shown in silence; slide 5 drops
the reason for the 79% ceiling (it stays in the notes) and ends on the hand-over to David; slide 7 drops the
description of the tested population (it stays in the notes); slide 8 drops "To close" and one
repeated clause.

Contribution statement for David Velarde, as assessed from his branch:

> David Velarde independently reproduced the project's graph-network baseline and measured what fine-tuning
> contributes. Working from the team's package on his own computer, he wrote a self-contained script that builds
> every query for one held-out fold (132 pathways, 528 queries, one input wrong), fine-tunes MOTIF's last two layers
> and scoring head on the other four folds, and scores three systems on identical queries. His fine-tuned model
> reached 42.77% Recall@20 against 42.81% in the team's record, with identical hit counts in 518 of 528 queries.
> He added a comparison the record does not contain: the published MOTIF model, used without fine-tuning, reached
> 34.42%, so fine-tuning added 8.35 points on this fold (95% interval 5.25 to 11.31). His per-query output also
> shows where the remaining misses arise: 37% of hidden members never reach the candidate list. The run covers one
> fold and one seed.

A tutorial written for him on opening a stored experiment (P18, head only against layers 5–6 and head) is a Claude
document: https://claude.ai/artifact/WSjhvtK4CQgA87QWuN9bwp
