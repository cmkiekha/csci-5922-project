"""Algebraic checks of the proposed mechanism on a synthetic graph."""
import copy
import numpy as np
import torch
from context39 import ref
from joint39 import JointRanker,collate
from graphs39 import make_neighbors


def smoke():
    torch.set_num_threads(1)
    rng=np.random.default_rng(39)
    torch.manual_seed(391)
    n=256;idx=np.arange(n)
    neighbors=(idx[:,None,None]+np.arange(1,9)[None,None,:]+8*np.arange(3)[None,:,None])%n
    w=rng.uniform(size=neighbors.shape).astype('float32')
    w/=w.sum(-1,keepdims=True)
    x=rng.normal(size=(n,4)).astype('float32')
    ev=rng.normal(size=(n,5,8)).astype('float32')
    row=dict(x=x,ev=ev,idx=neighbors,w=w,shuffle=rng.permutation(n))
    batch=collate([row])
    model=JointRanker()
    for arm in ('joint','once','disabled'):
        torch.testing.assert_close(model(batch,arm)[0],batch['x'][0,:,0],rtol=0,atol=0)
    with torch.no_grad():
        model.readout[-1].weight.normal_()
        model.unary.weight.normal_(std=.4)
    sc=model(batch,'joint')
    rev=rng.permutation(n)
    inverse=np.argsort(rev)
    reordered=dict(x=x[rev],ev=ev[rev,::-1].copy(),idx=inverse[neighbors[rev]],w=w[rev],shuffle=inverse[row['shuffle'][rev]])
    for arm in ('joint','once','disabled'):
        torch.testing.assert_close(model(collate([reordered]),arm)[0],model(batch,arm)[0,rev],rtol=5e-5,atol=5e-6)
    assert (sc-model(batch,'once')).abs().max().item()>1e-5
    assert (sc-model(batch,'disabled')).abs().max().item()>1e-5
    assert (sc-model(batch,'joint',True)).abs().max().item()>1e-5
    sc.sum().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
    # Compare sparse batched transport to an independently indexed dense neighbor sum.
    payload=rng.normal(size=(2,n,3)).astype('float32')
    b=collate([row,row])
    direct=np.stack([(payload[j][neighbors]*w[:,:,:,None]).sum(2) for j in range(2)])
    out=torch.sparse.mm(b['adj'],torch.from_numpy(payload).reshape(-1,3)).reshape(2,n,3,3)
    np.testing.assert_allclose(out.numpy(),direct,atol=2e-6)
    kg=ref.data.load()
    u=int(kg.train[kg.train_fold==0][0]);mask=ref.mask(kg,u,(0,2))
    g0,w0=make_neighbors(kg,idx,mask);g1,w1=make_neighbors(kg,idx[rev],mask)
    np.testing.assert_allclose(w0[rev],w1,atol=1e-6)
    valid=w1>0
    np.testing.assert_array_equal(g0[rev][valid],rev[g1][valid])
    print('Passed initialization identity, candidate/clue permutation, edge remapping, gate interventions, sparse transport, finite gradients.')


if __name__=='__main__':
    smoke()
