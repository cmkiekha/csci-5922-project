"""Replay predictions, paired comparisons and multiple-set ranking from the stored artifacts."""
import os
for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[n]='1'
import json
import numpy as np
import pandas as pd
import torch
from data41 import ROOT,SEEDS,ARMS,OUTER,Ranker,outcome,rows_for,ref,pca,flat_views
from fit41 import codes
from p37_metrics import estimates

def main():
    torch.set_num_threads(1);res=ROOT/'results'
    train=rows_for(True,True);test=rows_for(False,True);t_meta=pd.read_csv(res/'held_donors.csv.gz')
    kg=ref.data.load(); ids={int(p):u for u,p in enumerate(kg.ids)}
    for r in train+test:
        u=ids[r['path']];c,ex,elig=ref.episode(kg,u,r['draw'],r['condition'])
        xi,_,xm=r['context'];yi,_,ym=r['target']
        assert np.array_equal(c,xi[xm]) and set(yi[ym]).issubset(elig) and not set(yi[ym])&set(ex)
    assert set(r['group'] for r in test).isdisjoint(r['group'] for r in train)
    trans=np.load(ROOT/'models'/'coordinates.npz');true=outcome(train,'target')
    for i,x in [('target',true),('clue',outcome(train,'context'))]:
        mu,v,scale=pca(x)
        np.testing.assert_allclose(trans[i+'_mean'],mu);np.testing.assert_allclose(trans[i+'_axes'],v,atol=1e-9)
        np.testing.assert_allclose(trans[i+'_scales'],scale)
    np.testing.assert_equal(np.sort(trans['train_donors']),np.arange(len(train)))
    for i,j in enumerate(trans['train_donors']):
        assert train[i]['group']!=train[j]['group']
        assert all(train[i][k]==train[j][k] for k in ('fold','draw','condition'))
    held_codes=np.load(res/'frozen_codes.npz');pred=np.load(res/'frozen_predictions.npz');rd=np.load(ROOT/'models'/'ridge_readouts.npz')
    ix=np.arange(0,len(test),29);view=flat_views([test[i] for i in ix],'context')
    for s in SEEDS:
        for arm in ('random',*ARMS):
            key=f'{arm}_{s}'; model=Ranker().encoder
            st=torch.load(ROOT/'models'/f'{key}.pt',weights_only=True)
            assert st['seed']==s and st['arm']==arm and len(st['loss'])==(0 if arm=='random' else 6)
            model.load_state_dict(st['encoder']);z=codes(model,view,arm=='fixed_noedges')
            np.testing.assert_allclose(z,held_codes[key][ix],atol=3e-5,rtol=1e-5)
    for key in pred.files:
        np.testing.assert_allclose((held_codes[key]-rd[key+'_xmean'])@rd[key+'_coef']+rd[key+'_ymean'],pred[key],atol=1e-9)
    # Independently evaluate hard trials via explicit, per-query lists.
    hard=t_meta.condition.eq('hard').to_numpy();y=outcome(test,'target')-true.mean(0)
    y/=np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-12)
    lookup={(r['path'],r['draw'],r['condition']):i for i,r in enumerate(test)}
    df=pd.read_csv(res/'query_metrics.csv.gz').query("method=='ridge' and condition=='hard'")
    for key in ['mean64','fixed_11','fixed_17','fixed_31','fixed_shuffled_11','fixed_shuffled_17','fixed_shuffled_31']:
        a,s=key.rsplit('_',1) if '_' in key else (key,'0')
        sub=df[(df.arm==a)&(df.seed==int(s))].set_index(['path','draw'])
        for i in np.flatnonzero(hard):
            r=test[i]; meta=t_meta.iloc[i]; own=sub.loc[r['path'],r['draw']]
            alt=lookup[(meta.donor_path,r['draw'],r['condition'])]
            assert test[alt]['group']!=r['group']
            v=pred[key][i]-true.mean(0);scores=y@v
            delta=scores[i]-scores[alt]
            assert own.pair==(100. if delta>0 else 0. if delta<0 else 50.)
            if i%19==0:
                mask=(t_meta.group.to_numpy()!=r['group'])&hard&(t_meta.draw.to_numpy()==r['draw'])
                ahead=(scores[mask]>scores[i]).sum();tied=(scores[mask]==scores[i]).sum()
                np.testing.assert_allclose(own.mrr,np.mean(1/np.arange(ahead+1,ahead+tied+2)))
    path=df.groupby(['path','group','arm']).pair.mean().unstack()
    obs=pd.read_csv(res/'contrasts.csv').query("arm=='fixed' and condition=='hard' and method=='ridge' and endpoint=='pair'").set_index('ref')
    for cmp in ('mean64','fixed_shuffled','moving','clue_pca24'):
        np.testing.assert_allclose(estimates(path.fixed-path[cmp]),obs.loc[cmp,['delta','low','high']].to_numpy(dtype=float),atol=1e-10)
    calc=bool((obs.loc[['mean64','fixed_shuffled'],'low']>0).all())
    assert calc==json.loads((res/'decision.json').read_text())['gate']
    print(f'{len(train)} training and {len(test)} held query views verified against graph memberships. All 18 encoder snapshots and all saved readouts replayed. Primary decisions and sampled many-way ranks reproduced.')
if __name__=='__main__':main()
