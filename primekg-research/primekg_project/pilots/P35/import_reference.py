"""Prepare a separate P35 cache from the original team's fold-0 weights and P33 score combiner."""
import hashlib
import json
from pathlib import Path
import sys
import torch
from reference import B, CACHE, SEEDS, p33, save


def main():
    source=Path(sys.argv[2]).resolve()
    files={s: source/'models'/f'motif_partial_held0_strict_seed{s}.pt' for s in SEEDS}
    scorers=source/'p33'/'scorers.pt'
    inputs=[*files.values(),scorers]
    for f in inputs:
        if not f.is_file():
            raise FileNotFoundError(f)
    if CACHE.exists() and any(CACHE.iterdir()):
        raise ValueError('Use a fresh P35_CACHE_DIR for an imported reference.')
    parts=torch.load(scorers,map_location='cpu',weights_only=False)
    loaded={}
    for s,f in files.items():
        state=torch.load(f,map_location='cpu',weights_only=True)
        model=B.Ranker('motif',s)
        model.load_state_dict(state,strict=True)
        assert (0,s) in parts
        g=p33.evidence.Scorer(2*len(p33.SOURCES),len(p33.evidence.KINDS))
        g.load_state_dict(parts[(0,s)]['state'],strict=True)
        loaded[s]=state
    for s,state in loaded.items():
        save(state,CACHE/f'net_0_{s}.pt')
        save(parts[(0,s)],CACHE/f'scorer_{s}.pt')
    manifest={str(f.relative_to(source)):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs}
    (CACHE/'imported_reference.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    main()
