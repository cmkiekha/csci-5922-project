"""Replay a real P40 clue-average projection and the held effective-rank calculation."""
import sys
from pathlib import Path
import json
import numpy as np
pilot=Path(__file__).resolve().parents[1]/'code'/'pilots'/'P40'
if pilot.is_dir():sys.path.insert(0,str(pilot))
from context40 import INNER,OUTER,ROOT
from views40 import attach
from model40 import load_model
from probes40 import outcome,encode
import torch
import pandas as pd
def main():
    torch.set_num_threads(1)
    tr=[r for r in attach(INNER,True) if r['pairs'] is not None]
    te=[r for r in attach([OUTER],False) if r['condition']=='hard']
    x=outcome(tr,'context'); mean=x.mean(0); _,s,vt=np.linalg.svd(x-mean,full_matrices=False)
    share=np.square(s)/np.square(s).sum()
    row=next(i for i,r in enumerate(tr) if (r['path'],r['draw'],r['condition'])==(127598,20,'hard'))
    axes=vt[:24].T
    # Orient signs for the printed example. Flipping a PC and its fitted coefficient preserves predictions.
    axes*=np.where(axes[np.abs(axes).argmax(0),np.arange(24)]>=0,1.,-1.)
    projected=(x[row]-mean)@axes
    ranks=[]
    for seed in (11,17,31):
        model,_=load_model('genuine',seed,'warm')
        z=encode(model.encoder,te)
        avg=pd.DataFrame(z).groupby([r['path'] for r in te]).mean().to_numpy()
        e=np.maximum(np.linalg.eigvalsh(np.cov(avg.T)),0)[::-1]
        p=e[e>1e-12]/e.sum()
        ranks.append(dict(seed=seed,pc1_fraction=float(p[0]),effective_rank=float(np.exp(-np.sum(p*np.log(p))))))
    vals=dict(n_training_queries=len(x),input_width=x.shape[1],held_queries=len(te),retained_variance=float(share[:24].sum()),
          first_pc_fraction=float(share[0]),path=127598,draw=20,condition='hard',
          first_five_clue_means=x[row,:5].tolist(),first_five_pc_scores=projected[:5].tolist(),held_code_geometry=ranks)
    print(json.dumps(vals,indent=2))
if __name__=='__main__':main()
