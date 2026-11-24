"""Common cross-fitted linear readout and native latent space checks (after freezing ranks)."""
import numpy as np
import pandas as pd
import torch
from scipy.linalg import solve
from context40 import INNER,OUTER,ROOT,SEEDS
from views40 import attach,batch_views,donor_indices,features
from model40 import load_model,PredictHidden
from p37_metrics import estimates

def outcome(rows,view):
    d=features().numpy()
    return np.array([d[ids[m],:64].mean(0) for ids,_,m in (r[view] for r in rows)],dtype=np.float64)

@torch.no_grad()
def encode(module,rows,view='context'):
    return np.concatenate([module(batch_views([r[view] for r in rows[i:i+128]])).numpy()
                           for i in range(0,len(rows),128)])

def ridge(x,y,x_test):
    x=np.asarray(x,dtype=np.float64); x_test=np.asarray(x_test,dtype=np.float64)
    xm=x.mean(0);ym=y.mean(0);xc=x-xm
    coef=solve(xc.T@xc+10.*np.eye(x.shape[1]),xc.T@(y-ym),assume_a='pos')
    return (x_test-xm)@coef+ym

def cosine(x,y):
    return (x*y).sum(1)/np.maximum(1e-12,np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1))

def compare(x,y,donors):
    diff=cosine(x,y)-cosine(x,y[donors])
    return 100*((diff>0)+.5*(diff==0)),diff

def spread(x,rows):
    avg=pd.DataFrame(x).groupby([r['path'] for r in rows]).mean().to_numpy()
    val=np.maximum(np.linalg.eigvalsh(np.cov(avg.T)),0)
    p=val[val>1e-12]/max(val.sum(),1e-12)
    return np.sqrt(np.diag(np.cov(avg.T))).mean(),np.exp(-np.sum(p*np.log(p))) if len(p) else 0.

def probes():
    train=[r for r in attach(INNER,True) if r['pairs'] is not None]
    test=[r for r in attach([OUTER],True) if r['condition']=='hard']
    destination=ROOT/'results'
    truth,out=outcome(train,'target'),outcome(test,'target')
    donors=donor_indices(test)
    assigned=[]
    for subset,rows,imap in [('train',train,donor_indices(train)),('held_hard',test,donors)]:
        for r,j in zip(rows,imap):
            other=rows[j]
            assert r['group']!=other['group'] and all(r[k]==other[k] for k in ('draw','condition','fold'))
            assigned.append(dict(split=subset,path=r['path'],group=r['group'],draw=r['draw'],condition=r['condition'],
                donor_path=other['path'],donor_group=other['group'],size=r['size'],donor_size=other['size']))
    pd.DataFrame(assigned).to_csv(destination/'donors.csv.gz',index=False)
    allrows=[]; spreads=[]; native_geometry=[]
    def record(arm,seed,phase,method,result):
        acc,gap=result
        for row,hit,margin in zip(test,acc,gap):
            allrows.append(dict(path=row['path'],group=row['group'],draw=row['draw'],arm=arm,seed=seed,
               phase=phase,probe=method,accuracy=hit,cos_margin=margin))
    mu=truth.mean(0)
    for phase in ('warm','final'):
        for arm in ('ordinary21','ordinary15','genuine','shuffled','descriptor'):
            for seed in SEEDS:
                if arm=='descriptor':
                    tr,te=outcome(train,'context'),outcome(test,'context')
                else:
                    model,st=load_model(arm,seed,phase)
                    tr,te=encode(model.encoder,train),encode(model.encoder,test)
                pred=ridge(tr,truth,te)
                record(arm,seed,phase,'ridge',compare(pred-mu,out-mu,donors))
                sd,eff=spread(te,test)
                spreads.append(dict(arm=arm,seed=seed,phase=phase,mean_coordinate_sd=sd,effective_rank=eff))
                if phase=='warm' and arm in ('genuine','shuffled'):
                    native=PredictHidden(model.encoder)
                    native.load_state_dict(st['latent']); native.eval()
                    with torch.no_grad():
                        pred_z=native.predictor(torch.from_numpy(te)).numpy()
                    tar=encode(native.target,test,'target')
                    right=cosine(pred_z,tar); wrong=cosine(pred_z,tar[donors])
                    unit=tar/np.maximum(1e-12,np.linalg.norm(tar,axis=1,keepdims=True))
                    offdiag=(np.square(unit.sum(0)).sum()-len(tar))/(len(tar)*(len(tar)-1))
                    native_geometry.append(dict(arm=arm,seed=seed,true_cosine=right.mean(),donor_cosine=wrong.mean(),
                                              target_pairwise_cosine=offdiag))
                    record(arm,seed,phase,'native',compare(pred_z,tar,donors))
    pd.DataFrame(native_geometry).to_csv(destination/'native_geometry.csv',index=False)
    scores=pd.DataFrame(allrows)
    scores.to_csv(destination/'probe_queries.csv.gz',index=False)
    pd.DataFrame(spreads).to_csv(destination/'spread.csv',index=False)
    path=scores.groupby(['phase','probe','arm','path','group']).accuracy.mean().reset_index()
    stats=[]
    for (phase,probe),rows in path.groupby(['phase','probe']):
        wide=rows.pivot(index=['path','group'],columns='arm',values='accuracy')
        for arm in wide:
            for against in (['chance']+[c for c in ('shuffled','descriptor','ordinary15','ordinary21') if c in wide] if arm=='genuine' else ['chance']):
                vals=wide[arm]-(wide[against] if against!='chance' else 50.)
                v,lo,hi=estimates(vals)
                stats.append(dict(phase=phase,probe=probe,arm=arm,ref=against,accuracy=wide[arm].mean(),
                             delta=v,low=lo,high=hi))
    pd.DataFrame(stats).to_csv(destination/'probe_summary.csv',index=False)
