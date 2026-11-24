"""Run one registered seed-11 six-view feasibility fit and score its opposite overlap groups."""
import json
from pathlib import Path
import sys
import time
import numpy as np
import pandas as pd
import torch
from reference import C, CACHE, save
from six_view import SixViewCorrection
from train import OUT, csv_write, load_half, measure, objective


def run(half,readout):
    training, test = load_half(half), load_half(1-half)
    assert not {r['group'] for r in training['regular']} & {r['group'] for r in test['regular']}
    units = [('hard',[r]) for r in training['regular'] if r['condition']=='hard' and r['target'].any()]
    units.extend((p['kind'],p['views']) for p in training['pairs'] if any(r['target'].any() for r in p['views']))
    seed=11
    torch.manual_seed(seed)
    model=SixViewCorrection(readout)
    opt=torch.optim.AdamW(model.parameters(), lr=C.COMBINER['lr'], weight_decay=1e-4)
    rng=np.random.default_rng(seed)
    size=C.COMBINER['batch']
    start=time.perf_counter()
    for ep in range(5):
        order=rng.permutation(len(units))
        for i in range(0,len(order),size):
            batch=order[i:i+size]
            opt.zero_grad()
            for j in batch:
                loss=objective(model,units[j],seed,True)/len(batch)
                if not torch.isfinite(loss): raise ArithmeticError('Nonfinite training loss')
                loss.backward()
            opt.step()
        print('pass',ep+1,'seconds',round(time.perf_counter()-start,1),flush=True)
    rows,pairs=measure(model.eval(),test,seed,5)
    dest=OUT/'six_view'
    dest.mkdir(exist_ok=True,parents=True)
    key=f'h{half}_{readout}'
    for tag,data in [('ordinary',rows),('pairs',pairs)]:
        csv_write(pd.DataFrame(data).assign(train_half=half,readout=readout),dest/f'{key}_{tag}.csv.gz')
    save(dict(weights=model.state_dict(),train_half=half,seed=seed,readout=readout,passes=5),CACHE/f'six_{key}_last.pt')
    (dest/f'{key}.json').write_text(json.dumps(dict(half=half,readout=readout,passes=5,seed=seed,
        units=len(units),parameters=sum(p.numel() for p in model.parameters()),seconds=time.perf_counter()-start)))


if __name__=='__main__':
    run(int(sys.argv[2]),sys.argv[3])
