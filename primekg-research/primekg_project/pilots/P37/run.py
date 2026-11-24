"""Run P37 using a strict PrimeKG checkout with the P35 reconstructed baseline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('workers must be positive')
    package = args.package.resolve()
    cache = Path(os.environ.get('P37_CACHE_DIR',package/'cache'/'p37_v1'))
    logs = cache/'logs'
    logs.mkdir(parents=True,exist_ok=True)
    env = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    def task(job):
        script,cmd,outputs = job
        if all((cache/o).is_file() for o in outputs):
            return
        dest = logs/('_'.join([script,*cmd])+'.log')
        with dest.open('w') as log:
            subprocess.run([sys.executable,str(HERE/script),str(package),*cmd],
                           stdout=log,stderr=subprocess.STDOUT,env=env,check=True)
        if not all((cache/o).is_file() for o in outputs):
            raise RuntimeError(f'Missing outputs for {dest.name}')
    def stage(jobs):
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            list(executor.map(task,jobs))
    stage([('retriever.py',['prepare',str(i)],[f'train_{i}.pt']) for i in range(8)])
    stage([('retriever.py',['fit',str(seed),arm],[f'{arm}_{seed}.pt'])
           for arm in ('set','additive') for seed in (11,17,31)])
    stage([('evaluate.py',[str(i)],[f'eval_{i}.npz',f'eval_{i}.csv.gz']) for i in range(12)])
    subprocess.run([sys.executable,str(HERE/'analyse.py'),str(package)],check=True,env=env)


if __name__=='__main__':
    main()
