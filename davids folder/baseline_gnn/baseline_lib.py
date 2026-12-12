"""Helpers for run_baseline.py. Kept in a module so Windows worker processes can import them
(functions defined inside a notebook/interactive kernel cannot be sent to worker processes)."""
import io
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1]  # repository root, which holds pathway_completion/
if str(PACKAGE) not in sys.path:
    sys.path.insert(0, str(PACKAGE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

from pathway_completion import backbone as B, config as C, data  # noqa: E402
from pathway_completion.evaluate import recall_at_k  # noqa: E402
from pathway_completion.pipeline import build_row  # noqa: E402

warnings.filterwarnings("ignore", message="Sparse CSR tensor support is in beta")
_STATE = {}


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def _init():
    warnings.filterwarnings("ignore", message="Sparse CSR tensor support is in beta")
    torch.set_num_threads(1)
    _STATE.update(kg=data.load(), motif=B.load_backbone("motif"))


def _build(job):
    u, draw, held = job
    buf = io.BytesIO()  # plain bytes cross the process boundary safely on Windows
    torch.save(build_row(_STATE["kg"], {"motif": _STATE["motif"]}, u, draw, "hard", held), buf)
    return buf.getvalue()


def build_rows(jobs, workers):
    """Query rows: clues, candidate list, rule scores, query graph and MOTIF's frozen first four layers."""
    if workers <= 1:
        _init()
        return [_collect(i, len(jobs), _build(j)) for i, j in enumerate(jobs)]
    # On Windows, worker processes re-run the main script unless it is hidden from them. The script is
    # written as notebook cells (no `if __name__ == "__main__"` guard), so hide it while workers start.
    main = sys.modules["__main__"]
    saved = main.__dict__.pop("__file__", None)
    try:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init) as ex:
            return [_collect(i, len(jobs), b) for i, b in enumerate(ex.map(_build, jobs, chunksize=8))]
    finally:
        if saved is not None:
            main.__file__ = saved


def _collect(i, n, blob):
    if (i + 1) % 250 == 0:
        log(f"  built {i + 1} of {n} query graphs")
    return torch.load(io.BytesIO(blob), weights_only=False)


def hits(score, row, kg):
    vis = np.flatnonzero(row["visible"])
    return recall_at_k(np.asarray(score)[vis], kg.tie[row["pool"][vis]], row["target"][vis], row["den"])


def describe(kg):
    z = np.load(C.EDGES)
    return {
        "proteins (candidate answers)": len(kg.cand),
        "eligible pathways (10-100 members)": len(kg.ids),
        "training / development / reserved pathways": f"{len(kg.train)} / {len(kg.dev)} / {len(kg.reserved)}",
        "protein-pathway membership links": len(z["pathway_protein"]),
        "protein-protein interaction links": len(z["protein_protein"]),
        "protein-function links": len(z["molfunc_protein"]),
    }


def example(kg, rows, net):
    """One worked query: the inputs, and the fine-tuned model's top 20 with hits marked."""
    names = pd.read_csv(C.NAMES).set_index("index").name
    row = max(rows, key=lambda r: (r["draw"] == C.TRAIN_DRAWS[0], -abs(r["den"] - 15)))
    u = int(np.flatnonzero(kg.ids == row["path"])[0])
    q = data.make_query(kg, u, row["draw"], "hard")
    with torch.no_grad():
        score = net(row).numpy()
    vis = np.flatnonzero(row["visible"])
    top = vis[np.lexsort((kg.tie[row["pool"][vis]], -score[vis]))[:C.TOP_K]]
    print(f"Worked example  pathway: {names[row['path']]}")
    print("    input: " + ", ".join(names[kg.cand[p]] + (" [DECOY]" if i == q.replaced else "") for i, p in enumerate(row["clues"])))
    print(f"    {row['den']} hidden members; {int(row['target'].sum())} of them are on the {len(row['pool'])}-protein candidate list")
    print(f"    top 20 predicted links ({int(row['target'][top].sum())} correct, marked *):")
    print("    " + ", ".join(names[kg.cand[row["pool"][j]]] + ("*" if row["target"][j] else "") for j in top))
