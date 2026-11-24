"""Reduced PrimeKG graph, pathway splits, cross-fitting folds and query sampling."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from sklearn.model_selection import GroupShuffleSplit

from . import config as C


class PrimeKG:
    """Proteins (candidates), pathways, protein interactions (P) and molecular functions (G).

    Pathway indices refer to the eligible pathways; protein indices to `cand`.
    `train`, `dev` and `reserved` are disjoint by overlap group. Reserved pathways are never scored.
    """

    def __init__(self, path=C.EDGES):
        z = np.load(path)
        links = z["pathway_protein"]
        self.cand = np.unique(links[:, 0])
        labels = np.unique(links[:, 1])
        member = sparse.csr_matrix(
            (np.ones(len(links), dtype=np.int32),
             (np.searchsorted(labels, links[:, 1]), np.searchsorted(self.cand, links[:, 0]))),
            shape=(len(labels), len(self.cand)))
        size = np.asarray(member.sum(1)).ravel()
        eligible = (size >= C.PATHWAY_SIZE[0]) & (size <= C.PATHWAY_SIZE[1])
        self.member, self.ids, self.sizes = member[eligible], labels[eligible], size[eligible]

        # Overlap groups: connected components of pathways with Jaccard overlap >= 0.5.
        common = (self.member @ self.member.T).tocoo()
        union = self.sizes[common.row] + self.sizes[common.col] - common.data
        keep = common.data >= C.OVERLAP * union
        n = len(self.ids)
        _, self.groups = connected_components(
            sparse.csr_matrix((keep[keep], (common.row[keep], common.col[keep])), shape=(n, n)), directed=False)

        train, other = next(GroupShuffleSplit(1, test_size=0.3, random_state=C.SPLIT_SEEDS[0]).split(self.ids, groups=self.groups))
        dev, reserved = next(GroupShuffleSplit(1, test_size=0.5, random_state=C.SPLIT_SEEDS[1]).split(other, groups=self.groups[other]))
        self.train, self.dev, self.reserved = train, other[dev], other[reserved]
        assert not set(self.groups[self.train]) & set(self.groups[self.dev])
        assert not set(self.groups[self.reserved]) & set(self.groups[np.r_[self.train, self.dev]])

        # Protein interactions over candidates (degree counted on the full interaction graph).
        e = z["protein_protein"]
        e = e[e[:, 0] != e[:, 1]]
        big = max(e.max(), self.cand.max()) + 1
        P = sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(big, big))
        P = P + P.T
        self.degree = np.asarray(P.sum(1)).ravel()[self.cand]
        self.P = P[self.cand][:, self.cand].tocsr()

        go = z["molfunc_protein"]
        go = go[np.isin(go[:, 0], self.cand)]
        terms, term_index = np.unique(go[:, 1], return_inverse=True)
        self.G = sparse.csr_matrix((np.ones(len(term_index)), (np.searchsorted(self.cand, go[:, 0]), term_index)),
                                   shape=(len(self.cand), len(terms)))
        self.n_functions = np.asarray(self.G.sum(1)).ravel()

        self.mem_train = self.member[self.train].astype(np.float32)
        self.tie = np.random.default_rng(85511).random(len(self.cand))  # fixed tie-break for every ranking
        self.folds = self._folds()
        self.train_fold = np.array([self.folds[int(u)] for u in self.train])

    def _folds(self):
        """Training pathway -> fold, assigning whole overlap groups by a fixed hash."""
        order = sorted(np.unique(self.groups[self.train]), key=lambda g: hashlib.sha256(f"P24-fold:{int(g)}".encode()).hexdigest())
        fold_of_group = {int(g): i % C.FOLDS for i, g in enumerate(order)}
        return {int(u): fold_of_group[int(self.groups[u])] for u in self.train}

    def masked_membership(self, u, held=()):
        """Training memberships with the query's whole overlap group removed (no near-copy shortcut).

        Under the strict rule every pathway in a held-out fold is removed as well."""
        allowed = self.groups[self.train] != self.groups[u]
        if C.STRICT and held:
            allowed &= ~np.isin(self.train_fold, held)
        m = self.mem_train.multiply(allowed[:, None]).tocsr()
        m.eliminate_zeros()
        return m


@lru_cache(maxsize=1)
def load():
    return PrimeKG()


@dataclass
class Query:
    u: int               # pathway index
    draw: int
    clues: np.ndarray    # five supplied proteins, in presentation order
    replaced: int        # position of the substituted protein, -1 for clean input
    excluded: np.ndarray # proteins never scored: the five drawn members and the substitute
    truth: np.ndarray    # all recorded members

    @property
    def hidden(self):
        return len(self.truth) - C.N_CLUES


def make_query(kg, u, draw, kind="hard"):
    """Draw five members; for hard input, replace the last by a non-member with matching degree and annotation bins."""
    pid = int(kg.ids[u])
    truth = kg.member[u].indices
    members5 = np.random.default_rng([3521, pid, draw]).choice(truth, size=C.N_CLUES, replace=False)
    degree_bin = np.floor(np.log2(np.maximum(1.0, kg.degree))).astype(int)
    function_bin = np.floor(np.log2(1 + kg.n_functions)).astype(int)
    last = members5[-1]
    delta = np.abs(degree_bin - degree_bin[last]) + np.abs(function_bin - function_bin[last])
    delta[truth] = 999
    substitute = int(np.random.default_rng([581, pid, draw]).choice(np.flatnonzero(delta == delta.min())))
    order = np.random.default_rng([763, pid, draw]).permutation(C.N_CLUES)
    clues = members5 if kind == "clean" else np.r_[members5[:4], substitute]
    replaced = -1 if kind == "clean" else int(np.flatnonzero(order == 4)[0])
    return Query(u, draw, clues[order], replaced, np.r_[members5, substitute], truth)


def training_queries(kg):
    """(pathway, draw) for every training query, pathway-major."""
    return [(int(u), d) for u in sorted(kg.train) for d in C.TRAIN_DRAWS]
