"""Check invariance, gradient flow and variable clue counts on a deterministic relation graph."""
import numpy as np
import torch
from six_view import SixViewCorrection


def fixture(k):
    n=k+7
    rng=np.random.default_rng(127)
    rel,recv,send=np.nonzero(rng.random((6,n,n))<.14)
    row=rel*n+recv
    count=np.bincount(row,minlength=n*6)
    return dict(n=n,clues=np.arange(k),nodes=np.arange(k+1,n),op_idx=np.vstack([row,send]).astype('int32'),
                op_val=(1/count[row]).astype('float32'))


def reordered(rec, permutation):
    n=rec['n']
    ids=np.arange(n)
    ids[1+np.arange(len(permutation))]=1+np.argsort(permutation)
    row,col=rec['op_idx']
    ix=(row//n)*n+ids[row%n]
    col=ids[col]
    sort=np.lexsort((col,ix))
    return dict(rec,clues=rec['clues'][permutation],op_idx=np.stack([ix[sort],col[sort]]),
                op_val=rec['op_val'][sort])


def main():
    torch.set_num_threads(1)
    torch.manual_seed(53)
    for k in [1,3,4,5]:
        r=fixture(k)
        for mode in ['full','uniform','learned']:
            model=SixViewCorrection(mode)
            assert torch.all(model(r)==0)
            with torch.no_grad():
                model.candidate_head[-1].weight.normal_(std=.25)
            q=torch.randperm(k).numpy()
            perm=reordered(r,q)
            a,w=model.views(r)
            b,v=model.views(perm)
            ix=np.r_[0,1+q] if k>1 and mode!='full' else [0]
            torch.testing.assert_close(w.sum(),torch.tensor(1.0))
            torch.testing.assert_close(a[:,ix],b)
            torch.testing.assert_close(w[ix],v)
            torch.testing.assert_close(model(r),model(perm))
            if k==5 and mode=='learned':
                model(r).square().sum().backward()
                for p in (model.source_rel,model.view_rel,model.context_gate.weight,model.view_head[0].weight):
                    assert p.grad is not None and float(p.grad.abs().sum())>0
    print('Passed zero correction, clue permutation, omission equivariance, normalized weights and gradients (1, 3, 4, 5 clues).')


if __name__=='__main__':
    main()
