"""Train and report the six fits in SIX_VIEW_PLAN, using the prepared P35 query caches."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import pandas as pd
from analyse import interval
from train import CACHE, HERE, OUT

DEST=OUT/'six_view'


def task(job):
    half,readout=job
    key=f'h{half}_{readout}'
    if (DEST/f'{key}.json').exists():
        return
    with (CACHE/'logs'/f'six_{key}.log').open('w') as log:
        subprocess.run([sys.executable,str(HERE/'six_fit.py'),sys.argv[1],str(half),readout],
                       stdout=log,stderr=subprocess.STDOUT,check=True,
                       env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path)
    p.add_argument('--workers',type=int,default=2)
    args=p.parse_args()
    if args.workers<1: p.error('workers must be positive')
    DEST.mkdir(exist_ok=True,parents=True)
    jobs=[(h,mode) for mode in ['full','uniform','learned'] for h in [0,1]]
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(task,jobs))
    frames={}
    for tag in ['ordinary','pairs']:
        df=pd.concat([pd.read_csv(DEST/f'h{h}_{m}_{tag}.csv.gz',keep_default_na=False) for h,m in jobs],ignore_index=True)
        frames[tag]=df
        df.to_csv(DEST/f'{tag}_predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    ordinary=frames['ordinary']
    assert len(ordinary)==132*4*2*3
    assert not ordinary.duplicated(['path','draw','condition','readout']).any()
    ordinary['recall']=100*ordinary.hits/ordinary.den
    metrics=[]; contrasts=[]
    for name,df in ordinary.groupby('condition'):
        w=df.groupby(['path','group','readout']).recall.mean().unstack('readout')
        for m in w:
            metrics.append(dict(condition=name,readout=m,recall=w[m].mean()))
        for left,right in [('learned','full'),('learned','uniform'),('uniform','full')]:
            contrasts.append(dict(condition=name,left=left,right=right,**interval(w[left]-w[right])))
    pd.DataFrame(metrics).to_csv(DEST/'recall.csv',index=False)
    pd.DataFrame(contrasts).to_csv(DEST/'contrasts.csv',index=False)
    diagnostics=[]
    for kind,rows in frames['pairs'].groupby('kind'):
        for pop,df in [('all',rows),('eligible',rows[rows.eligible])]:
            for m,values in df.groupby('readout'):
                diagnostics.append(dict(kind=kind,population=pop,readout=m,episodes=len(values),
                                        anchors=values.path.nunique(),percent=100*values.groupby('path').value.mean().mean()))
    pd.DataFrame(diagnostics).to_csv(DEST/'pair_diagnostics.csv',index=False)
    pd.DataFrame([json.loads((DEST/f'h{h}_{m}.json').read_text()) for h,m in jobs]).to_csv(DEST/'compute.csv',index=False)
    print(pd.DataFrame(contrasts).to_string(index=False))


if __name__=='__main__':
    main()
