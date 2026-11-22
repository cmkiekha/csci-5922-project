"""Path evidence between each supplied protein and each candidate, and the small scorer that reads it.

Eight kinds of short path are counted. Every edge is weighted by (degree of one end * degree of the other)
** -PATH_DAMPING, with degrees counted inside its relation; a path's weight is the product of its edge weights
(Himmelstein et al. 2017). The membership matrix passed in is the only source of pathway information.
"""
from functools import lru_cache

import numpy as np
from scipy import sparse
import torch
from torch import nn
import torch.nn.functional as F

from . import config as C

KINDS = ("P", "PP", "F", "M", "PF", "FP", "PM", "MP")


def weighted(a):
    a = sparse.csr_matrix(a, dtype=np.float64)
    rows, cols = np.asarray(a.sum(1)).ravel(), np.asarray(a.sum(0)).ravel()
    return (sparse.diags(np.where(rows > 0, np.maximum(rows, 1) ** -C.PATH_DAMPING, 0.0)) @ a
            @ sparse.diags(np.where(cols > 0, np.maximum(cols, 1) ** -C.PATH_DAMPING, 0.0))).tocsr()


@lru_cache(maxsize=1)
def _fixed(kg):
    interactions, functions = weighted(kg.P > 0), weighted(kg.G > 0)
    return interactions, functions, np.asarray(functions.multiply(functions).sum(1)).ravel()


def counts(kg, clues, cands, m):
    """Array [candidate, supplied protein, kind]. Kinds, written from the supplied protein to the candidate:

      P   they interact                      PP  they share an interaction partner
      F   they share a function term         M   they share a visible training pathway
      PF  a partner of the supplied protein shares a function term with the candidate, and FP the reverse
      PM  a partner of the supplied protein shares a visible pathway with the candidate, and MP the reverse
    Only simple paths count: the three-step kinds subtract the walks that revisit an end protein."""
    pn, gn, gg_self = _fixed(kg)
    mn = weighted((m > 0).T)  # protein x pathway
    mm_self = np.asarray(mn.multiply(mn).sum(1)).ravel()
    p, f, mm = pn[clues], gn[clues] @ gn.T, mn[clues] @ mn.T
    take = lambda a: np.asarray(a[:, cands].todense())  # noqa: E731
    direct = take(p)
    out = np.stack([direct, take(p @ pn), take(f), take(mm),
                    take(p @ gn @ gn.T) - direct * gg_self[cands][None, :],
                    take(f @ pn) - gg_self[clues][:, None] * direct,
                    take(p @ mn @ mn.T) - direct * mm_self[cands][None, :],
                    take(mm @ pn) - mm_self[clues][:, None] * direct], -1)
    return np.clip(np.transpose(out, (1, 0, 2)), 0.0, None).astype(np.float32)


def scale(x):
    """Per query and kind: inverse hyperbolic sine of the count divided by the query's mean."""
    x = x.astype(np.float64)
    mean = x.reshape(-1, x.shape[-1]).mean(0)
    return np.arcsinh(x / np.where(mean > 0, mean, 1.0)).astype(np.float32)


class Scorer(nn.Module):
    """phi reads one (candidate, supplied protein) row of evidence; its outputs are pooled over the five supplied
    proteins by mean and maximum, so their order cannot matter. rho reads the pooled evidence beside the
    combiner's inputs and returns one score per candidate."""

    def __init__(self, n_base, n_kinds=len(KINDS)):
        super().__init__()
        width, hidden = C.EVIDENCE["width"], C.EVIDENCE["hidden"]
        self.phi = nn.Sequential(nn.Linear(n_kinds, width), nn.ReLU())
        self.rho = nn.Sequential(nn.Linear(n_base + 2 * width, hidden), nn.ReLU(), nn.Linear(hidden, 1))

    def forward(self, base, ev):
        h = self.phi(ev)
        return self.rho(torch.cat([base, h.mean(1), h.max(1).values], -1)).squeeze(-1)


def fit(xs, es, ys, seed):
    """The combiner's recipe with the scorer above. xs, es, ys: features, scaled evidence and labels, one per query."""
    torch.manual_seed(seed)
    spans, a = [], 0
    for y in ys:
        spans.append((a, a + len(y)))
        a += len(y)
    xtr, etr, ytr = np.vstack(xs), np.concatenate(es), np.concatenate(ys)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    emu, esd = etr.reshape(-1, etr.shape[-1]).mean(0), etr.reshape(-1, etr.shape[-1]).std(0) + 1e-8
    x = torch.tensor((xtr - mu) / sd, dtype=torch.float32)
    e = torch.tensor((etr - emu) / esd, dtype=torch.float32)
    y = torch.tensor(ytr, dtype=torch.bool)
    model = Scorer(x.shape[1], e.shape[-1])
    optimizer = torch.optim.AdamW(model.parameters(), lr=C.EVIDENCE["lr"], weight_decay=1e-4)
    usable = [(i, j) for i, j in spans if y[i:j].any() and (~y[i:j]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(C.EVIDENCE["epochs"]):
        order = rng.permutation(len(usable))
        for i in range(0, len(order), C.EVIDENCE["batch"]):
            loss, batch = 0.0, order[i:i + C.EVIDENCE["batch"]]
            for j in batch:
                lo, hi = usable[j]
                s = model(x[lo:hi], e[lo:hi])
                loss = loss + F.softplus(s[~y[lo:hi]][None, :] - s[y[lo:hi]][:, None]).mean()
            optimizer.zero_grad()
            (loss / len(batch)).backward()
            optimizer.step()
    model.eval()
    return lambda xte, ete: model(torch.tensor((xte - mu) / sd, dtype=torch.float32),
                                  torch.tensor((ete - emu) / esd, dtype=torch.float32)).detach().numpy()
