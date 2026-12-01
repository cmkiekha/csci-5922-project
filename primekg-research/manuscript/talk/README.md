# Three-minute talk, 2 December 2026

| File | Content |
|---|---|
| `Traceable_Evidence_3min_Talk.pptx` | Seven slides for the talk and three backup slides, in the look of the October deck. The script is in the speaker notes. |
| `TALK_SCRIPT.md` | The same script with timings and word counts. |
| `build_talk.js` | Generator for both files. Every number on the slides is in `primekg-pathway-completion/results/paper/PC-STRICT-V1/paper_numbers.csv`. |
| `assets/` | Background images taken from the October deck. |

To rebuild: `node build_talk.js <pptx skill directory> assets Traceable_Evidence_3min_Talk.pptx TALK_SCRIPT.md`.
The generator needs `pptxgenjs` and the `apply_theme.js` script of the pptx skill.

The state-of-the-art statement and the longer answer on the choice of MOTIF are in `../TALK_NOTES.md`.
