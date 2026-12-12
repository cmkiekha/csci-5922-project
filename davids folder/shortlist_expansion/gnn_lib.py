"""Helpers for step2_gnn_on_shortlist.py. A module (not notebook cells) so Windows worker processes can import it.

`build_row` is the team's `pipeline.build_row` line for line, except for one thing: the candidate list is the
two rules' ordering (`retrieval.wide_pool`'s ordering) cut at SIZE proteins instead of the union of two top-64
lists. Clues, decoy, masking, query graph, frozen MOTIF layers and labels are built exactly as in the baseline.
"""
import io
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import torch

import shortlist_lib as S  # puts the team package on the path
from shortlist_lib import C, data, retrieval, log  # noqa: F401
from pathway_completion import backbone as B  # noqa: E402
from pathway_completion.evaluate import recall_at_k, interval  # noqa: E402,F401

warnings.filterwarnings("ignore", message="Sparse CSR tensor support is in beta")
_STATE = {}


def candidate_list(kg, r, excluded, size):
    """The team's wide-list ordering (best rank by vote or walk, ties by vote rank), cut at `size`.
    size 0 = the baseline's own list (top 64 by vote + top 64 by walk), to check this script reproduces it."""
    if size == 0:
        return r["pool"]
    eligible = np.setdiff1d(np.arange(len(kg.cand)), excluded)
    key = r["best"][eligible].astype(np.int64) * (2 * len(kg.cand)) + r["by_vote"][eligible]
    return np.sort(eligible[np.argsort(key, kind="stable")][:size])


def build_row(kg, models, u, draw, held, size):
    q = data.make_query(kg, u, draw, "hard")
    m = kg.masked_membership(u, held)
    r = retrieval.retrieve(kg, q.clues, m, "full")
    pool = candidate_list(kg, r, q.excluded, size)
    graph = B.query_graph(kg, np.r_[q.clues, pool], m, evidence="full")
    adj = B.adjacencies(graph)
    visible = ~np.isin(pool, q.excluded)
    return dict(path=int(kg.ids[u]), group=int(kg.groups[u]), draw=draw, condition="hard", clues=q.clues, pool=pool,
                visible=visible, target=np.isin(pool, q.truth) & visible, den=q.hidden,
                vote=r["vote"][pool], walk=r["walk"][pool], rrf=r["rrf"][pool], adj=adj,
                views={name: B.frozen_view(model, graph, adj, name) for name, model in models.items()})


def _init():
    warnings.filterwarnings("ignore", message="Sparse CSR tensor support is in beta")
    torch.set_num_threads(1)
    _STATE.update(kg=data.load(), motif=B.load_backbone("motif"))


def _build(job):
    u, draw, held, size = job
    buf = io.BytesIO()  # plain bytes cross the process boundary safely on Windows
    torch.save(build_row(_STATE["kg"], {"motif": _STATE["motif"]}, u, draw, held, size), buf)
    return buf.getvalue()


def build_rows(jobs, workers):
    if workers <= 1:
        _init()
        return [_collect(i, len(jobs), _build(j)) for i, j in enumerate(jobs)]
    # Windows workers re-run the main script unless it is hidden from them (no __main__ guard in cell scripts).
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
