# Manuscript, NeurIPS 2026 template

Upload this folder to Overleaf as a zip (New project, existing project). Compile `main.tex` with pdfLaTeX.

- `main.tex`: the paper. The abstract, the introduction and Sections 4.1 to 4.3 are new; the other sections are
  carried over from the IEEE draft, converted to a single column, with internal experiment codes removed.
- `tables/` and `figures/contrasts.tex` are generated from the repository's result files by
  `primekg-research/manuscript/make_tables.py`. Change numbers there, not by hand.
- `figures/task.tex`, `architecture.tex`, `evidence.tex` and `figure_style.tex` are the TikZ sources from the IEEE draft.
- `neurips_2026.sty` and `checklist.tex` are the official template files. The style is loaded with the
  `preprint` option, which shows the author. The checklist is included but not appended; see the end of `main.tex`.
