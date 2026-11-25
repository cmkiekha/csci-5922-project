# Manuscript, NeurIPS 2026 template

Upload this folder to Overleaf as a zip (New project, Upload project). Compile `main.tex` with pdfLaTeX.

- `main.tex`: the paper. The main text is nine pages; references and five appendices follow.
- `tables/` and `figures/contrasts.tex` are generated from the repository's result files by
  `primekg-research/manuscript/make_tables.py`. Change numbers there, not by hand:
  `python -I primekg-research/manuscript/make_tables.py primekg-pathway-completion primekg-research/primekg_project/pilots`
- `figures/task.tex` (data and task, three panels), `architecture.tex` (the system by origin) and `evidence.tex` (the deletion test and its result) are TikZ sources; `figure_style.tex` holds their shared colors and styles.
- `neurips_2026.sty` and `checklist.tex` are the official template files. The style is loaded with the
  `preprint` option, which shows the authors. The checklist is included but not appended; see the end of `main.tex`.

## Revision of 24 November 2026

Made in response to an external review of the first draft (stored in `../review_sources/`), with each point checked
against the result files. `../REVISION_NOTES.md` records which recommendations were taken, changed, or declined.

- Title, three authors, and a corrected abstract sentence on the deletion test (three records: 94% against 14%).
- Related work reduced to two paragraphs; DIAMOnD and Graph-JEPA cited.
- Table 1 rebuilt as nested additions with the candidate count; the architecture figure redrawn in three stages
  with the training role of each part.
- Detail moved to appendices: provenance table, path types, deletion procedure, equations, full control tables,
  negative results, and the exploratory single-fold pilots.
- Items marked `TODO` in `main.tex`: funding and AI model names and versions, both in the acknowledgments block.

Later rounds on the same day (figures, state of the art, new references) are recorded in `../REVISION_NOTES.md`.

## Checking the numbers

Every reported result is recorded in `primekg-pathway-completion/results/paper/PC-STRICT-V1/paper_numbers.csv` with the
file and row it was read from. After any change to the text or tables, run
`python -I primekg-research/manuscript/check_paper_numbers.py primekg-pathway-completion primekg-research/primekg_project/pilots`;
it confirms that each recorded number and interval appears in the manuscript as printed.
