"""Independently check returned answers, pool identities and protocol decisions against the graph."""
import json
import sys
import numpy as np
import pandas as pd
from context39 import ROOT,RESULTS,OUTER,SEEDS,ref
from checks39 import smoke
from graphs39 import read_rows, make_neighbors
from p37_metrics import estimates


def verify():
    scores=pd.read_csv(RESULTS/'query_scores.csv.gz')
    ar=np.load(RESULTS/'rankings.npz')['ranking']
    assert ar.shape==(len(scores),256)
    kg=ref.data.load()
    paths={int(kg.ids[u]):u for u in kg.train[kg.train_fold==OUTER]}
    assert set(scores.path)==set(paths) and len(scores)==len(paths)*10*len(SEEDS)*5
    reference_count=0
    for (pid,draw,cond),g in scores.groupby(['path','draw','condition']):
        u=paths[pid]
        obs,ex,hidden=ref.episode(kg,u,draw,cond)
        m=ref.mask(kg,u,(OUTER,))
        expected=ref.retrieval.wide_pool(kg,ref.retrieval.retrieve(kg,obs,m),ex)
        ranks=ar[g.index]
        assert len(g)==15 and np.all(np.sort(ranks,axis=1)==expected)
        assert not np.isin(ranks,ex).any()
        hits=np.isin(ranks[:,:20],hidden).sum(1)
        np.testing.assert_array_equal(hits,g.hits)
        np.testing.assert_allclose(100*hits/len(hidden),g.recall)
        assert (len(hidden)==g.den).all()
        refs=ar[g[g.arm=='current'].index]
        assert np.all(refs==refs[0])
        reference_count+=1
    primary=scores.query("condition=='hard'").groupby(['path','group','arm']).recall.mean().unstack()
    contrasts=pd.read_csv(RESULTS/'contrasts.csv')
    for right in ('disabled','once','current','shuffled'):
        v=contrasts.query("condition=='hard' and arm=='joint' and ref==@right").iloc[0]
        np.testing.assert_allclose(estimates(primary.joint-primary[right]),[v.delta,v.low,v.high],atol=1e-10)
    tr=pd.read_csv(RESULTS/'turnover.csv.gz')
    for right in ('disabled','once','current','shuffled'):
        part=tr.query("condition=='hard' and ref==@right").groupby('path')[['gain_points','loss_points']].mean()
        assert abs((part.gain_points-part.loss_points).mean()-(primary.joint-primary[right]).mean())<1e-10
    print(f'Verified {len(ar):,} rankings and {reference_count:,} independently reconstructed common pools.')
    print('All membership hit counts, paired hard contrasts and turnover decompositions passed.')


if __name__=='__main__':
    smoke()
    verify()
