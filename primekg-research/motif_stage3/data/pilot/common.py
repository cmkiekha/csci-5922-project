"""Development-only pathway-completion check. Split related pathways before fitting."""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score

p = Path(__file__).resolve().parent
z = np.load(p / "edges.npz")
links = z["pathway_protein"]
cand = np.unique(links[:, 0])
labels = np.unique(links[:, 1])
member = sparse.csr_matrix(
    (
        np.ones(len(links), dtype=np.int32),
        (np.searchsorted(labels, links[:, 1]), np.searchsorted(cand, links[:, 0])),
    ),
    shape=(len(labels), len(cand)),
)
size = np.asarray(member.sum(1)).ravel()
eligible = (size >= 10) & (size <= 100)
member = member[eligible]
ids = labels[eligible]
sizes = size[eligible]
common = (member @ member.T).tocoo()
denom = sizes[common.row] + sizes[common.col] - common.data
mask = 2 * common.data >= denom
components, groups = connected_components(
    sparse.csr_matrix(
        (mask[mask], (common.row[mask], common.col[mask])), shape=(len(ids), len(ids))
    ),
    directed=False,
)
train, other = next(
    GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=19).split(
        ids, groups=groups
    )
)
va, te = next(
    GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=23).split(
        other, groups=groups[other]
    )
)
valid = other[va]
test = other[te]
assert set(groups[train]).isdisjoint(groups[valid]) and set(groups[test]).isdisjoint(
    set(groups[train]) | set(groups[valid])
)
edges = z["protein_protein"]
edges = edges[edges[:, 0] != edges[:, 1]]
big = max(edges.max(), cand.max()) + 1
P = sparse.csr_matrix(
    (np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(big, big)
)
P = P + P.T
degree = np.asarray(P.sum(1)).ravel()[cand]
P = P[cand][:, cand].tocsr()
go = z["molfunc_protein"]
go = go[np.isin(go[:, 0], cand)]
terms, ki = np.unique(go[:, 1], return_inverse=True)
G = sparse.csr_matrix(
    (np.ones(len(ki)), (np.searchsorted(cand, go[:, 0]), ki)),
    shape=(len(cand), len(terms)),
)
gn = np.asarray(G.sum(1)).ravel()
bindegree = np.floor(np.log2(np.maximum(1.0, degree))).astype(int)
mem_train = member[train].astype(np.float32)
freq = np.asarray(mem_train.sum(0)).ravel()
nseed = 5


def sample(j, rep):
    rng = np.random.default_rng([3521, int(ids[j]), rep])
    truth = member[j].indices
    true5 = rng.choice(truth, size=5, replace=False)
    excluded = np.isin(np.arange(len(cand)), truth)
    pool = np.flatnonzero((bindegree == bindegree[true5[-1]]) & ~excluded)
    if not len(pool):
        dist = np.abs(bindegree - bindegree[true5[-1]])
        pool = np.flatnonzero((dist == np.min(dist[~excluded])) & ~excluded)
    decoy = rng.choice(pool)
    return true5, decoy, truth


def features(anchors):
    shares = (G[anchors] @ G[anchors].T).toarray()
    norm = np.maximum(1.0, gn[anchors, None] + gn[anchors][None, :] - shares)
    jac = shares / norm
    np.fill_diagonal(jac, 0)
    proximity = P[anchors][:, anchors].toarray()
    return np.column_stack(
        (np.log1p(degree[anchors]), jac.max(1), jac.sum(1) / 4, proximity.sum(1) / 4)
    )


X = []
y = []
for j in train:
    for rep in range(4):
        a, dec, _ = sample(j, rep)
        a[-1] = dec
        X.append(features(a))
        y.extend([1, 1, 1, 1, 0])
clf = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=200)).fit(
    np.vstack(X), y
)
rng = np.random.default_rng(85511)
tie = rng.random(len(cand))


def fixed(anchors):
    # Per-anchor PPI votes with geometric degree correction (full PPI graph for degrees).
    return P[anchors].toarray() / np.sqrt(
        np.maximum(degree[anchors, None], 1) * np.maximum(degree[None, :], 1)
    )


def retrieve(anchors):
    overlap = np.asarray(mem_train[:, anchors].sum(1)).ravel()
    w = (overlap / np.maximum(1, sizes[train] + len(anchors) - overlap)) ** 2
    return np.asarray(mem_train.T @ w).ravel()
