"""Run the locked experiment. Pass the strict package directory and optionally a stage."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[name]='1'
from concurrent.futures import ProcessPoolExecutor,as_completed
from itertools import combinations
import multiprocessing
import sys
import time
from support_fit import INNER,M,ROOT,fit_net,fit_selector,scorer_block,fit_combiner,key

def run_job(job):
    fn,args=job
    fn(*args)
    return fn.__name__,args

def stage(jobs,workers=6):
    with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('fork')) as pool:
        futures=[pool.submit(run_job,job) for job in jobs]
        for future in as_completed(futures):
            print(time.strftime('%H:%M:%S'),*future.result(),flush=True)

if __name__=='__main__':
    what=sys.argv[2] if len(sys.argv)>2 else 'all'
    masks=[M]+[tuple(sorted((*M,i))) for i in INNER]
    triples=[tuple(sorted((*M,i,j))) for i,j in combinations(INNER,2)]
    if what in ('all','support'):
        stage([(fit_net,(h,)) for h in [*masks,*triples]]+[(fit_selector,(h,)) for h in masks])
        jobs=[(scorer_block,(tuple(sorted((*h,j))),j)) for h in masks for j in INNER if j not in h]
        stage(jobs)
        stage([(fit_combiner,(h,)) for h in masks],workers=4)
    if what in ('all','examples'):
        from observations import make_shard
        stage([(make_shard,(block,chunk)) for block in (*INNER,1) for chunk in range(5)])
    if what in ('all','study'):
        from student import fit_student
        stage([(fit_student,(s,a)) for s in (11,17,31) for a in ('labels','genuine','substitute')],workers=3)
        from analyse_p38 import main
        main()
