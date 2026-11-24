"""Run with python run40.py /path/to/primekg-pathway-completion [stage]."""
import os
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[key]='1'
import sys
from itertools import combinations
from context40 import *
from run_p39 import stage
if __name__=='__main__':
    part=sys.argv[2] if len(sys.argv)>2 else 'all'
    if part not in ('all','prep','views','fit','analysis'):
        raise ValueError(part)
    if part in ('all','prep'):
        masks=[(OUTER,)]+[tuple(sorted((OUTER,i))) for i in INNER]
        triples=[tuple(sorted((OUTER,i,j))) for i,j in combinations(INNER,2)]
        stage(stage_reference,[('net',h) for h in masks+triples],5)
        stage(stage_reference,[('block',tuple(sorted((*h,j))),j) for h in masks for j in INNER if j not in h],5)
        stage(stage_reference,[('combiner',h) for h in masks],3)
        from graphs39 import build_shard
        stage(build_shard,[(b,k) for b in (*INNER,OUTER) for k in range(5)],5)
    if part in ('all','views'):
        from views40 import prepare
        prepare()
    if part in ('all','fit'):
        from model40 import fit_all
        fit_all()
    if part in ('all','analysis'):
        from analysis40 import analyse
        analyse()
