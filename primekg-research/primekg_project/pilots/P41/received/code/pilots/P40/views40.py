"""Observed and hidden view construction, matched donor reassignment, and data access."""
from collections import defaultdict
from functools import lru_cache
import numpy as np
from scipy import sparse
from scipy.optimize import linear_sum_assignment
import torch
from context40 import ROOT, INNER, OUTER, ref
from graphs39 import cosine_rows, draws, read_rows

CONDITIONS = ('hard','clean','omit4','omit3')

def descriptors(kg):
    channels = []
    counts = []
    for seed, incidence in [(401, kg.G), (402, kg.P)]:
        binary = (incidence > 0).astype('float32')
        rng = np.random.default_rng(seed)
        n = binary.shape[1]
        bucket = rng.integers(32, size=n)
        sign = rng.choice([-1.,1.],size=n).astype('float32')
        hashed = sparse.csr_matrix((sign,(np.arange(n),bucket)),shape=(n,32))
        x = (binary @ hashed).toarray()
        channels.append(x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1.))
        counts.append(np.log1p(np.asarray(binary.sum(axis=1)))/8.)
    return np.ascontiguousarray(np.column_stack(channels+counts), dtype=np.float32)

def make_view(kg,ids,matrix):
    n=len(ids)
    assert 0 < n <= 5 and len(set(ids)) == n
    ids=np.asarray(ids)
    a=np.stack([(kg.P[ids][:,ids]>0).toarray(),cosine_rows(kg.G[ids]),cosine_rows(matrix[:,ids].T.tocsr())]).astype('float32')
    a[:,np.arange(n),np.arange(n)]=0.
    a/=np.maximum(a.sum(axis=-1,keepdims=True),1e-12)
    ix=np.zeros(5,np.int16); ix[:n]=ids
    adj=np.zeros((3,5,5),np.float32); adj[:,:n,:n]=a
    return ix,adj,np.arange(5)<n

def key(r):
    return (r['path'],r['draw'],r['condition'])

def prepare():
    kg=ref.data.load()
    dest=ROOT/'views'
    dest.mkdir(parents=True,exist_ok=True)
    np.save(dest/'descriptors.npy',descriptors(kg),allow_pickle=False)
    for block in (*INNER,OUTER):
        obs_data, tar_data = {}, {}
        for u in kg.train[kg.train_fold==block]:
            pid=int(kg.ids[u])
            m=ref.mask(kg,u,(OUTER,) if block==OUTER else tuple(sorted((block,OUTER))))
            for draw,condition in draws(pid,block!=OUTER):
                obs,ex,h=ref.episode(kg,u,draw,condition)
                tar=np.random.default_rng([4020,pid,draw,CONDITIONS.index(condition)]).choice(h,4,replace=False)
                assert len(set(tar)&set(ex))==0 and len(set(tar)&set(obs))==0
                k=(pid,draw,condition)
                obs_data[k]=make_view(kg,obs,m)
                tar_data[k]=(make_view(kg,tar,m),int(kg.sizes[u]))
        ref.save(obs_data,dest/f'observed_{block}.pt')
        ref.save(tar_data,dest/f'outcomes_{block}.pt')
        print('prepared views',block,len(obs_data),flush=True)

@lru_cache(maxsize=1)
def features():
    return torch.from_numpy(np.load(ROOT/'views'/'descriptors.npy'))

def attach(blocks, targets=False):
    rows=read_rows(blocks)
    obs={}; tar={}
    for block in blocks:
        obs.update(torch.load(ROOT/'views'/f'observed_{block}.pt',weights_only=False))
        if targets:
            tar.update(torch.load(ROOT/'views'/f'outcomes_{block}.pt',weights_only=False))
    for r in rows:
        k=key(r)
        r['context']=obs[k]
        ids,_,mask=obs[k]
        np.testing.assert_array_equal(r['obs'],ids[mask])
        if targets:
            r['target'],r['size']=tar[k]
    return rows

def donor_indices(rows):
    """Minimum-cost complete different-group pairing, preserving query strata and target marginals."""
    desc=features().numpy()
    strata=defaultdict(list)
    for i,r in enumerate(rows):
        strata[r['fold'],r['draw'],r['condition']].append(i)
    donors=np.full(len(rows),-1)
    for (fold,draw,c),indices in strata.items():
        feat=[]; groups=[]
        for i in indices:
            r=rows[i]; ids,_,m=r['target']
            feat.append([np.log1p(r['size']),*desc[ids[m],-2:].mean(axis=0)])
            groups.append(r['group'])
        x=np.asarray(feat); x/=np.maximum(x.std(axis=0),1e-7)
        cost=np.square(x[:,None,:]-x[None,:,:]).sum(axis=-1)
        cost+=np.random.default_rng([4042,fold,draw,CONDITIONS.index(c)]).random(cost.shape)*1e-7
        same=np.equal.outer(groups,groups)
        a,b=linear_sum_assignment(np.where(same,1e8,cost))
        assert not same[a,b].any()
        donors[np.asarray(indices)[a]]=np.asarray(indices)[b]
    assert np.array_equal(np.sort(donors), np.arange(len(rows)))
    return donors

def batch_views(views):
    ids,a,mask=map(np.stack,zip(*views))
    return features()[torch.from_numpy(ids.astype('int64'))],torch.from_numpy(a),torch.from_numpy(mask)

if __name__=='__main__':
    prepare()
