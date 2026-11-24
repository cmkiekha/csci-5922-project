"""Supplemental paired test of sensitivity to missing observed-clue edges at inference."""
from context40 import ROOT,OUTER,INNER,SEEDS,ref
from model40 import load_model,obs_batch
from views40 import attach,batch_views,donor_indices
from probes40 import compare,encode,ridge,outcome
from joint39 import collate
from p37_metrics import estimates
import torch
import numpy as np
import pandas as pd

@torch.no_grad()
def main():
    torch.set_num_threads(1)
    dest=ROOT/'results'
    assert (dest/'rankings.npz').is_file()
    train=[r for r in attach(INNER,True) if r['pairs'] is not None]
    hard=[r for r in attach([OUTER],True) if r['condition']=='hard']
    truth,out=outcome(train,'target'),outcome(hard,'target')
    mu=truth.mean(0);donors=donor_indices(hard)
    kg=ref.data.load();records=[]
    for arm in ('genuine','ordinary21','shuffled'):
        for s in SEEDS:
            for phase in ('warm','final'):
                model,_=load_model(arm,s,phase)
                tr=encode(model.encoder,train)
                observed=[];cut=[];ranks=np.zeros((len(hard),2))
                for i in range(0,len(hard),16):
                    rows=hard[i:i+16]; view,candidates=obs_batch(rows)
                    alt=(view[0],torch.zeros_like(view[1]),view[2])
                    observed.append(model.encoder(view).numpy());cut.append(model.encoder(alt).numpy())
                    if phase=='final':
                        batch=collate(rows)
                        for k,v in enumerate((view,alt)):
                            scores=model(batch,v,candidates).numpy()
                            for j,(r,values) in enumerate(zip(rows,scores)):
                                ix=np.lexsort((kg.tie[r['pool']],-values.astype('float64')))[:20]
                                ranks[i+j,k]=100.*r['y'][ix].sum()/r['den']
                a,_=compare(ridge(tr,truth,np.vstack(observed))-mu,out-mu,donors)
                b,_=compare(ridge(tr,truth,np.vstack(cut))-mu,out-mu,donors)
                for i,r in enumerate(hard):
                    base=dict(path=r['path'],group=r['group'],draw=r['draw'],seed=s,arm=arm,phase=phase)
                    records.append(dict(**base,endpoint='ridge',full=a[i],zero=b[i]))
                    if phase=='final':
                        records.append(dict(**base,endpoint='recall',full=ranks[i,0],zero=ranks[i,1]))
    table=pd.DataFrame(records)
    table.to_csv(dest/'context_edge_ablation_queries.csv.gz',index=False)
    results=[]
    for (arm,phase,endpoint),group in table.groupby(['arm','phase','endpoint']):
        path=group.groupby(['path','group'])[['full','zero']].mean()
        v,lo,hi=estimates(path.full-path.zero)
        results.append(dict(arm=arm,phase=phase,endpoint=endpoint,full=path.full.mean(),zero_edges=path.zero.mean(),delta=v,low=lo,high=hi))
    pd.DataFrame(results).to_csv(dest/'context_edge_ablation.csv',index=False)

if __name__=='__main__':
    main()
