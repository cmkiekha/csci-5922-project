"""Qualify privileged supervision using additional genuine or matched unrecorded clues."""
import numpy as np
import pandas as pd
from p37_metrics import estimates
from evaluate import load_reference,rank_list
from retriever import OUT,data,episode,incidence,retrieval


def matched_extras(kg,hidden,truth,observed,rng):
    true=rng.choice(hidden,2,replace=False)
    deg=np.floor(np.log2(np.maximum(1,kg.degree))).astype(int)
    ann=np.floor(np.log2(1+kg.n_functions)).astype(int)
    allowed=~np.isin(np.arange(len(kg.cand)),np.union1d(truth,observed))
    fake=[]
    for protein in true:
        distance=abs(deg-deg[protein])+abs(ann-ann[protein])
        best=allowed & (distance==distance[allowed].min())
        picked=int(rng.choice(np.flatnonzero(best)))
        fake.append(picked)
        allowed[picked]=False
    return true,np.asarray(fake)


def cross_list_accuracy(ids,scores,hidden,current,learned):
    correct=np.isin(ids,hidden)
    left,right=np.isin(ids,learned)&~np.isin(ids,current),np.isin(ids,current)&~np.isin(ids,learned)
    rates=[]
    for positives,others in [(left,right),(right,left)]:
        good,bad=scores[positives&correct],scores[others&~correct]
        if len(good) and len(bad):
            margin=good[:,None]-bad[None,:]
            rates.append((np.mean(margin>0)+.5*np.mean(margin==0))*100)
    return np.mean(rates) if rates else np.nan


def main():
    kg=data.load()
    lookup={int(kg.ids[u]):u for u in kg.train if kg.folds[u]==0}
    results=pd.read_csv(OUT/'queries.csv.gz')
    block=results.query("condition=='hard' and seed==11 and draw==20")
    ranked=np.load(OUT/'rankings.npz')['ranking']
    frozen=load_reference()
    rows=[]
    for path,part in block.groupby('path'):
        u=lookup[path]
        clues,excluded,hidden=episode(kg,u,20,'hard')
        rng=np.random.default_rng([3737,int(path)])
        true,fake=matched_extras(kg,hidden,kg.member[u].indices,excluded,rng)
        remove=np.r_[true,fake]
        assert len(np.unique(remove))==4
        current=ranked[part.index[part.arm=='current'][0]]
        learned=ranked[part.index[part.arm=='set'][0]]
        pool=np.setdiff1d(np.union1d(current,learned),remove)
        target=np.setdiff1d(hidden,true)
        assert len(target)==len(hidden)-2 and not np.intersect1d(pool,np.r_[excluded,remove]).size
        m=incidence(kg,u)
        for arm,extras in [('five',np.empty(0,dtype=int)),('true_extra',true),('matched_extra',fake)]:
            obs=np.r_[clues,extras]
            rule=retrieval.retrieve(kg,obs,m)
            ids,sc=rank_list(kg,obs,m,rule,pool,(11,),frozen,return_scores=True)[11]
            assert np.array_equal(np.sort(ids),pool)
            hit=np.intersect1d(ids[:20],target)
            rows.append(dict(path=path,group=int(kg.groups[u]),arm=arm,den=len(target),hits=len(hit),
                recall=100*len(hit)/len(target),cross_list_accuracy=cross_list_accuracy(ids,sc,target,current,learned),
                pool=len(pool),extra_true=' '.join(map(str,true)),extra_matched=' '.join(map(str,fake)),
                recovered=' '.join(map(str,hit))))
    f=pd.DataFrame(rows)
    assert len(f)==396 and f.path.nunique()==132
    f.to_csv(OUT/'teacher_queries.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    summary=[];contrasts=[]
    for metric in ['recall','cross_list_accuracy']:
        wide=f.pivot(index=['path','group'],columns='arm',values=metric)
        assert wide.isna().sum(axis=1).isin([0,3]).all()
        wide=wide.dropna()
        for arm in wide:
            summary.append(dict(metric=metric,arm=arm,paths=len(wide),groups=len(wide.groupby(level='group')),value=wide[arm].mean()))
        for other in ['five','matched_extra']:
            e,lo,hi=estimates(wide.true_extra-wide[other])
            contrasts.append(dict(metric=metric,left='true_extra',right=other,estimate=e,low=lo,high=hi))
    pd.DataFrame(summary).to_csv(OUT/'teacher_scores.csv',index=False)
    pd.DataFrame(contrasts).to_csv(OUT/'teacher_contrasts.csv',index=False)
    print(pd.DataFrame(summary).to_string(index=False))
    print(pd.DataFrame(contrasts).to_string(index=False))


if __name__=='__main__':
    main()
