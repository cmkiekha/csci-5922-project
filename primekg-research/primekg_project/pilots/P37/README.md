# Whole graph retrieval by pathway set completion

The [protocol](PROTOCOL.md) was committed before model fitting. The training unit is a pathway represented by a set of proteins. The model sends messages from the supplied proteins to permitted training pathways, then to the entire protein population. The experimental intervention changes which 256 candidates reach the same P31-B ranker.

## Reproduction

Use the pinned PrimeKG CPU environment and the strict package at the repository root. P37 uses the reconstructed P35 fold-0 baseline, including its saved ordinary query ranks, for its archive comparison. Recreate those caches first using the P35 instructions if needed. Point P35_CACHE_DIR to the exact reconstructed P35 cache used in the report; selecting a different frozen reference changes the study.

```sh
p=primekg-research/primekg_project/pilots/P37
python "$p/run.py" primekg-pathway-completion --workers 3
python "$p/check_model.py" primekg-pathway-completion
python "$p/diagnostics.py" primekg-pathway-completion
```

Use a fresh P37_CACHE_DIR and P37_RESULTS_DIR for a changed configuration. Run from one launcher per cache. Eight deterministic preparation shards, six fits and twelve evaluation shards can be resumed using the completed stage files. Each row of queries.csv.gz maps to the same row in rankings.npz, containing all 256 candidate indices in frozen-ranker order. Recover original node IDs with kg.cand[indices]. Architectural weights retain their seed, mode and training loss history. The named protein table uses the project's node-name map. All reported membership labels come from the fixed benchmark.

Scores, contrasts, seed-level results and integrity checks are in the results folder. Query-level tables, complete ranked arrays, all six trained checkpoints and per-pathway outcomes are delivered in the accompanying research archive.

## Supplemental teacher qualification

After P37 scoring, run `python "$p/teacher.py" primekg-pathway-completion` to reproduce the separately registered privileged-clue study. The study uses a common union of candidates, with all four possible extra inputs removed from all three conditions. The file TEACHER_PROTOCOL.md describes this exploratory comparison. The common pool and denominators differ from the primary study.
