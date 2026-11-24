"""Leakage-controlled reference models and set selectors for P38."""
from functools import lru_cache
from itertools import combinations
import os
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
PACKAGE = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(HERE.parent / 'P35'), str(HERE.parent / 'P37'), str(PACKAGE)]
from retriever import SetRetriever, episode, features, ordering, retrieval
from reference import B, C, P, data, evidence, fusion, p33, save
from omission import backbone_scores

ROOT = Path(os.environ.get('P38_WORK', PACKAGE / 'cache' / 'p38_fold1')).resolve()
RESULTS = ROOT / 'results'
OUTER = 1
INNER = (0, 2, 3, 4)
MODELS = ROOT / 'models'
M = (OUTER,)
SEED = 11


def key(held):
    return '-'.join(str(f) for f in sorted(held))


def model_path(name, held):
    return MODELS / f'{name}_{key(held)}.pt'


def fitting(kg, held):
    return np.sort(kg.train[~np.isin(kg.train_fold, held)])


def mask(kg, u, held):
    matrix = kg.masked_membership(u, held)
    p33.assert_masked(kg, matrix, u, held)
    return matrix


@lru_cache(maxsize=1)
def backbone():
    return B.load_backbone('motif')


@lru_cache(maxsize=5)
def net(held):
    model = B.Ranker('motif', SEED)
    model.load_state_dict(torch.load(model_path('net',held),weights_only=True))
    return model.eval()


def fit_net(held):
    kg = data.load()
    target = model_path('net', held)
    if target.exists():
        return
    if sorted(held) == [0,1]:
        cached = PACKAGE / 'cache' / 'p35_fold0_v1' / 'net_0-1_11.pt'
        if cached.exists():
            save(torch.load(cached,weights_only=True),target)
            return
    model = B.Ranker('motif', SEED)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=C.LR,weight_decay=C.WEIGHT_DECAY)
    rng = np.random.default_rng(SEED)
    paths = fitting(kg, held)
    for draw in C.TRAIN_DRAWS:
        for u in paths[rng.permutation(len(paths))]:
            row = P.build_row(kg, {'motif':backbone()}, u, draw, 'hard', held)
            opt.zero_grad()
            loss = B.pairwise_loss(model(row),row)
            if loss is not None:
                loss.backward()
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], C.CLIP)
                opt.step()
        print('backbone', key(held), draw, flush=True)
    save(model.state_dict(),target)


def scorer_block(held, block):
    dest = ROOT / 'blocks' / f'combiner_{key(held)}_on{block}.pt'
    if dest.exists():
        return
    kg = data.load()
    rows = []
    with torch.no_grad():
        for u in np.sort(kg.train[kg.train_fold==block]):
            m = mask(kg,u,held)
            for draw in C.TRAIN_DRAWS:
                row = P.build_row(kg, {'motif':backbone()}, u, draw, 'hard', held)
                rec = P._record(row)
                rec['scores'] = {('motif',SEED):net(held)(row).numpy()[rec['vis']]}
                ev = evidence.scale(evidence.counts(kg,rec['clues'],rec['pool'][rec['vis']],m))
                rows.append((P._table(rec,p33.SOURCES,SEED),ev,rec['target']))
    save(rows,dest)


def fit_combiner(held):
    dest = model_path('combiner',held)
    if dest.exists():
        return
    rows = []
    for block in sorted(set(INNER) - set(held)):
        name = f'combiner_{key((*held,block))}_on{block}.pt'
        rows.extend(torch.load(ROOT/'blocks'/name,weights_only=False))
    xs,es,ys = zip(*rows)
    save(p33.scorer_parts(evidence.fit(xs,es,ys,SEED)),dest)


def fit_selector(held):
    dest = model_path('selector',held)
    if dest.exists():
        return
    kg = data.load()
    rows = []
    for u in fitting(kg,held):
        matrix = mask(kg,u,held)
        for draw,cond in zip(C.TRAIN_DRAWS,('hard','hard','clean','omit3')):
            clues,excluded,hidden = episode(kg,u,draw,cond)
            rule = retrieval.retrieve(kg,clues,matrix)
            rank = ordering(kg,rule,excluded)
            others = rank[~np.isin(rank,hidden)]
            rng = np.random.default_rng([3722,int(kg.ids[u]),draw])
            hard = rng.choice(others[:512],96,replace=False)
            uniform = rng.choice(np.setdiff1d(others,hard),96,replace=False)
            ids = np.r_[hidden,hard,uniform]
            rows.append((features(kg,matrix,clues,rule,ids),len(hidden)))
    # Reproduce the P37 interleaved eight-shard order before shuffling.
    rows = [r for chunk in range(8) for r in rows[chunk::8]]
    max_pos = max(k for _,k in rows)
    n = len(rows)
    pos = torch.zeros(n,max_pos,20)
    valid = torch.zeros(n,max_pos)
    neg = torch.zeros(n,192,20)
    for j,(x,k) in enumerate(rows):
        pos[j,:k] = torch.from_numpy(x[:k])
        valid[j,:k] = 1
        neg[j] = torch.from_numpy(x[k:])
    torch.manual_seed(SEED)
    model = SetRetriever('set')
    opt = torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.0001)
    rng = np.random.default_rng(SEED)
    for epoch in range(15):
        perm = rng.permutation(n)
        for start in range(0,n,32):
            ix = perm[start:start+32]
            losses = F.softplus(model(neg[ix])[:,None,:] - model(pos[ix])[:,:,None]).mean(-1)
            loss = ((losses*valid[ix]).sum(-1)/valid[ix].sum(-1)).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    save(model.state_dict(),dest)
