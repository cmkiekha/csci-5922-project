# Working in this repository

This is a small, finished research codebase. Keep it that way.

## Rules

- **Be surgical.** Change the fewest lines that solve the problem. Never rewrite a file, rename modules or reorganise the layout unless explicitly asked.
- **No overengineering.** No new abstractions, base classes, plugin systems, config frameworks or wrappers for one call site. A plain function beats a class; a constant in `config.py` beats a new option.
- **Stay concise.** No filler comments, no docstrings that restate the code, no banners, no emoji, no summaries of what you just did in the code.
- **One source of truth.** Protocol settings live only in `pathway_completion/config.py`. Do not duplicate constants, copy functions between modules or add a second version of anything (`*_v2`, `*_new`, `*_old`).
- **Add, don't fork.** A new experiment is a new arm in `pipeline.py` (`CROSSVAL_ARMS` / `DEV_PAIRS`), not a new script.
- **Ask before** adding a dependency, a new top-level file or a new document.

## Scientific guardrails (do not weaken)

- Reserved pathways (`kg.reserved`) are never scored. Development pathways are scored only by `pipeline.development`.
- Every query's whole overlap group is masked before retrieval and graph construction (`kg.masked_membership`).
- Cross-fitted scores come from models that never saw the query's fold; nested estimates also keep the combiner's outer fold unseen.
- Results are compared paired, by pathway, with the overlap-group bootstrap in `evaluate.py`. Report nulls; do not pick seeds.

## Layout

```
pathway_completion/  config · data · retrieval · backbone · fusion · evaluate · pipeline · __main__
tests/               software checks (python -m pytest -q tests)
data/                reduced PrimeKG graph and node names
results/recorded/    results of the original runs (read by docs/Results.html)
docs/                Design.pdf, Results.html
upstream/, cache/    pinned MOTIF clone and regenerated caches (not versioned)
```

## Before finishing

Run `python -m pytest -q tests`. If you touched the pipeline, rerun the affected step and check that `results/reproduced/` still matches `results/recorded/` (see README).
