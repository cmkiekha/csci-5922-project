# Three-minute talk, 2 December 2026

| File | Content |
|---|---|
| `Traceable_Evidence_3min_Talk.pptx` | Seven timed slides, a thank-you slide and five backup slides, in the look of the October deck. Slide 4 is Figure 2 of the manuscript in four builds. The script is in the speaker notes. |
| `TALK_SCRIPT.md` | The same script with timings and word counts (415 words). |
| `build_talk.js` | Generator for both files. Every number on the slides is in `primekg-pathway-completion/results/paper/PC-STRICT-V1/paper_numbers.csv`. |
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
