"""Fold-specific paths and the project's previously audited reference training recipe."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'P38'))
import support_fit as ref

ROOT = Path(os.environ.get('P39_WORK',ref.PACKAGE/'cache'/'p39_fold2')).resolve()
MODELS = ROOT/'models'
RESULTS = ROOT/'results'
OUTER = 2
INNER = (0,1,3,4)
ref.ROOT, ref.MODELS, ref.INNER = ROOT, MODELS, INNER
SEEDS = (11,17,31)
ARMS = ('joint','disabled','once')


def stage_reference(kind, held, block=None):
    """Reuse exact-mask seed-11 support, or fit with that same exclusion recipe."""
    tag = ref.key(held)
    name = f'combiner_{tag}_on{block}.pt' if kind=='block' else f'{kind}_{tag}.pt'
    folder = 'blocks' if kind=='block' else 'models'
    dest = ROOT/folder/name
    if dest.exists():
        return
    earlier = ref.PACKAGE/'cache'
    compatible = [earlier/'p38_fold1'/folder/name]
    if kind=='net':
        compatible.append(earlier/'p35_fold0_v1'/f'net_{tag}_11.pt')
    for src in compatible:
        if src.is_file():
            dest.parent.mkdir(exist_ok=True,parents=True)
            tmp=dest.with_suffix('.copying')
            shutil.copyfile(src,tmp)
            tmp.replace(dest)
            print('reused',src.parent.parent.name,src.name,flush=True)
            return
    if kind=='net':
        ref.fit_net(held)
    elif kind=='block':
        ref.scorer_block(held,block)
    elif kind=='combiner':
        ref.fit_combiner(held)
    else:
        raise ValueError(kind)
