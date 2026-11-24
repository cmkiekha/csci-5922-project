"""Export P40's training-only PCA and ridge controls; compare every held decision."""
from pathlib import Path
import sys
pilot=Path(__file__).resolve().parents[1]/'code'/'pilots'/'P40'
if pilot.is_dir():sys.path.insert(0,str(pilot))
import numpy as np
import pandas as pd
from context40 import INNER,OUTER,ROOT
from views40 import attach,donor_indices
from probes40 import outcome,compare
from scipy.linalg import solve
def main():
    train=[r for r in attach(INNER,True) if r['pairs'] is not None]
    held=[r for r in attach([OUTER],True) if r['condition']=='hard']
    x=outcome(train,'context');y=outcome(train,'target')
    q=outcome(held,'context');truth=outcome(held,'target');im=donor_indices(held)
    xm=x.mean(0);ym=y.mean(0)
    _,s,vt=np.linalg.svd(x-xm,full_matrices=False)
    axes=vt.T.copy()
    axes*=np.where(axes[np.abs(axes).argmax(0),np.arange(64)]>=0,1.,-1.)
    saved=dict(clue_training_mean=xm,clue_pca_axes=axes,clue_singular_values=s,hidden_training_mean=ym)
    archived=pd.read_csv(ROOT/'results'/'compression_queries.csv.gz').set_index(['path','group','draw'])
    order=[(r['path'],r['group'],r['draw']) for r in held]
    for k in (1,24,64):
        z=(x-xm)@axes[:,:k];zm=z.mean(0);a=z-zm
        w=solve(a.T@a+10.*np.eye(k),a.T@(y-ym),assume_a='pos')
        yhat=((q-xm)@axes[:,:k]-zm)@w
        got,_=compare(yhat,truth-ym,im)
        np.testing.assert_equal(got,archived.loc[order,'pca'+str(k)].to_numpy())
        saved[f'ridge_{k}_weights']=w;saved[f'ridge_{k}_input_mean']=zm
    np.savez_compressed(Path(sys.argv[2]),**saved)
    print('All 1,632 held decisions match the archived PCA controls.')
if __name__=='__main__':main()
