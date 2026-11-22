"""Learned score combiner: reorders each query's candidate list from per-query normalised scores.

Each score source contributes its z-score and its rank fraction within the list. The default
combiner is a 16-unit network trained with the same pairwise loss as the backbone.
"""
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from . import config as C


def zscore(x):
    x = np.asarray(x, dtype=np.float64)
    sd = x.std()
    return (x - x.mean()) / sd if sd > 0 else np.zeros_like(x)


def rank_fraction(x, tie):
    """0 for the best candidate on the list, approaching 1 for the worst."""
    order = np.lexsort((tie, -np.asarray(x, dtype=np.float64)))
    r = np.empty(len(order))
    r[order] = np.arange(len(order))
    return r / len(order)


def features(scores, sources, tie):
    """scores: source -> score of each visible candidate. Two columns per source."""
    columns = []
    for s in sources:
        columns += [zscore(scores[s]), rank_fraction(scores[s], tie)]
    return np.column_stack(columns)


def fit(blocks, seed, hidden=C.COMBINER["hidden"], loss="pairwise"):
    """blocks: list of (features, labels), one per training query."""
    torch.manual_seed(seed)
    xtr = np.vstack([x for x, _ in blocks])
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    x = torch.tensor((xtr - mu) / sd, dtype=torch.float32)
    y = torch.tensor(np.concatenate([t for _, t in blocks]), dtype=torch.bool)
    spans, a = [], 0
    for _, t in blocks:
        if t.any() and (~t).any():
            spans.append((a, a + len(t)))
        a += len(t)
    d = x.shape[1]
    model = nn.Linear(d, 1) if not hidden else nn.Sequential(nn.Linear(d, hidden), nn.ReLU(), nn.Linear(hidden, 1))
    optimizer = torch.optim.AdamW(model.parameters(), lr=C.COMBINER["lr"] if hidden else C.LINEAR_LR, weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    for _ in range(C.COMBINER["epochs"]):
        order = rng.permutation(len(spans))
        for i in range(0, len(order), C.COMBINER["batch"]):
            batch, total = order[i:i + C.COMBINER["batch"]], 0.0
            for j in batch:
                a, b = spans[j]
                s = model(x[a:b]).squeeze(-1)
                if loss == "pairwise":
                    total = total + F.softplus(s[~y[a:b]][None, :] - s[y[a:b]][:, None]).mean()
                else:
                    total = total + F.binary_cross_entropy_with_logits(s, y[a:b].float())
            optimizer.zero_grad()
            (total / len(batch)).backward()
            optimizer.step()
    return Combiner(model.eval(), mu, sd)


class Combiner:
    """A fitted combiner: standardise with the training statistics, then score."""

    def __init__(self, model, mu, sd):
        self.model, self.mu, self.sd = model, mu, sd

    @torch.no_grad()
    def __call__(self, x):
        return self.model(torch.tensor((x - self.mu) / self.sd, dtype=torch.float32)).squeeze(-1).numpy()
