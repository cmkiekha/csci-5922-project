"""Check control symmetry and independently reconstruct held-out scores from released rankings."""
import sys
import json
import numpy as np
import torch
import pandas as pd
from support_fit import RESULTS,C,data,episode
from observations import drawing_pairs
from student import Student
from p37_metrics import estimates


def smoke():
    torch.manual_seed(123)
    m=Student()
    obs=torch.rand(19,5,8);x=torch.randn(19,6)
    torch.testing.assert_close(m(x,obs),x[:,0],rtol=0,atol=0)
    with torch.no_grad():
        m.head[-1].weight.normal_()
        m.head[-1].bias.fill_(.17)
    for width in (3,4,5):
        v=obs[:,:width]
        out=m(x,v)
        torch.testing.assert_close(out,m(x,v.flip(1)),rtol=2e-6,atol=2e-6)
        assert torch.max(abs(out-x[:,0]))<=2.000001
    sets=[(np.arange(8),np.arange(8)),(np.arange(7),np.arange(2,8))]
    for left,right in sets:
        p=drawing_pairs(np.random.default_rng(4),left,right,np.arange(8))
        q=drawing_pairs(np.random.default_rng(4),left,right,np.arange(8))
        assert np.array_equal(p,q) and (p[0]!=p[1]).all() and p.shape==(2,256)
        if not np.array_equal(left,right):
            assert np.isin(p[0,:128],np.setdiff1d(left,right)).all()
            assert np.isin(p[1,:128],np.setdiff1d(right,left)).all()
    print('Initialization, source permutation, score bounds, matched pairs and opposite-list sampling passed.')


def verify():
    d=data.load()
    paths={int(d.ids[u]):u for u in d.train if d.folds[u]==1}
    df=pd.read_csv(RESULTS/'queries.csv.gz')
    ar=np.load(RESULTS/'rankings.npz')['ranking']
    assert ar.shape==(len(df),256)
    assert len(df)==150*10*3*5
    for (path,draw,condition),g in df.groupby(['path','draw','condition']):
        obs,ex,truth=episode(d,paths[path],draw,condition)
        selected=ar[g.index]
        assert np.all(np.diff(np.sort(selected),axis=1)>0)
        assert not np.isin(selected,ex).any()
        matches=np.isin(selected,truth)
        assert np.array_equal(matches[:,:20].sum(1),g.hits)
        assert np.array_equal(matches.sum(1),g.retrieved)
        np.testing.assert_allclose(100*matches[:,:20].mean(1)*20/len(truth),g.recall)
        for arm in ('current','union'):
            both=ar[g[g.arm==arm].index]
            assert np.all(both==both[0])
    hard=df[df.condition=='hard'].groupby(['path','group','arm']).recall.mean().unstack('arm')
    expected=pd.read_csv(RESULTS/'contrasts.csv')
    for comp in ('current','union','labels','substitute'):
        dlt=hard['genuine']-hard[comp]
        stats=estimates(dlt)
        v=expected.query("condition=='hard' and metric=='recall' and arm=='genuine' and ref==@comp").iloc[0]
        np.testing.assert_allclose(stats,v[['delta','low','high']].to_numpy(dtype=float),atol=1e-11)
    assert set(df.path)==set(paths)
    manifest=pd.read_csv(RESULTS/'fit_manifest.csv')
    assert len(manifest)==21
    print('Independently verified all 22,500 orders, recorded hits, exclusions and four primary contrasts.')


if __name__=='__main__':
    smoke()
    if len(sys.argv)<3 or sys.argv[2]!='smoke':
        verify()
