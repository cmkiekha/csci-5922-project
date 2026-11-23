# PrimeKG Pathway Completion

Given five proteins from a biological pathway, one of which may be wrong, rank all 10,849 proteins in a reduced PrimeKG graph so that the pathway's other recorded members land in the top 20.

The system fine-tunes the last two layers of a pretrained knowledge-graph foundation model (MOTIF) on local query graphs, and combines its score with two fixed graph rules and with counts of typed paths in the graph through a small learned scorer. All evaluation is leakage-safe: whole groups of overlapping pathways are masked and split together, every membership record of a held-out fold is deleted before anything is computed for it, cross-fitted scores never come from a model that saw the query, and 125 reserved pathways are never scored.

| Training pathways, out of fold, strict rule | Recall@20, hard input | clean input |
| --- | ---: | ---: |
| Learned rules (vote + walk) | 38.63% | |
| MOTIF, layers 5–6 + head fine-tuned | 43.66% | |
| + score combiner | 44.65% | 48.66% |
| + path evidence | 45.68% | 49.19% |
| **+ 256-candidate list (current system)** | **46.14%** | **49.75%** |

| Development pathways, version 1.0 system | Recall@20, hard input |
| --- | ---: |
| Fixed rules (vote + walk) | 41.11% |
| MOTIF, head fine-tuned | 46.29% |
| MOTIF, layers 5–6 + head fine-tuned | 47.82% |
| + score combiner | 48.85% |

The two tables are different evaluations and are not to be compared: 746 cross-fitted training pathways under the strict rule, and 134 development pathways scored by version 1.0. The current system has not been scored on development pathways.

- **Design:** [docs/Design.pdf](docs/Design.pdf) — task, architecture (what is reused from MOTIF and what is built here), components, evidence for each design decision; pages 6–8 cover what was added after version 1.0 and the next experiment.
- **Results:** [docs/Results.html](docs/Results.html) — every collected result, interactive; open it in a browser.
- **Original:** [`../alsayed_original/`](../alsayed_original/) — version 1.0 exactly as written, for comparison.

## Layout

```
pathway_completion/
  config.py      every protocol setting
  data.py        graph, overlap groups, splits, folds, query sampling, group and fold masks
  retrieval.py   vote and walk rules, candidate list, the wide list
  backbone.py    query graph, MOTIF/ULTRA loading, frozen layers, fine-tuning
  evidence.py    counts of eight kinds of path, and the scorer that reads them
  fusion.py      score combiner
  evaluate.py    Recall@20, paired overlap-group bootstrap
  pipeline.py    crossfit → extend → evaluate (and the version 1.0 replay)
  __main__.py    command line, single-query demo
tests/           software checks
data/            edges.npz (reduced PrimeKG), node_names.csv
results/recorded per-query results of the original runs: strict rule, and version 1.0
docs/            Design.pdf, Results.html
```

## Run

Linux x86_64, Python 3.12+, a C++ compiler, two CPU cores; no GPU.

```bash
./setup.sh                                  # .venv, dependencies, pinned MOTIF clone, tests
. .venv/bin/activate
python -m pathway_completion all            # about 85 minutes; writes cache/ and results/reproduced/
```

`all` runs three steps that can also be run one at a time:

| Step | Does |
| --- | --- |
| `crossfit` | for each of 15 held-out sets (one fold, or two): rebuilds the 2,984 training rows with those folds' membership records deleted, fine-tunes MOTIF and ULTRA on the remaining folds (90 runs, three seeds), scores the held-out queries, discards the rows |
| `extend` | path evidence for every scored query; for single folds also clean input and the 256-candidate list |
| `evaluate` | nested cross-fitted arms on training pathways; summaries, paired contrasts, and a per-query comparison with `results/recorded/` |

**Version 1.0 replay.** Set `STRICT = False` in `config.py`. `all` then runs `prepare`, `fit`, `crossfit`, `score`, `evaluate` under the original rule (only the query's overlap group masked) in about 25 minutes, including the development evaluation; `python -m pathway_completion demo` then works as before.

## Reproducibility

Execution is single-threaded and every order is seeded. Against the recorded runs, per query:

- **Strict rule:** retraining everything from scratch reproduces every recorded hit count exactly (107,424 of 107,424 query–seed rows: the seven cross-fitted arms, the combiner on clean input, and the path-evidence scorer on both lists and both inputs).
- **Version 1.0, training pathways:** every recorded hit count exactly (62,664 of 62,664 query–seed rows across seven arms).
- **Version 1.0, development pathways:** with the archived fine-tuned checkpoints the pipeline reproduces every recorded hit count exactly. Retraining them from scratch gives 47.78% instead of 47.82% for MOTIF and 48.84% instead of 48.85% for the final system; this small retraining drift was already documented for the original checkpoints.

Hit counts are compared, not intervals. `evaluate` prints paired intervals from this package's bootstrap seed; the original analysis of the wide list used a different seed, so docs/Results.html quotes +0.46 [+0.24, +0.71] where this package prints [+0.23, +0.70].

## What changed since version 1.0

- **Strict rule** (`config.STRICT`). Version 1.0 masked a query's overlap group; the other pathways of a held-out fold stayed in the graph during training and scoring. Now they are deleted first. Levels fall by about one point; the network's advantage over learned rules goes from +6.30 to +6.03 points [+5.23, +6.81].
- **Path evidence** (`evidence.py`, arm `motif_rules_evidence`): +1.03 points [+0.72, +1.41] over the combiner.
- **Wide list** (`retrieval.wide_pool`, arm `motif_rules_evidence_256`): the rules' ordering cut at 256 instead of the union of two top-64 lists; +0.46 points [+0.24, +0.71], nothing retrained.
- `pipeline.compare` requires every recorded query exactly once.

Experiments that were run and not adopted (evidence inside the network, a network over evidence records, a small learned retriever, a refitted scorer) are in docs/Results.html, with the code under `../primekg-research/primekg_project/pilots/`.

## Scope

Results describe recovery of recorded pathway memberships, not biological or clinical claims. Development pathways were used to compare designs; only the reserved pathways are untouched.

## Acknowledgements

- PrimeKG: Chandak, Huang and Zitnik, *Building a knowledge graph to enable precision medicine*, Scientific Data 10, 67 (2023). The reduced graph in `data/` derives from it; keep the dataset's and its sources' terms when redistributing.
- MOTIF: Huang et al., *How Expressive are Knowledge Graph Foundation Models?*, ICML 2025; code and checkpoints from https://github.com/HxyScotthuang/MOTIF at commit `30b2ff3c`, cloned by `setup.sh` under its own licence.
- ULTRA: Galkin et al., *Towards Foundation Models for Knowledge Graph Reasoning*, ICLR 2024.
- Degree-weighted path counts: Himmelstein et al., *Systematic integration of biomedical knowledge prioritizes drugs for repurposing*, eLife 6, e26726 (2017).
