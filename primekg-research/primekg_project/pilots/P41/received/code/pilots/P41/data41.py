"""Common input views and immutable training-only target coordinates."""
import os
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import torch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'P40'))
import views40 as views
from context40 import ref
from graphs39 import draws
from probes40 import outcome
from model40 import Ranker, PredictHidden

ROOT=Path(os.environ.get('P41_WORK',ref.PACKAGE/'cache'/'p41_fold4')).resolve()
OUTER=4
INNER=(0,1,2,3)
SEEDS=(11,17,31)
ARMS=('fixed','fixed_shuffled','fixed_noedges','moving','moving_shuffled')
views.ROOT,views.OUTER,views.INNER=ROOT,OUTER,INNER

def prepare():
    views.prepare()
    kg=ref.data.load()
    records=[]
    for u in kg.train:
        fold=kg.folds[int(u)]
        for draw,c in draws(int(kg.ids[u]),fold!=OUTER):
            records.append(dict(path=int(kg.ids[u]),group=int(kg.groups[u]),draw=draw,condition=c,fold=fold))
    meta=pd.DataFrame(records).sort_values(['fold','path','draw','condition']).reset_index(drop=True)
    tr=meta[meta.fold!=OUTER];te=meta[meta.fold==OUTER]
    assert set(te.group).isdisjoint(tr.group) and set(te.path).isdisjoint(tr.path)
    assert set(kg.groups[kg.train]).isdisjoint(kg.groups[np.r_[kg.dev,kg.reserved]])
    meta.to_csv(ROOT/'episodes.csv',index=False)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'models').mkdir(exist_ok=True)

def rows_for(training,targets):
    blocks=INNER if training else [OUTER]
    meta=pd.read_csv(ROOT/'episodes.csv')
    obs={}; out={}
    for b in blocks:
        obs.update(torch.load(ROOT/'views'/f'observed_{b}.pt',weights_only=False))
        if targets:
            out.update(torch.load(ROOT/'views'/f'outcomes_{b}.pt',weights_only=False))
    rows=meta[meta.fold.isin(blocks)].to_dict('records')
    for r in rows:
        k=views.key(r)
        r['context']=obs[k]
        if targets:
            r['target'],r['size']=out[k]
            a,_,m=r['context'];b,_,n=r['target']
            assert len(set(b[n]))==4 and not set(a[m])&set(b[n])
    return rows

def pca(x,width=24):
    mu=x.mean(0)
    _,s,vt=np.linalg.svd(x-mu,full_matrices=False)
    v=vt[:width].T
    # Anchor the arbitrary sign to the largest absolute loading.
    v=v*np.where(v[np.abs(v).argmax(0),np.arange(width)]>=0,1.,-1.)
    return mu,v,np.maximum(s[:width]/np.sqrt(len(x)-1),1e-6)

def flat_views(rows,which):
    return views.batch_views([r[which] for r in rows])
