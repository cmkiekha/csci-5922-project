# Findings brief

**Start with `PrimeKG_Findings_Brief.pdf`.** Four pages: the question, the test, three results with figures,
one table, what is not established, and what comes next. It states the position on 21 November 2026, after
experiment P27b.

Everything else in this folder exists so that a reader can check the brief or rebuild it.

| File | What it is |
| --- | --- |
| `PrimeKG_Findings_Brief.pdf` | The brief. |
| `tables/` | Eight small result tables, exact copies of files written by experiments P26, P27a and P27b. |
| `brief_numbers.py` | Derives every number quoted in the brief from `tables/` and prints where each one comes from. |
| `make_figures.py` | Draws Figures 2 to 4 from `tables/` into `figures/`. |
| `PrimeKG_Findings_Brief.tex`, `numbers.tex` | The source of the brief. The text takes its numbers from `numbers.tex`, which `brief_numbers.py` writes. |

## Check the numbers (one minute)

Needs Python 3 with pandas. No model, graph or GPU.

```bash
python brief_numbers.py
```

It prints 34 lines, one per number in the brief, each with the table it was read from. Inside the repository
it first confirms that the files in `tables/` are byte-for-byte copies of the experiments' own result files.

## Rebuild the brief

Needs matplotlib and a LaTeX installation with `latexmk`.

```bash
python brief_numbers.py
python make_figures.py
latexmk -pdf PrimeKG_Findings_Brief.tex
```

## What the brief does not contain

The experiments themselves: plans committed before each run, code, per-query result files and independent
rechecks. They are in `../primekg_project/pilots/P26`, `P27a` and `P27b`. The one-page running summary is
`../CURRENT_FINDINGS.md`. Rerunning an experiment needs the PrimeKG data, the pretrained MOTIF checkpoint and
about an hour on a CPU; start from that experiment's `EXPERIMENT_PLAN.md`.

## Scope

Development evidence from 746 training pathways with held-out folds. The 125 reserved pathways have not been
scored. A path in the graph is a traceable database record, not a verified biological mechanism.
