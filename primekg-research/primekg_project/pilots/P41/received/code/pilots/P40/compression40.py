"""Exploratory after the locked decision: train-only PCA bottleneck in the common descriptor probe."""
import numpy as np
import pandas as pd
from context40 import ROOT,INNER,OUTER
from views40 import attach,donor_indices
from probes40 import outcome,ridge,compare
from p37_metrics import estimates

def main():
    dst=ROOT/'results'
    assert (dst/'checks.json').is_file()
    train=[r for r in attach(INNER,True) if r['pairs'] is not None]
    test=[r for r in attach([OUTER],True) if r['condition']=='hard']
    a,b=outcome(train,'context'),outcome(test,'context')
    truth,t=outcome(train,'target'),outcome(test,'target');mu=truth.mean(0)
    xm=a.mean(0)
    _,_,vt=np.linalg.svd(a-xm,full_matrices=False)
    donors=donor_indices(test)
    table=pd.DataFrame([{k:r[k] for k in ('path','group','draw')} for r in test])
    for width in (1,24,64):
        basis=vt[:width].T
        y=ridge((a-xm)@basis,truth,(b-xm)@basis)
        table['pca'+str(width)],_=compare(y-mu,t-mu,donors)
    orig=pd.read_csv(dst/'probe_queries.csv.gz').query("phase=='warm' and probe=='ridge'").groupby(['path','group','draw','arm']).accuracy.mean().unstack().reset_index()
    table=table.merge(orig[['path','group','draw','genuine','descriptor']],on=['path','group','draw'],validate='one_to_one')
    assert np.array_equal(table.pca64,table.descriptor)
    path=table.groupby(['path','group']).mean(numeric_only=True)
    out=[]
    for arm in ('pca1','pca24','pca64'):
        for ref in ('genuine','chance'):
            d=path[arm]-(50. if ref=='chance' else path[ref]);v,lo,hi=estimates(d)
            out.append(dict(arm=arm,ref=ref,accuracy=path[arm].mean(),delta=v,low=lo,high=hi))
    table.to_csv(dst/'compression_queries.csv.gz',index=False)
    pd.DataFrame(out).to_csv(dst/'compression.csv',index=False)
if __name__=='__main__':
    main()
