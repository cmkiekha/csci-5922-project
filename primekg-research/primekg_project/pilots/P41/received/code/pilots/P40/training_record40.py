"""Export compact, human-readable training histories and reference exclusions."""
from hashlib import sha256
import pandas as pd
import torch
from context40 import ROOT,SEEDS,ARMS,ref
from model40 import snapshot
def main():
    dest=ROOT/'results'
    detail=[]
    for seed in SEEDS:
        for arm in ARMS:
            first=torch.load(snapshot(arm,seed,'warm'),weights_only=True)
            final=torch.load(snapshot(arm,seed,'final'),weights_only=True)
            nw=len(first['loss'])
            assert final['loss'][:nw]==first['loss']
            for i,v in enumerate(final['loss']):
                phase='warm' if i<nw else 'final'
                obj='latent' if phase=='warm' and arm in ('genuine','shuffled') else 'ranking'
                detail.append(dict(seed=seed,arm=arm,phase=phase,pass_within_phase=(i+1 if phase=='warm' else i+1-nw),
                                   objective=obj,loss=v,training_queries=final['n']))
    pd.DataFrame(detail).to_csv(dest/'training_history.csv',index=False)
    kg=ref.data.load(); records=[]
    for f in sorted((ROOT/'models').glob('*.pt')):
        if f.name.startswith('p40_'):
            continue
        held=tuple(map(int,f.stem.split('_')[1].split('-')))
        assert 3 in held
        train=ref.fitting(kg,held)
        records.append(dict(file=f.name,excluded_folds=ref.key(held),training_paths=len(train),
                            training_groups=len(set(kg.groups[train])),sha256=sha256(f.read_bytes()).hexdigest(),seed=11))
    pd.DataFrame(records).to_csv(dest/'reference_manifest.csv',index=False)
if __name__=='__main__':
    main()
