"""Produce cross-fitted supervision and separately produce deployment-only held-out inputs."""
from functools import lru_cache
import numpy as np
import torch
from scipy.special import expit

from support_fit import (B,INNER,OUTER,ROOT,SEED,SetRetriever,backbone,backbone_scores,
                         data,episode,evidence,features,fusion,key,mask,model_path,net,
                         ordering,p33,retrieval,save)
from teacher import matched_extras, cross_list_accuracy


@lru_cache(maxsize=2)
def fitted(held):
    parts=torch.load(model_path('combiner',held),weights_only=False)
    readout=evidence.Scorer(2*len(p33.SOURCES),len(evidence.KINDS))
    readout.load_state_dict(parts['state'])
    selector=SetRetriever('set')
    selector.load_state_dict(torch.load(model_path('selector',held),weights_only=True))
    return dict(parts,model=readout.eval()),selector.eval()


@torch.no_grad()
def graph_score(kg,obs,matrix,rule,pool,held):
    graph=B.query_graph(kg,np.r_[obs,pool],matrix,support=range(len(obs)))
    adj=B.adjacencies(graph)
    view=B.frozen_view(backbone(),graph,adj,'motif')
    motif=backbone_scores(net(held),view,adj,len(obs),len(pool)).numpy()
    parts={'motif':motif,**{field:rule[field][pool].astype('float32') for field in ('vote','walk')}}
    table=fusion.features(parts,p33.SOURCES,kg.tie[pool])
    ev=evidence.scale(evidence.counts(kg,obs,pool,matrix))
    score=p33.scorer_score(fitted(held)[0],table,ev,np.ones(len(obs)))
    return score, ev


def drawing_pairs(rng,current,learned,pool):
    left=np.flatnonzero(np.isin(pool,current)&~np.isin(pool,learned))
    right=np.flatnonzero(~np.isin(pool,current)&np.isin(pool,learned))
    n=len(pool)
    a=rng.integers(n,size=256)
    b=(a+rng.integers(1,n,size=256))%n
    if len(left) and len(right):
        a[:128]=rng.choice(left,128)
        b[:128]=rng.choice(right,128)
    return np.stack([a,b]).astype(np.int16)


def ranks(order,total):
    lookup=np.full(total,total,dtype=np.int32)
    lookup[order]=np.arange(len(order))
    return lookup


def common_features(kg,obs,matrix,rule,pool,held,current,learned):
    score,ev=graph_score(kg,obs,matrix,rule,pool,held)
    cur=ranks(current,len(kg.cand))[pool]
    alt=ranks(learned,len(kg.cand))[pool]
    x=np.column_stack([fusion.zscore(score),fusion.rank_fraction(score,kg.tie[pool]),
                       np.log1p(cur)/8,np.log1p(alt)/8,cur<256,alt<256]).astype('float32')
    return x,ev,score


def fill_training_targets(kg,row,obs,hidden,pool,matrix,held,extra_sets,current,learned):
    rng=np.random.default_rng([3805,row['path'],row['draw']])
    pairs=drawing_pairs(rng,current,learned,pool)
    a,b=pairs
    y=row['y']
    valid=bool(y.any() and (~y).any())
    positive=rng.choice(np.flatnonzero(y),256) if valid else np.zeros(256,int)
    negative=rng.choice(np.flatnonzero(~y),256) if valid else np.ones(256,int)
    row.update(pairs=pairs,valid=valid,label_pairs=np.stack([positive,negative]).astype('int16'))
    diagnostics=[]
    targets={}
    tie=kg.tie[pool]
    def diagnose(name,rep,scores):
        ids=pool[np.lexsort((tie,-scores.astype('float64')))[:20]]
        return dict(arm=name,rep=rep,hits=len(np.intersect1d(ids,hidden)),
                    pair_accuracy=cross_list_accuracy(pool,scores,hidden,current,learned))
    diagnostics.append(diagnose('five',0,row['base']))
    for j,name in enumerate(('genuine','substitute')):
        preferences=[]
        for rep,extra in enumerate(extra_sets):
            seven=np.r_[obs,extra[j]]
            scores,_=graph_score(kg,seven,matrix,retrieval.retrieve(kg,seven,matrix),pool,held)
            diagnostics.append(diagnose(name,rep,scores))
            z=fusion.zscore(scores)
            preferences.append(expit(z[a]-z[b]))
        targets[name]=np.mean(preferences,axis=0).astype('float32')
    row.update(teacher=targets,diagnostics=diagnostics,extras=np.asarray(extra_sets))


@torch.no_grad()
def observation(kg,u,draw,cond,held,train):
    obs,excluded,hidden=episode(kg,u,draw,cond)
    matrix=mask(kg,u,held)
    rule=retrieval.retrieve(kg,obs,matrix)
    current=ordering(kg,rule,excluded)
    assert np.array_equal(np.sort(current[:256]),retrieval.wide_pool(kg,rule,excluded))
    x=features(kg,matrix,obs,rule,np.arange(len(kg.cand)))
    scores=fitted(held)[1](torch.from_numpy(x)).numpy()
    learned=current[np.lexsort((kg.tie[current],-scores[current].astype('float64')))]
    pool=np.union1d(current[:256],learned[:256])
    area=len(pool)
    if train:
        rng=np.random.default_rng([3804,int(kg.ids[u]),draw])
        extra_sets=[matched_extras(kg,hidden,kg.member[u].indices,excluded,rng) for _ in range(2)]
        remove=np.unique(extra_sets)
        pool=np.setdiff1d(pool,remove)
        hidden=np.setdiff1d(hidden,remove)
        assert not np.intersect1d(pool,remove).size
        assert not np.intersect1d(hidden,remove).size
    assert not np.intersect1d(excluded,pool).size
    fx,ev,base=common_features(kg,obs,matrix,rule,pool,held,current,learned)
    row=dict(path=int(kg.ids[u]),group=int(kg.groups[u]),draw=draw,condition=cond,held=key(held),
             obs=obs,excluded=excluded,den=len(hidden),hidden=hidden,ids=pool.astype('int16'),
             union_size=area,y=np.isin(pool,hidden),x=fx,ev=ev,base=base)
    if train:
        fill_training_targets(kg,row,obs,hidden,pool,matrix,held,extra_sets,current[:256],learned[:256])
    else:
        on_current=np.sort(current[:256])
        sc,_=graph_score(kg,obs,matrix,rule,on_current,held)
        row['current']=on_current[np.lexsort((kg.tie[on_current],-sc.astype('float64')))].astype('int16')
        assert len(pool)>=256
    return row


def make_shard(block,chunk):
    out=ROOT/'queries'/f'{block}_{chunk}.pt'
    if out.exists():
        return
    kg=data.load()
    train=block!=OUTER
    held=tuple(sorted((1,block))) if train else (1,)
    paths=np.sort(kg.train[kg.train_fold==block])
    assert not set(kg.groups[kg.train[~np.isin(kg.train_fold,held)]]) & set(kg.groups[paths])
    draws=[(20,'hard'),(21,'clean')] if train else (
        [(d,c) for d in range(20,24) for c in ('hard','clean')]+[(20,'omit4'),(20,'omit3')])
    rows=[observation(kg,u,d,c,held,train) for u in paths[chunk::5] for d,c in draws]
    save(rows,out)
