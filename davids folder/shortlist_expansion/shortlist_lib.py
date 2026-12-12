"""Candidate generation ("shortlist") experiments for pathway completion.

The team package is imported unchanged. Nothing here reads a hidden label: every rule sees only the five clues
and the masked training memberships `m` (the query's overlap group and, under the strict rule, the whole held-out
fold are deleted from `m` before any rule runs). Labels are used only afterwards, to measure coverage.

Shortlist = the N proteins ranked best by ANY of the chosen rules (each protein's best rank across rules, ties
broken by vote rank, then by the project's fixed random key). With rules {vote, walk} this is exactly the team's
`retrieval.wide_pool` ordering, and its first ~117 proteins are the baseline's candidate list.

Rules
  vote   training pathways that overlap the clues vote for their members (team rule)
  walk   random walk with restart from each clue (team rule)
  ppi    direct protein interactions with the clues, degree-normalised (new)
  *4     the same rule run on the 4 clues that look most like each other, i.e. the guessed decoy left out (new)
"""
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
PACKAGE = Path(os.environ.get("PATHWAY_PACKAGE", HERE.parents[1]))
if str(PACKAGE) not in sys.path:
    sys.path.insert(0, str(PACKAGE))

from pathway_completion import config as C, data, retrieval  # noqa: E402


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------
def walk_per_clue(kg, clues, m):
    """The team's walk (same graph, restart, steps), but kept per clue: array [protein, clue]."""
    interactions = (kg.P > 0).astype(float)
    functions = (kg.G > 0).astype(float)
    a = sparse.bmat([[interactions, m.T, functions], [m, None, None], [functions.T, None, None]], format="csr")
    links = np.asarray(a.sum(0)).ravel()
    transition = (a @ sparse.diags(1 / np.maximum(links, 1))).tocsr()
    n = len(kg.cand)
    start = np.zeros((transition.shape[0], len(clues)))
    start[clues, np.arange(len(clues))] = 1.0
    visits = start.copy()
    for _ in range(C.WALK_STEPS):
        visits = C.WALK_RESTART * start + (1.0 - C.WALK_RESTART) * (transition @ visits)
    return visits[:n] / np.maximum(links[:n, None], 1.0)


def vote_scores(kg, clues, m):
    """The team's vote rule (copied from retrieval.retrieve so it can run on any subset of clues)."""
    overlap = np.asarray(m[:, clues].sum(1)).ravel()
    weights = (overlap / np.maximum(1, kg.sizes[kg.train] + len(clues) - overlap)) ** 2
    return np.asarray(m.T @ weights).ravel()


def ppi_scores(kg, clues):
    """Sum over clues of interaction / sqrt(degree of clue * degree of candidate)."""
    deg = np.maximum(np.asarray((kg.P > 0).sum(1)).ravel(), 1)
    p = (kg.P[clues] > 0).astype(float)
    return np.asarray((sparse.diags(1 / np.sqrt(deg[clues])) @ p).sum(0)).ravel() / np.sqrt(deg)


def guess_decoy(kg, clues, per_clue):
    """Position of the clue the other four reach least by the walk (sum of logs). Uses no label."""
    lw = np.log(per_clue[clues] + 1e-12)  # [clue i as target, walk from clue j]
    np.fill_diagonal(lw, 0.0)
    support = lw.sum(1) + lw.sum(0)       # reached by the others + reaches the others
    return int(np.argmin(support))


def all_rules(kg, clues, m):
    """Every rule's score for every protein, plus the decoy guess."""
    per_clue = walk_per_clue(kg, clues, m)
    d = guess_decoy(kg, clues, per_clue)
    keep = np.delete(np.arange(len(clues)), d)
    geo = lambda x: np.exp(np.log(x + 1e-12).mean(1))  # noqa: E731
    s = dict(vote=vote_scores(kg, clues, m), walk=geo(per_clue), ppi=ppi_scores(kg, clues))
    s.update(vote4=vote_scores(kg, clues[keep], m), walk4=geo(per_clue[:, keep]), ppi4=ppi_scores(kg, clues[keep]))
    return s, d


# Candidate-generation methods: which rules are merged by best rank.
METHODS = {
    "vote+walk (team rules)": ("vote", "walk"),
    "vote+walk, decoy dropped": ("vote4", "walk4"),
    "vote+walk, both clue sets": ("vote", "walk", "vote4", "walk4"),
    "vote+walk+ppi": ("vote", "walk", "ppi"),
    "vote+walk+ppi, decoy dropped": ("vote4", "walk4", "ppi4"),
}


def ranking(kg, scores, rules, clues):
    """All non-clue proteins by best rank across `rules` (ties: vote rank, then the fixed key)."""
    allowed = np.setdiff1d(np.arange(len(kg.cand)), clues)
    big = len(kg.cand)
    ranks = []
    for r in rules:
        rk = np.full(big, big)
        rk[retrieval.rank(kg, scores[r], allowed)] = np.arange(len(allowed))
        ranks.append(rk)
    best = np.min(ranks, 0)
    vote_rank = np.full(big, big)
    vote_rank[retrieval.rank(kg, scores["vote"], allowed)] = np.arange(len(allowed))
    return allowed[np.lexsort((kg.tie[allowed], vote_rank[allowed], best[allowed]))]


def shortlist(kg, scores, rules, n, clues):
    """The top n of `ranking`, as sorted protein ids (the form the team's candidate lists use)."""
    return np.sort(ranking(kg, scores, rules, clues)[:n])
