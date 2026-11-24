"""Paired intervals on a pathway-weighted effect with overlap-group resampling."""
import numpy as np


def estimates(values):
    sums = values.groupby(level='group').sum()
    counts = values.groupby(level='group').size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums),size=(5000,len(sums)))
    sims = sums.to_numpy()[idx].sum(axis=1)/counts[idx].sum(axis=1)
    return values.mean(), *np.quantile(sims,[.025,.975])
