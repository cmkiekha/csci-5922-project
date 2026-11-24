"""Fit models without access to evaluation outcomes, then save held predictions."""
import os
for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[n]='1'
import sys
import numpy as np
import torch
from torch.nn import functional as F
from data41 import ARMS,ROOT,SEEDS,Ranker,PredictHidden,flat_views,outcome,pca,prepare,rows_for,views,ref

def select(view,index,noedges=False):
    x,a,m=[t[index] for t in view]
    return x,torch.zeros_like(a) if noedges else a,m

@torch.no_grad()
def codes(model,view,noedges):
    return np.concatenate([model(select(view,slice(i,i+256),noedges)).numpy() for i in range(0,len(view[0]),256)])

def readout(x,y):
    x=np.asarray(x,dtype=np.float64);xm=x.mean(0);ym=y.mean(0)
    xc=x-xm
    coef=np.linalg.solve(xc.T@xc+10*np.eye(x.shape[1]),xc.T@(y-ym))
    return xm,ym,coef

def fit_once(arm,seed,tr,ta,te,fixed,donors):
    torch.manual_seed(seed)
    enc=Ranker().encoder
    trained=arm!='random'
    moving=arm.startswith('moving')
    noedges=arm=='fixed_noedges'
    latent=PredictHidden(enc) if moving else None
    params=list(enc.parameters())+(list(latent.predictor.parameters()) if moving else [])
    opt=torch.optim.AdamW(params,lr=.002,weight_decay=.0001)
    rng=np.random.default_rng([seed,4001])
    trace=[]
    for _ in range(6 if trained else 0):
        order=rng.permutation(len(fixed));total=0.
        for start in range(0,len(order),16):
            i=order[start:start+16];j=donors[i] if arm.endswith('_shuffled') else i
            z=enc(select(tr,i,noedges))
            loss=latent(z,select(ta,j)) if moving else F.mse_loss(z,fixed[j])
            opt.zero_grad();loss.backward();opt.step()
            if moving:latent.average(enc)
            total+=float(loss.detach())*len(i)
        trace.append(total/len(order))
    assert np.isfinite(trace).all()
    state={'encoder':enc.state_dict(),'arm':arm,'seed':seed,'loss':trace}
    if moving:state['latent']=latent.state_dict()
    ref.save(state,ROOT/'models'/f'{arm}_{seed}.pt')
    return codes(enc,tr,noedges),codes(enc,te,noedges)

def main():
    torch.set_num_threads(1)
    prepare()
    train=rows_for(True,True)
    held=rows_for(False,False)
    desc=outcome(train,'context');target=outcome(train,'target')
    held_desc=outcome(held,'context')
    cm,cv,cs=pca(desc);tm,tv,ts=pca(target)
    fixed=torch.tensor(((target-tm)@tv)/ts,dtype=torch.float32)
    np.testing.assert_allclose(fixed.numpy().std(0,ddof=1),1,atol=2e-6)
    donors=views.donor_indices(train)
    np.savez_compressed(ROOT/'models'/'coordinates.npz',clue_mean=cm,clue_axes=cv,clue_scales=cs,
        target_mean=tm,target_axes=tv,target_scales=ts,train_donors=donors)
    tr=flat_views(train,'context');ta=flat_views(train,'target');te=flat_views(held,'context')
    held_predictions={}; held_codes={};readouts={}
    def store(key,x,y):
        xm,ym,w=readout(x,target)
        held_predictions[key]=(y-xm)@w+ym
        held_codes[key]=y
        for name,arr in [('xmean',xm),('ymean',ym),('coef',w)]:readouts[key+'_'+name]=arr
    store('mean64',desc,held_desc)
    store('clue_pca24',(desc-cm)@cv,(held_desc-cm)@cv)
    for s in SEEDS:
        for arm in ('random',*ARMS):
            z,q=fit_once(arm,s,tr,ta,te,fixed,donors)
            key=f'{arm}_{s}'
            store(key,z,q)
            if arm=='fixed':
                store(f'fixed_plus_mean_{s}',np.column_stack((desc,z)),np.column_stack((held_desc,q)))
            print('fit',key,flush=True)
    np.savez_compressed(ROOT/'models'/'ridge_readouts.npz',**readouts)
    np.savez_compressed(ROOT/'results'/'frozen_predictions.npz',**held_predictions)
    np.savez_compressed(ROOT/'results'/'frozen_codes.npz',**held_codes)
    print('Saved all observed-only predictions.',flush=True)
if __name__=='__main__':
    main()
