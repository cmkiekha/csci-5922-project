"""Bind the audited nested reference and scorer to this experiment's holdout."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'P39'))
import context39 as prev

ref = prev.ref
ROOT = Path(os.environ.get('P40_WORK', ref.PACKAGE/'cache'/'p40_fold3')).resolve()
OUTER, INNER, SEEDS = 3, (0,1,2,4), (11,17,31)
ARMS = ('static21','ordinary21','ordinary15','genuine','shuffled')
for module in (prev, ref):
    module.ROOT, module.MODELS, module.RESULTS = ROOT, ROOT/'models', ROOT/'results'
    module.OUTER, module.INNER = OUTER, INNER
ref.M = (OUTER,)

def stage_reference(kind, held, block=None):
    tag = ref.key(held)
    name = f'combiner_{tag}_on{block}.pt' if kind=='block' else f'{kind}_{tag}.pt'
    subdir = 'blocks' if kind=='block' else 'models'
    old, new = ref.PACKAGE/'cache'/'p39_fold2'/subdir/name, ROOT/subdir/name
    if old.exists() and not new.exists():
        new.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(old,new.with_suffix('.tmp'))
        new.with_suffix('.tmp').replace(new)
    else:
        prev.stage_reference(kind,held,block)
