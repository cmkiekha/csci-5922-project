"""P39 runner. Use the strict PrimeKG package path and optionally a named stage."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable]='1'
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations
import multiprocessing
import sys
import time
from context39 import OUTER,INNER,SEEDS,ARMS,ROOT,stage_reference


def stage(fn,jobs,workers):
    with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('fork')) as pool:
        futures={pool.submit(fn,*job):job for job in jobs}
        for future in as_completed(futures):
            future.result()
            print(time.strftime('%H:%M:%S'),fn.__name__,futures[future],flush=True)


if __name__=='__main__':
    part=sys.argv[2] if len(sys.argv)>2 else 'all'
    allowed=('all','reference','examples','fit','score')
    if part not in allowed:
        raise ValueError(f'Choose one of {allowed}')
    masks=[(OUTER,)]+[tuple(sorted((OUTER,i))) for i in INNER]
    triples=[tuple(sorted((OUTER,i,j))) for i,j in combinations(INNER,2)]
    if part in ('all','reference'):
        stage(stage_reference,[('net',h) for h in masks+triples],6)
        stage(stage_reference,[('block',tuple(sorted((*h,j))),j) for h in masks for j in INNER if j not in h],6)
        stage(stage_reference,[('combiner',h) for h in masks],3)
    if part in ('all','examples'):
        from graphs39 import build_shard
        stage(build_shard,[(b,k) for b in (*INNER,OUTER) for k in range(5)],6)
    if part in ('all','fit'):
        from joint39 import fit
        stage(fit,[(s,a) for s in SEEDS for a in ARMS],3)
    if part in ('all','score'):
        from analysis39 import main
        main()
