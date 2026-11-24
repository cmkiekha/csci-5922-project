"""Run the complete CPU pilot from the P34b project environment and save resumable outputs."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path)
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--local-reference',action='store_true',help='Run the separately documented sensitivity study against a reconstructed baseline.')
    args=p.parse_args()
    if args.workers<1: p.error('--workers must be positive')
    package=args.package.resolve()
    cache=Path(os.environ.get('P35_CACHE_DIR',package/'cache'/'p35_fold0_v1')).resolve()
    results=Path(os.environ.get('P35_RESULTS_DIR',HERE/'results')).resolve()
    logs=cache/'logs'
    logs.mkdir(exist_ok=True,parents=True)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    if args.local_reference:
        env['P35_LOCAL_REFERENCE']='1'
    else:
        env.pop('P35_LOCAL_REFERENCE',None)
    def job(task):
        script,argv,marker=task
        if marker.exists(): return
        name=script[:-3]+'_'+'_'.join(map(str,argv))
        with (logs/(name+'.log')).open('w') as out:
            subprocess.run([sys.executable,str(HERE/script),str(package),*map(str,argv)],env=env,stdout=out,
                           stderr=subprocess.STDOUT,check=True)
        if not marker.exists(): raise RuntimeError(f'Missing output for {name}')
    def parallel(items):
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            list(ex.map(job,items))
    if not (cache/'imported_reference.json').exists():
        parallel([('reference.py',[f],cache/(f'scorer_inputs_{f}.pt' if f else 'net_0_31.pt')) for f in range(5)])
        job(('reference.py',['scorer'],cache/'scorer_31.pt'))
    parallel([('queries.py',[h],cache/f'half{h}.pt') for h in (0,1)])
    import pandas as pd
    for h in (0,1):
        audit=pd.read_csv(cache/'audit'/f'baseline_half{h}.csv.gz')
        if (audit.hits_x!=audit.hits_y).any() and not args.local_reference:
            raise RuntimeError('The earlier prepared cache differs from the archive. See reference audit.')
    jobs=[]
    for seed in (11,17,31):
        for arm,mode in [('base','frozen'),('separate','ordinary'),('separate','paired'),('nongraph','ordinary'),('nongraph','paired')]:
            for half in (0,1):
                key=f'h{half}_s{seed}_{arm}_{mode}'
                jobs.append(('train.py',[half,seed,arm,mode],results/'runs'/(key+'.json')))
    parallel(jobs)
    subprocess.run([sys.executable,str(HERE/'analyse.py')],check=True,env=env)
    subprocess.run([sys.executable,str(HERE/'opportunity.py'),str(package)],check=True,env=env)


if __name__=='__main__':
    main()
