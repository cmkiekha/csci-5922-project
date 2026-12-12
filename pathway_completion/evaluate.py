"""Recall@20 and paired uncertainty by resampling overlap groups."""
import numpy as np
import pandas as pd

from . import config as C


def recall_at_k(score, tie, target, hidden, k=C.TOP_K):
    """Hits and recall among the visible candidates. `hidden` counts every hidden member, retrieved or not."""
    top = np.lexsort((tie, -np.asarray(score, dtype=np.float64)))[:k]
    hits = int(target[top].sum())
    return hits, hits / hidden


def interval(values, groups, resamples=C.BOOTSTRAP["resamples"], seed=C.BOOTSTRAP["seed"]):
    """Mean of per-pathway values with a 95% interval from resampling whole overlap groups."""
    v, g = np.asarray(values), np.asarray(groups)
    unique = np.unique(g)
    sums = np.array([v[g == x].sum() for x in unique])
    counts = np.array([(g == x).sum() for x in unique])
    ix = np.random.default_rng(seed).integers(len(unique), size=(resamples, len(unique)))
    estimates = sums[ix].sum(1) / counts[ix].sum(1)
    return dict(estimate=float(v.mean()), low=float(np.quantile(estimates, 0.025)), high=float(np.quantile(estimates, 0.975)))


def per_pathway(rows):
    """Average seeds and draws within pathway; each pathway then counts equally."""
    return rows.groupby(["path", "group"]).recall.mean()


def summarize(rows, pairs, by=()):
    """rows: path, group, arm, recall (+ `by` columns). Returns levels and paired contrasts in percent."""
    levels, contrasts = [], []
    for key, g in (rows.groupby(list(by)) if by else [((), rows)]):
        key = dict(zip(by, key if isinstance(key, tuple) else (key,)))
        wide = pd.DataFrame({arm: per_pathway(a) for arm, a in g.groupby("arm")})
        for arm in wide:
            levels.append(dict(**key, arm=arm, **interval(wide[arm], wide.index.get_level_values("group"))))
        for left, right in pairs:
            if left in wide and right in wide:
                d = (wide[left] - wide[right]).dropna()
                contrasts.append(dict(**key, left=left, right=right, **interval(d, d.index.get_level_values("group"))))
    pct = lambda t: t.assign(**{c: 100 * t[c] for c in ("estimate", "low", "high")}).round(3)  # noqa: E731
    return pct(pd.DataFrame(levels)), pct(pd.DataFrame(contrasts))
