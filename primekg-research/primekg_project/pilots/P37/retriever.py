"""Masked pathway-hypergraph completion for whole-universe retrieval."""
import os
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
PACKAGE = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(PACKAGE))
from pathway_completion import data, retrieval
from pathway_completion import config as C

CACHE = Path(os.environ.get('P37_CACHE_DIR', PACKAGE / 'cache' / 'p37_v1'))
OUT = Path(os.environ.get('P37_RESULTS_DIR', HERE / 'results'))
SEEDS = (11, 17, 31)
ARMS = ('current', 'cooccurrence', 'set', 'additive', 'protected')
N_BINS = 15


def episode(kg, u, draw, condition):
    raw = data.make_query(kg, u, draw, 'hard' if condition == 'hard' else 'clean')
    if condition.startswith('omit'):
        clues = raw.clues[:int(condition[-1])]
        excluded = clues
    else:
        clues, excluded = raw.clues, raw.excluded
    hidden = np.setdiff1d(raw.truth, excluded)
    return clues, excluded, hidden


def incidence(kg, u):
    m = kg.masked_membership(u, (0,))
    forbidden = (kg.train_fold == 0) | (kg.groups[kg.train] == kg.groups[u])
    if m[forbidden].nnz:
        raise ValueError('Held-group memberships survived the mask.')
    return m


def ordering(kg, rule, excluded):
    valid = np.setdiff1d(np.arange(len(kg.cand)), excluded)
    key = rule['best'][valid].astype('int64') * (2*len(kg.cand)) + rule['by_vote'][valid]
    rank = valid[np.argsort(key, kind='stable')]
    return rank


def features(kg, m, clues, rule, candidates):
    # Hyperedges with identical clue count and size band receive identical weights.
    # This pooling is exactly equivalent to transporting each individual message.
    overlap = np.asarray(m[:, clues].sum(1)).ravel().astype(int)
    sizes = kg.sizes[kg.train]
    active = np.flatnonzero(overlap)
    bands = np.searchsorted([25, 50], sizes[active], side='right')
    idx = (overlap[active]-1)*3 + bands
    messages = np.zeros((m.shape[0], N_BINS), dtype='float32')
    messages[active, idx] = overlap[active] / sizes[active]
    incidence_t = m[:, candidates].T.tocsr()
    hist = incidence_t @ messages
    n = len(kg.cand)
    allowed = np.setdiff1d(np.arange(n), clues)
    walk_order = retrieval.rank(kg, rule['walk'], allowed)
    walk_rank = np.full(n, n)
    walk_rank[walk_order] = np.arange(len(allowed))
    vrank = rule['by_vote'][candidates]
    wrank = walk_rank[candidates]
    frequency = np.asarray(incidence_t.sum(1)).ravel()
    x = np.column_stack([
        -np.log1p(vrank)/8, -np.log1p(wrank)/8, np.log1p(kg.degree[candidates])/8,
        np.log1p(frequency)/4, -np.log1p(np.minimum(vrank, wrank))
    ]).astype('float32')
    return np.column_stack([x, hist]).astype('float32')


class SetRetriever(nn.Module):
    def __init__(self, mode):
        super().__init__()
        if mode not in ('set', 'additive'):
            raise ValueError(mode)
        self.mode = mode
        count = torch.arange(1, 6).repeat_interleave(3).float()/5
        if mode == 'additive':
            count = torch.full_like(count, 0.2)
        size = torch.arange(3).repeat(5).float()/2
        self.register_buffer('edge_context', torch.stack((count, size), dim=1))
        self.relay = nn.Sequential(nn.Linear(2, 16), nn.Tanh(), nn.Linear(16, 4))
        self.head = nn.Sequential(nn.Linear(8, 32), nn.Tanh(), nn.Linear(32, 1))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)

    def forward(self, x):
        weights = F.softplus(self.relay(self.edge_context))
        messages = torch.log1p(10 * (x[..., 5:] @ weights))
        correction = self.head(torch.cat((x[..., :4], messages), dim=-1)).squeeze(-1)
        return x[..., 4] + 6 * torch.tanh(correction)


def make_training_example(kg, u, draw):
    cond = {20:'hard',21:'hard',22:'clean',23:'omit3'}[draw]
    clues, excluded, hidden = episode(kg, u, draw, cond)
    m = incidence(kg, u)
    rule = retrieval.retrieve(kg, clues, m)
    rank = ordering(kg, rule, excluded)
    unrecorded = rank[~np.isin(rank, hidden)]
    rng = np.random.default_rng([3722, int(kg.ids[u]), draw])
    hard = rng.choice(unrecorded[:512], 96, replace=False)
    uniform = rng.choice(np.setdiff1d(unrecorded, hard), 96, replace=False)
    selected = np.r_[hidden, hard, uniform]
    assert len(np.unique(selected)) == len(selected)
    assert not np.intersect1d(selected, excluded).size
    return features(kg, m, clues, rule, selected), len(hidden)


def prepare(chunk):
    kg = data.load()
    paths = np.sort(kg.train[kg.train_fold != 0])
    items = [(int(u), d) for u in paths for d in C.TRAIN_DRAWS]
    rows = [make_training_example(kg, u, draw) for u,draw in items[chunk::8]]
    CACHE.mkdir(exist_ok=True, parents=True)
    dest = CACHE/f'train_{chunk}.pt'
    tmp = dest.with_suffix('.tmp')
    torch.save(rows, tmp)
    tmp.replace(dest)


def fit(seed, mode):
    data_rows = []
    for chunk in range(8):
        data_rows.extend(torch.load(CACHE/f'train_{chunk}.pt', weights_only=False))
    n = len(data_rows)
    kg = data.load()
    assert n == int((kg.train_fold!=0).sum())*4
    max_pos = max(k for _,k in data_rows)
    pos = torch.zeros(n,max_pos,5+N_BINS)
    valid = torch.zeros(n,max_pos)
    neg = torch.zeros(n,192,5+N_BINS)
    for i,(x,k) in enumerate(data_rows):
        pos[i,:k] = torch.from_numpy(x[:k])
        valid[i,:k] = 1
        neg[i] = torch.from_numpy(x[k:])
    del data_rows
    torch.manual_seed(seed)
    model = SetRetriever(mode)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=.0001)
    rng = np.random.default_rng(seed)
    trace = []
    for epoch in range(15):
        permutation = rng.permutation(n)
        total = 0.
        for start in range(0,n,32):
            ix = permutation[start:start+32]
            losses = F.softplus(model(neg[ix])[:,None,:] - model(pos[ix])[:,:,None]).mean(-1)
            loss = ((losses*valid[ix]).sum(-1)/valid[ix].sum(-1)).mean()
            if not torch.isfinite(loss):
                raise ArithmeticError('Nonfinite fit.')
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += loss.item()*len(ix)
        trace.append(total/n)
    dest = CACHE/f'{mode}_{seed}.pt'
    tmp = dest.with_suffix('.tmp')
    torch.save(dict(weights=model.state_dict(),mode=mode,seed=seed,loss=trace),tmp)
    tmp.replace(dest)


if __name__=='__main__':
    torch.set_num_threads(1)
    if sys.argv[2]=='prepare':
        prepare(int(sys.argv[3]))
    elif sys.argv[2]=='fit':
        fit(int(sys.argv[3]),sys.argv[4])
    else:
        raise ValueError(sys.argv[2])
