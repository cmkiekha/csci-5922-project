"""Construct strictly masked queries and directed top-eight neighbor lists."""
from functools import lru_cache
import numpy as np
import torch
from context39 import INNER,OUTER,ROOT,ref


def cosine_rows(incidence):
    x=(incidence>0).astype('float32')
    common=(x@x.T).toarray()
    norm=np.sqrt(np.maximum(common.diagonal().copy(),1))
    return common/(norm[:,None]*norm[None,:])


def make_neighbors(kg,pool,matrix):
    relation=[(kg.P[pool][:,pool]>0).toarray().astype('float32'),
              cosine_rows(kg.G[pool]),cosine_rows(matrix[:,pool].T.tocsr())]
    n=len(pool)
    if n!=256:
        raise ValueError('The uint8 pool-index encoding requires exactly 256 candidates.')
    indices=np.zeros((n,3,8),np.uint8)
    weights=np.zeros(indices.shape,np.float32)
    tie_order=np.argsort(kg.tie[pool])
    for rel,a in enumerate(relation):
        np.fill_diagonal(a,0)
        order=tie_order[np.argsort(-a[:,tie_order],axis=1,kind='stable')[:,:8]]
        strength=np.take_along_axis(a,order,axis=1)
        total=strength.sum(1,keepdims=True)
        weights[:,rel]=strength/np.where(total>0,total,1)
        indices[:,rel]=np.where(strength>0,order,0).astype(np.uint8)
    assert not ((indices==np.arange(n)[:,None,None])&(weights>0)).any()
    assert np.all((weights.sum(-1)==0)|np.isclose(weights.sum(-1),1,atol=2e-6))
    return indices,weights


@lru_cache(maxsize=2)
def combiner(held):
    p=torch.load(ref.model_path('combiner',held),weights_only=False)
    model=ref.evidence.Scorer(2*len(ref.p33.SOURCES),len(ref.evidence.KINDS))
    model.load_state_dict(p['state'])
    return dict(p,model=model.eval())


@torch.no_grad()
def reference(kg,obs,matrix,rule,pool,held):
    graph=ref.B.query_graph(kg,np.r_[obs,pool],matrix,support=range(len(obs)))
    adj=ref.B.adjacencies(graph)
    view=ref.B.frozen_view(ref.backbone(),graph,adj,'motif')
    motif=ref.backbone_scores(ref.net(held),view,adj,len(obs),len(pool)).numpy()
    parts={'motif':motif,**{k:rule[k][pool].astype('float32') for k in ('vote','walk')}}
    tie=kg.tie[pool]
    table=ref.fusion.features(parts,ref.p33.SOURCES,tie)
    evidence=ref.evidence.scale(ref.evidence.counts(kg,obs,pool,matrix))
    score=ref.p33.scorer_score(combiner(held),table,evidence,np.ones(len(obs)))
    return score.astype('float32'),evidence,np.column_stack([
        ref.fusion.zscore(score),ref.fusion.rank_fraction(score,tie),
        ref.fusion.rank_fraction(parts['vote'],tie),ref.fusion.rank_fraction(parts['walk'],tie)]).astype('float32')


def training_pairs(y,order,rng):
    good=np.flatnonzero(y)
    bad=np.flatnonzero(~y)
    if not len(good) or not len(bad):
        return None
    pairs=np.stack([rng.choice(good,256),rng.choice(bad,256)])
    top=order[:64]
    if y[top].any() and (~y[top]).any():
        pairs[0,:128]=rng.choice(top[y[top]],128)
        pairs[1,:128]=rng.choice(top[~y[top]],128)
    return pairs.astype(np.uint8)


def draws(path_id,training):
    if training:
        return [(20,'hard'),(21,'hard'),(22,'clean'),(23,'omit3' if path_id%2 else 'omit4')]
    return [(d,c) for d in range(20,24) for c in ('hard','clean')]+[(20,'omit4'),(20,'omit3')]


def build_shard(block,part):
    dest=ROOT/'inputs'/f'{block}_{part}.pt'
    if dest.exists():
        return
    kg=ref.data.load()
    training=block!=OUTER
    held=tuple(sorted((OUTER,block))) if training else (OUTER,)
    paths=np.sort(kg.train[kg.train_fold==block])
    assert not set(kg.groups[paths])&set(kg.groups[ref.fitting(kg,held)])
    rows=[]
    for u in paths[part::5]:
        pid=int(kg.ids[u])
        matrix=ref.mask(kg,u,held)
        for draw,condition in draws(pid,training):
            obs,excluded,hidden=ref.episode(kg,u,draw,condition)
            rule=ref.retrieval.retrieve(kg,obs,matrix)
            pool=ref.retrieval.wide_pool(kg,rule,excluded)
            assert len(np.unique(pool))==256 and not np.intersect1d(pool,excluded).size
            score,ev,x=reference(kg,obs,matrix,rule,pool,held)
            idx,weights=make_neighbors(kg,pool,matrix)
            order=np.lexsort((kg.tie[pool],-score.astype('float64')))
            y=np.isin(pool,hidden)
            rng=np.random.default_rng([3901,pid,draw])
            shuffle=rng.permutation(len(pool)).astype(np.uint8)
            rows.append(dict(path=pid,group=int(kg.groups[u]),fold=block,held=held,draw=draw,condition=condition,
                          obs=obs,excluded=excluded,den=len(hidden),pool=pool.astype(np.int16),y=y,x=x,ev=ev,
                          base=score,idx=idx,w=weights,shuffle=shuffle,
                          pairs=training_pairs(y,order,rng) if training else None))
    ref.save(rows,dest)


def read_rows(blocks):
    rows=[]
    for block in blocks:
        for part in range(5):
            rows.extend(torch.load(ROOT/'inputs'/f'{block}_{part}.pt',weights_only=False))
    return rows
