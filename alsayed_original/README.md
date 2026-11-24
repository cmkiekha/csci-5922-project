# PrimeKG Pathway Completion

Given five proteins from a biological pathway, one of which may be wrong, rank all 10,849 proteins in a reduced PrimeKG graph so that the pathway's other recorded members land in the top 20.

The system fine-tunes the last two layers of a pretrained knowledge-graph foundation model (MOTIF) on local query graphs, and combines its score with two fixed graph rules through a small learned combiner. All evaluation is leakage-safe: whole groups of overlapping pathways are masked and split together, cross-fitted scores never come from a model that saw the query, and 125 reserved pathways are never scored.

| Development pathways, hard input | Recall@20 |
| --- | ---: |
| Fixed rules (vote + walk) | 41.11% |
| MOTIF, head fine-tuned | 46.29% |
| MOTIF, layers 5–6 + head fine-tuned | 47.82% |
| **+ score combiner (final system)** | **48.85%** |

- **Design:** [docs/Design.pdf](docs/Design.pdf) — task, architecture (what is reused from MOTIF and what is built here), components, evidence for each design decision.
- **Results:** [docs/Results.html](docs/Results.html) — every collected result, interactive; open it in a browser.

## Layout

```
pathway_completion/
  config.py      every protocol setting
  data.py        graph, overlap groups, splits, folds, query sampling, group mask
  retrieval.py   vote and walk rules, candidate list
  backbone.py    query graph, MOTIF/ULTRA loading, frozen layers, fine-tuning
  fusion.py      score combiner
  evaluate.py    Recall@20, paired overlap-group bootstrap
  pipeline.py    prepare → fit → score → evaluate
  __main__.py    command line, single-query demo
tests/           software checks
data/            edges.npz (reduced PrimeKG), node_names.csv
results/recorded per-query results of the original runs
docs/            Design.pdf, Results.html
```

## Run

Linux x86_64, Python 3.12+, a C++ compiler, two CPU cores; no GPU.

```bash
./setup.sh                                  # .venv, dependencies, pinned MOTIF clone, tests
. .venv/bin/activate
python -m pathway_completion all            # about 21 minutes; writes cache/ and results/reproduced/
python -m pathway_completion demo           # top 20 for one development query
```

`all` runs four steps that can also be run one at a time:

| Step | Does |
| --- | --- |
| `prepare` | queries, candidate lists, query graphs and frozen backbone layers (2,984 training, 1,608 development queries) |
| `fit` | 96 fine-tuning runs: all training pathways, one fold held out, two folds held out; MOTIF and ULTRA; three seeds |
| `score` | every query scored only by models that never saw it |
| `evaluate` | nested cross-fitted arms on training pathways and the development evaluation; summaries, paired contrasts, and a per-query comparison with `results/recorded/` |

## Reproducibility

Execution is single-threaded and every order is seeded. Against the recorded runs, per query:

- **Training pathways:** retraining everything from scratch reproduces every recorded hit count exactly, backbones and combiners alike (62,664 of 62,664 query–seed rows across seven arms).
- **Development pathways:** with the archived fine-tuned checkpoints the pipeline reproduces every recorded hit count exactly. Retraining them from scratch gives 47.78% instead of 47.82% for MOTIF and 48.84% instead of 48.85% for the final system; this small retraining drift was already documented for the original checkpoints.

## Scope

Results describe recovery of recorded pathway memberships, not biological or clinical claims. Development pathways were used to compare designs; only the reserved pathways are untouched.

## Acknowledgements

- PrimeKG: Chandak, Huang and Zitnik, *Building a knowledge graph to enable precision medicine*, Scientific Data 10, 67 (2023). The reduced graph in `data/` derives from it; keep the dataset's and its sources' terms when redistributing.
- MOTIF: Huang et al., *How Expressive are Knowledge Graph Foundation Models?*, ICML 2025; code and checkpoints from https://github.com/HxyScotthuang/MOTIF at commit `30b2ff3c`, cloned by `setup.sh` under its own licence.
- ULTRA: Galkin et al., *Towards Foundation Models for Knowledge Graph Reasoning*, ICLR 2024.
