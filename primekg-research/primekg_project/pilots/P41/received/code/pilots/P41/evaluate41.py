"""Evaluate frozen predictions against held hidden sets and across eligible pathway groups."""
import os
for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[n]='1'
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from data41 import ARMS,ROOT,OUTER,SEEDS,HERE,ref,rows_for,outcome,views
from p37_metrics import estimates

def unit(x):
    return x/np.maximum(1e-12,np.linalg.norm(x,axis=1,keepdims=True))

def decisions(pred,y,donors,meta):
    norm=unit(pred); actual=unit(y)
    own=(norm*actual).sum(1)
    other=(norm*actual[donors]).sum(1)
    margin=own-other
    pair=100*((margin>0)+.5*(margin==0))
    rr=np.zeros(len(meta));top=np.zeros(len(meta));pool=np.zeros(len(meta),dtype=int)
    for _,ix in meta.groupby(['condition','draw'],sort=False).indices.items():
        sims=norm[ix]@actual[ix].T
        truth=sims.diagonal()[:,None]
        group=meta.group.to_numpy()[ix]
        permitted=np.not_equal.outer(group,group)
        better=((sims>truth)&permitted).sum(1)
        tied=((sims==truth)&permitted).sum(1)
        # Uniform random ordering among exact ties; sum reciprocal ranks over the tie block.
        rr[ix]=[np.mean(1/np.arange(a+1,a+b+2)) for a,b in zip(better,tied)]
        top[ix]=100*(better==0)/(1+tied);pool[ix]=1+permitted.sum(1)
    return dict(pair=pair,cos_margin=margin,mrr=rr,top1=top,pool=pool)

def geometry(codes,meta):
    x=pd.DataFrame(codes).groupby(meta.path.to_numpy()).mean().to_numpy()
    e=np.maximum(0,np.linalg.eigvalsh(np.cov(x.T)))[::-1]
    p=e[e>1e-12]/max(e.sum(),1e-12)
    return (np.exp(-np.sum(p*np.log(p))),p[0] if len(p) else 0.)

def main():
    dest=ROOT/'results'
    pred=np.load(dest/'frozen_predictions.npz');codes=np.load(dest/'frozen_codes.npz')
    coords=np.load(ROOT/'models'/'coordinates.npz')
    rr=rows_for(False,True); meta=pd.DataFrame([{k:r[k] for k in ['path','group','fold','condition','draw']} for r in rr])
    y=outcome(rr,'target');donors=views.donor_indices(rr)
    meta['donor_path']=meta.path.to_numpy()[donors];meta['donor_group']=meta.group.to_numpy()[donors]
    assert (meta.group!=meta.donor_group).all() and np.array_equal(np.sort(donors),np.arange(len(rr)))
    meta.to_csv(dest/'held_donors.csv.gz',index=False)
    centered=y-coords['target_mean']
    targets24=centered@coords['target_axes']/coords['target_scales']
    results=[];geom=[]
    for key in pred.files:
        if key in ('mean64','clue_pca24'):
            arm,seed=key,0
        else:
            arm,seed=key.rsplit('_',1);seed=int(seed)
        def measure(which,values,targets):
            result=decisions(values,targets,donors,meta)
            results.append(meta.assign(arm=arm,seed=seed,method=which,**result))
        measure('ridge',pred[key]-coords['target_mean'],centered)
        if arm in ('fixed','fixed_shuffled','fixed_noedges'):
            measure('native',codes[key],targets24)
        for cond,ix in meta.groupby('condition').indices.items():
            eff,v=geometry(codes[key][ix],meta.iloc[ix])
            geom.append(dict(arm=arm,seed=seed,condition=cond,effective_rank=eff,first_fraction=v))
    df=pd.concat(results,ignore_index=True);df.to_csv(dest/'query_metrics.csv.gz',index=False)
    g=df.groupby(['method','condition','path','group','arm'])[['pair','mrr','top1','cos_margin','pool']].mean().reset_index()
    g.to_csv(dest/'pathway_metrics.csv.gz',index=False)
    g.groupby(['method','condition','arm'])[['pair','mrr','top1','cos_margin','pool']].mean().to_csv(dest/'scores.csv')
    df.groupby(['method','condition','arm','seed','path']).pair.mean().groupby(level=[0,1,2,3]).mean().to_csv(dest/'by_seed.csv')
    geom=pd.DataFrame(geom);geom.to_csv(dest/'geometry.csv',index=False)
    contrasts=[]
    for (method,cond),sub in g.groupby(['method','condition']):
        for endpoint in ('pair','mrr','top1'):
            tab=sub.pivot(index=['path','group'],columns='arm',values=endpoint)
            comps=[('fixed',a) for a in tab if a!='fixed']+([('fixed_plus_mean','mean64'),('moving','moving_shuffled')] if method=='ridge' else [])
            if endpoint=='pair':comps.append(('fixed','chance'))
            for left,right in comps:
                v,lo,hi=estimates(tab[left]-(tab[right] if right!='chance' else 50.))
                contrasts.append(dict(method=method,condition=cond,endpoint=endpoint,arm=left,ref=right,delta=v,low=lo,high=hi))
    ct=pd.DataFrame(contrasts);ct.to_csv(dest/'contrasts.csv',index=False)
    hard=ct.query("method=='ridge' and condition=='hard' and endpoint=='pair' and arm=='fixed'").set_index('ref')
    gate=bool((hard.loc[['mean64','fixed_shuffled'],'low']>0).all())
    episodes=pd.read_csv(ROOT/'episodes.csv');train=episodes[episodes.fold!=OUTER];kg=ref.data.load()
    ck=dict(held_fold=OUTER,train_paths=train.path.nunique(),train_groups=train.group.nunique(),training_queries=len(train),
        held_paths=meta.path.nunique(),held_groups=meta.group.nunique(),held_queries=len(meta),hard_queries=int((meta.condition=='hard').sum()),
        dev=len(kg.dev),reserved=len(kg.reserved),fits=len(ARMS)*len(SEEDS),gate=gate,
        protocol_sha256=sha256((HERE/'P41_Fixed_Target_Protocol.md').read_bytes()).hexdigest(),
        graph_sha256=sha256(ref.C.EDGES.read_bytes()).hexdigest(),predictions_sha256=sha256((dest/'frozen_predictions.npz').read_bytes()).hexdigest())
    (dest/'decision.json').write_text(json.dumps(ck,indent=2)+'\n')
    print(json.dumps(ck,indent=2))
if __name__=='__main__':main()
