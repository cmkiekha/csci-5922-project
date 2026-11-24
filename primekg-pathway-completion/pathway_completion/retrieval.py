"""Two fixed retrieval rules over the group-masked graph and the shared candidate list.

vote: support from training pathways that overlap the clues (squared Jaccard weights).
walk: random walk with restart at each clue over proteins, pathways and functions;
      geometric mean across clues, divided by link count.
"""
import numpy as np
from scipy import sparse

from . import config as C


def rank(kg, score, allowed):
    """Allowed proteins, best first, ties broken by the project's fixed random key."""
    allowed = np.asarray(allowed)
    return allowed[np.lexsort((kg.tie[allowed], -score[allowed]))]


def walk_scores(kg, clues, m, evidence="full"):
    interactions = (kg.P > 0).astype(float)
    functions = (kg.G > 0).astype(float)
    if evidence == "no_ppi":
        interactions = sparse.csr_matrix(interactions.shape)
    if evidence == "no_functions":
        functions = sparse.csr_matrix(functions.shape)
    a = sparse.bmat([[interactions, m.T, functions], [m, None, None], [functions.T, None, None]], format="csr")
    links = np.asarray(a.sum(0)).ravel()
    transition = (a @ sparse.diags(1 / np.maximum(links, 1))).tocsr()
    n = len(kg.cand)
    start = np.zeros((transition.shape[0], len(clues)))
    start[clues, np.arange(len(clues))] = 1.0
    visits = start.copy()
    for _ in range(C.WALK_STEPS):
        visits = C.WALK_RESTART * start + (1.0 - C.WALK_RESTART) * (transition @ visits)
    per_clue = visits[:n] / np.maximum(links[:n, None], 1.0)
    return np.exp(np.log(per_clue + 1e-12).mean(1))


def retrieve(kg, clues, m, evidence="full"):
    """Rule scores for every protein and the candidate list. No hidden label is an argument."""
    overlap = np.asarray(m[:, clues].sum(1)).ravel()
    weights = (overlap / np.maximum(1, kg.sizes[kg.train] + len(clues) - overlap)) ** 2
    vote = np.asarray(m.T @ weights).ravel()
    walk = walk_scores(kg, clues, m, evidence)
    allowed = np.setdiff1d(np.arange(len(kg.cand)), clues)
    by_vote, by_walk = rank(kg, vote, allowed), rank(kg, walk, allowed)
    pool = np.union1d(by_vote[:C.POOL_PER_RULE], by_walk[:C.POOL_PER_RULE])
    rv = np.full(len(kg.cand), len(kg.cand))
    rw = rv.copy()
    rv[by_vote], rw[by_walk] = np.arange(len(by_vote)), np.arange(len(by_walk))
    rrf = 1 / (C.RRF_K + rv) + 1 / (C.RRF_K + rw)
    return dict(pool=pool, vote=vote, walk=walk, rrf=rrf, best=np.minimum(rv, rw), by_vote=rv)


def wide_pool(kg, r, excluded):
    """The WIDE_LIST eligible proteins ranked best by either rule, ties by vote rank.

    This is the ordering behind the union list, cut at a fixed length; a larger POOL_PER_RULE does not give it."""
    eligible = np.setdiff1d(np.arange(len(kg.cand)), excluded)
    key = r["best"][eligible].astype(np.int64) * (2 * len(kg.cand)) + r["by_vote"][eligible]
    return np.sort(eligible[np.argsort(key, kind="stable")][:C.WIDE_LIST])
