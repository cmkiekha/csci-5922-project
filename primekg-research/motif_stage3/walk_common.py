"""Graph, clue sampling and walk code shared by P9 and P10.

Needs the replication package's pilot/common.py and pilot/edges.npz. P7 keeps its own
copy of this code so that its recorded run can be repeated from one file.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

import numpy as np
from scipy import sparse

RESTART = 0.5  # as in P7: fixed before any run on PrimeKG, not tuned
STEPS = 20     # (1 - RESTART) ** 20 is below 1e-6, so the walk has converged
DEV_REP = 9    # the clue draw the first pilot used for development pathways


def load_package(rep_dir: Path) -> ModuleType:
    """The replication package's own module, which defines graph, split, sampling and vote."""
    sys.path.insert(0, str(rep_dir / "pilot"))
    import common as pk  # loads pilot/edges.npz
    return pk


def build_transition(pk: ModuleType) -> tuple[sparse.csr_matrix, np.ndarray]:
    """Column-stochastic walk matrix over proteins, training pathways and molecular functions."""
    interactions = (pk.P > 0).astype(np.float64)
    membership = (pk.mem_train > 0).astype(np.float64)  # training pathways only
    functions = (pk.G > 0).astype(np.float64)
    adjacency = sparse.bmat([[interactions, membership.T, functions],
                             [membership, None, None],
                             [functions.T, None, None]], format="csr")
    links = np.asarray(adjacency.sum(0)).ravel()
    return (adjacency @ sparse.diags(1.0 / np.maximum(links, 1.0))).tocsr(), links


def annotation_bin(count: np.ndarray) -> np.ndarray:
    return np.floor(np.log2(1 + count)).astype(int)


def episode(pk: ModuleType, u: int, condition: str, rep: int) -> tuple[np.ndarray, int, np.ndarray, np.ndarray]:
    """Clues, position of the replaced clue (-1 if none), proteins set aside, recorded members.

    Follows extract.py, so that rep = DEV_REP gives the queries the first pilot scored.
    """
    members5, replacement, truth = pk.sample(u, rep)
    if condition == "hard":
        delta = (np.abs(pk.bindegree - pk.bindegree[members5[-1]])
                 + np.abs(annotation_bin(pk.gn) - annotation_bin(pk.gn[members5[-1]])))
        delta[truth] = 999
        rng = np.random.default_rng([581, int(pk.ids[u]), rep])
        replacement = int(rng.choice(np.flatnonzero(delta == delta.min())))
    clues = members5 if condition == "clean" else np.r_[members5[:4], replacement]
    order = np.random.default_rng([763, int(pk.ids[u]), rep]).permutation(5)
    replaced = -1 if condition == "clean" else int(np.flatnonzero(order == 4)[0])
    return clues[order], replaced, np.r_[members5, replacement], truth


def clue_wise_walks(transition: sparse.csr_matrix, links: np.ndarray, n: int, clues: np.ndarray) -> np.ndarray:
    """Visit rate of every protein for a walk restarting at each clue, divided by link count."""
    start = np.zeros((transition.shape[0], len(clues)))
    start[clues, np.arange(len(clues))] = 1.0
    visits = start.copy()
    for _ in range(STEPS):
        visits = RESTART * start + (1.0 - RESTART) * (transition @ visits)
    return visits[:n] / np.maximum(links[:n, None], 1.0)


def geometric_mean(per_clue: np.ndarray) -> np.ndarray:
    return np.exp(np.log(per_clue + 1e-12).mean(1))


def rank_candidates(pk: ModuleType, score: np.ndarray, set_aside: np.ndarray) -> np.ndarray:
    """All scoreable candidates, best first; ties broken by the first pilot's random stream."""
    allowed = np.ones(len(pk.cand), bool)
    allowed[set_aside] = False
    index = np.flatnonzero(allowed)
    return index[np.lexsort((pk.tie[index], -score[index]))]
