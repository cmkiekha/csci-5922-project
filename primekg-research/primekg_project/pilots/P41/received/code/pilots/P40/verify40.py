"""Cross-check scores from stored rankings, graph outcomes and saved encoder/ranker weights."""
import json
import numpy as np
import pandas as pd
import torch
from context40 import ROOT,OUTER,INNER,ARMS,SEEDS,ref
from model40 import obs_batch,load_model
from views40 import attach
from joint39 import collate
from p37_metrics import estimates

@torch.no_grad()
def main():
    torch.set_num_threads(1)
    dest=ROOT/'results'
    d=pd.read_csv(dest/'query_scores.csv.gz')
    ranks=np.load(dest/'rankings.npz')['ranking']
    keys=['path','group','draw','condition','arm','seed']
    assert d[keys].equals(pd.read_csv(dest/'ranking_keys.csv.gz')) and ranks.shape==(len(d),256)
    rows=attach([OUTER],False)
    lookup={(r['path'],r['draw'],r['condition']):r for r in rows}
    kg=ref.data.load(); idx={int(p):i for i,p in enumerate(kg.ids)}
    for k,ix in d.groupby(['path','draw','condition']).indices.items():
        row=lookup[k]; _,exc,h=ref.episode(kg,idx[k[0]],k[1],k[2])
        assert len(ix)==len(SEEDS)*(1+len(ARMS)) and not np.isin(ranks[ix],exc).any()
        hit=np.isin(ranks[ix,:20],h).sum(1)
        np.testing.assert_array_equal(hit,d.iloc[ix].hits)
        np.testing.assert_allclose(100*hit/len(h),d.iloc[ix].recall)
    s=d.query("condition=='hard'").groupby(['path','group','arm']).recall.mean().unstack()
    hard=pd.read_csv(dest/'contrasts.csv').query("condition=='hard' and arm=='genuine'").set_index('ref')
    for arm,row in hard.iterrows():
        np.testing.assert_allclose(estimates(s.genuine-s[arm]),[row.delta,row.low,row.high],atol=1e-10)
    key_index=d.set_index(['path','draw','condition','arm','seed']).index
    sampled=rows[::133]
    for arm in ARMS:
        for seed in SEEDS:
            model,_=load_model(arm,seed,'final');scores=model(collate(sampled),*obs_batch(sampled)).numpy()
            for r,x in zip(sampled,scores):
                k=(r['path'],r['draw'],r['condition'],arm,seed)
                j=key_index.get_loc(k)
                order=np.lexsort((kg.tie[r['pool']],-x.astype('float64')))
                np.testing.assert_array_equal(r['pool'][order],ranks[j])
    probes=pd.read_csv(dest/'probe_queries.csv.gz').query("phase=='warm' and probe=='ridge'").groupby(['path','group','arm']).accuracy.mean().unstack()
    summary=pd.read_csv(dest/'probe_summary.csv').query("phase=='warm' and probe=='ridge' and arm=='genuine'").set_index('ref')
    for cmp,row in summary.iterrows():
        v=probes.genuine-(50 if cmp=='chance' else probes[cmp])
        np.testing.assert_allclose(estimates(v),[row.delta,row.low,row.high],atol=1e-9)
    print(f'All {len(d):,} held rankings verified against source pathway memberships. All 15 final checkpoints reproduced the complete order of {len(sampled)} sampled queries. All primary contrasts replayed.')
if __name__=='__main__':
    main()
