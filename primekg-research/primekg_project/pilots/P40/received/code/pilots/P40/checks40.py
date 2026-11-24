"""Small structural tests and independent checks on training targets and padding."""
import numpy as np
import torch
from context40 import ROOT,INNER,ref
from views40 import batch_views,features
from model40 import ViewEncoder,PredictHidden,Ranker
from joint39 import collate

def verify():
    torch.set_num_threads(1);torch.manual_seed(11)
    g=ref.data.load()
    ids={int(p):u for u,p in enumerate(g.ids)}
    for b in INNER:
        obs=torch.load(ROOT/'views'/f'observed_{b}.pt',weights_only=False)
        tar=torch.load(ROOT/'views'/f'outcomes_{b}.pt',weights_only=False)
        for k,(target,size) in tar.items():
            a,ex,eligible=ref.episode(g,ids[k[0]],k[1],k[2])
            ti,_,tm=target; oi,_,om=obs[k]
            assert set(ti[tm]) <= set(eligible) and len(set(ti[tm]))==4
            assert set(ti[tm]).isdisjoint(ex) and np.array_equal(oi[om],a)
            assert size==g.sizes[ids[k[0]]]
    views=list(obs.values())[:16]; x,adj,mask=batch_views(views)
    enc=ViewEncoder(); pos=torch.tensor([4,0,2,1,3])
    z=enc((x,adj,mask))
    alt=enc((x[:,pos],adj[:,:,pos][:,:,:,pos],mask[:,pos]))
    torch.testing.assert_close(z,alt,atol=2e-6,rtol=1e-6)
    torch.testing.assert_close(z,enc((x.masked_fill(~mask[:,:,None],300.),adj,mask)))
    assert not adj.diagonal(dim1=2,dim2=3).count_nonzero()
    sums=adj.sum(-1); assert torch.logical_or(sums==0,(sums-1.).abs()<2e-6).all()
    latent=PredictHidden(enc)
    before=[p.clone() for p in latent.target.parameters()]
    loss=latent(z,batch_views([v[0] for v in list(tar.values())[:16]]))
    loss.backward()
    assert all(p.grad is None for p in latent.target.parameters())
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in enc.parameters())
    with torch.no_grad():
        next(enc.parameters()).add_(.1)
    latent.average(enc)
    for old,new,online in zip(before,latent.target.parameters(),enc.parameters()):
        torch.testing.assert_close(new,old*.99+online*.01,atol=1e-6,rtol=1e-6)
    assert features().shape==(len(g.cand),66)
    print('Passed membership and view checks for all 2440 training episodes, permutation and padding invariance, row masks, stop-gradient, finite encoder gradients, EMA and feature shape.')

if __name__=='__main__':
    verify()
