"""Re-score P37's fold-0 lists through the pilot's own scoring code with a chosen frozen ranker.

Review check, not part of the delivered pilot. No model is fitted. The ranker is whatever
P35_CACHE_DIR holds: the delivered weights (restored by tools/restore_ranker.py) or the
repository's recorded fold-0 system (imported by P35/import_reference.py).

    python replay_check.py <package> baseline <output directory> [part] [parts]
        rule-selected lists only, every fold-0 query, three seeds
    python replay_check.py <package> shard <shard 0-11>
        the pilot's evaluate_chunk for one of its twelve shards, all five selectors;
        reads the retriever weights from P37_CACHE_DIR and writes eval_<shard> files there
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "P35"), str(HERE)]

# P35/omission.py imports a module named `analyse`. Inside the repository that name resolves to
# pilots/P33/analyse.py, which the P33 and P34 imports place earlier on the path, and the import
# fails. Loading P35's own file under that name first lets the delivered code run unedited.
_spec = importlib.util.spec_from_file_location("analyse", HERE.parent / "P35" / "analyse.py")
sys.modules["analyse"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["analyse"])

import numpy as np
import pandas as pd
import torch

import evaluate as E
from retriever import SEEDS, data, episode, incidence, ordering, retrieval


def baseline(out: Path, part: int, parts: int) -> None:
    torch.set_num_threads(1)
    kg = data.load()
    paths = np.sort(kg.train[kg.train_fold == 0])
    frozen = E.load_reference()
    rows, lists = [], []
    for n, u in enumerate(paths[part::parts]):
        m = incidence(kg, u)
        for draw, condition in E.queries_for_path():
            clues, excluded, hidden = episode(kg, u, draw, condition)
            rule = retrieval.retrieve(kg, clues, m)
            ranked = E.rank_list(kg, clues, m, rule, ordering(kg, rule, excluded)[:256], SEEDS, frozen)
            for seed in SEEDS:
                rows.append(dict(path=int(kg.ids[u]), draw=draw, condition=condition, seed=seed, den=len(hidden),
                                 hits=int(np.isin(ranked[seed][:20], hidden).sum())))
                lists.append(ranked[seed].astype("int16"))
        print(f"part {part}: {n + 1} pathways", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f"replay_{part}.npz", ranking=np.stack(lists))
    pd.DataFrame(rows).to_csv(out / f"replay_{part}.csv", index=False)


if __name__ == "__main__":
    if sys.argv[2] == "baseline":
        baseline(Path(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 0, int(sys.argv[5]) if len(sys.argv) > 5 else 1)
    elif sys.argv[2] == "shard":
        E.evaluate_chunk(int(sys.argv[3]))
    else:
        raise ValueError(sys.argv[2])
