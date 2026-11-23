"""Matched four-arm P35 fits. Each job evaluates the other half's unseen overlap groups."""
import fcntl
import os
import sys
import time
from pathlib import Path
# A repeated launch of the same output waits without allocating a second PyTorch runtime.
if __name__=='__main__':
    half,seed,arm,mode=int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],sys.argv[5]
    key=f'h{half}_s{seed}_{arm}_{mode}'
    plugin_dir=Path(__file__).resolve().parent
    output_dir=Path(os.environ.get('P35_RESULTS_DIR',plugin_dir/'results')).resolve()
    lock_dir=output_dir/'runs'/'.locks'
    lock_dir.mkdir(exist_ok=True,parents=True)
    job_lock=(lock_dir/f'{key}.lock').open('a')
    fcntl.flock(job_lock,fcntl.LOCK_EX)
    if (output_dir/'runs'/f'{key}.json').exists():
        sys.exit(0)

import numpy as np
import pandas as pd
import torch
from torch.nn import functional as F
from reference import CACHE, C, HERE, SEEDS, p34

OUT = Path(os.environ.get("P35_RESULTS_DIR",HERE / "results")).resolve()
PASSES = (5, 10, 15)


def load_half(i):
    return torch.load(CACHE / f"half{i}.pt",weights_only=False)


def score(model, rec, seed):
    s=torch.from_numpy(rec['ref'][seed])
    return s if model is None else s+model(rec)


def ordinary(s, rec):
    y=torch.from_numpy(rec['target'])
    if y.any() and (~y).any():
        return F.softplus(s[~y][None,:]-s[y][:,None]).mean()
    return s.sum()*0


def margins(x,a,b):
    return x[a][:,None]-x[b][None,:]


def objective(model, unit, seed, paired):
    kind,recs=unit
    scores=[score(model,r,seed) for r in recs]
    loss=sum(ordinary(s,r) for s,r in zip(scores,recs))/len(recs)
    if not paired or kind=='hard':
        return loss
    sa,sb=scores
    if kind=='stable':
        aux=F.smooth_l1_loss(sa-sa.mean(),sb-sb.mean())
    else:
        a,b=[torch.from_numpy(r['target']) for r in recs]
        only_a,only_b=a&~b,b&~a
        if not (only_a.any() and only_b.any()):
            return loss
        aux=(F.softplus(-margins(sa,only_a,only_b)).mean()+F.softplus(margins(sb,only_a,only_b)).mean())/2
    return loss+.25*aux


def ranking(s, rec):
    return np.lexsort((rec['tie'],-s.detach().numpy().astype('float64')))[:20]


@torch.no_grad()
def measure(model, test, seed, passes):
    rows, pairs=[],[]
    for r in test['regular']:
        top=ranking(score(model,r,seed),r)
        ids=r['cand'][top][r['target'][top]]
        rows.append(dict(seed=seed,passes=passes,path=r['path'],group=r['group'],draw=r['draw'],condition=r['condition'],
                         den=r['den'],hits=len(ids),recovered=' '.join(str(v) for v in sorted(ids))))
    for p in test['pairs']:
        a,b=p['views']
        assert np.array_equal(a['cand'],b['cand'])
        sa,sb=(score(model,r,seed) for r in (a,b))
        meta=dict(kind=p['kind'],path=a['path'],partner=b['path'],group=a['group'],t=p['t'],seed=seed,passes=passes)
        if p['kind']=='switch':
            x,y=a['target']&~b['target'],b['target']&~a['target']
            total=int(x.sum()*y.sum())
            # Strict signed margins, ties on either side count as unsuccessful switches.
            both=int(((margins(sa,x,y)>0)&(margins(sb,x,y)<0)).sum())
            pairs.append(dict(meta,eligible=total>0,comparisons=total,successful=both,value=both/total if total else 0.))
        else:
            A,B=set(ranking(sa,a)),set(ranking(sb,b))
            pairs.append(dict(meta,eligible=True,comparisons=len(A|B),successful=len(A&B),value=len(A&B)/len(A|B)))
    return rows,pairs


def csv_write(df,path):
    tmp=path.with_name(path.name+f'.{os.getpid()}.tmp')
    df.to_csv(tmp,index=False,compression={'method':'gzip','mtime':0})
    os.replace(tmp,path)


def run(which,seed,arm,mode):
    out=OUT/'runs';out.mkdir(exist_ok=True,parents=True)
    key=f'h{which}_s{seed}_{arm}_{mode}'
    train,test=load_half(which),load_half(1-which)
    tr_groups={r['group'] for r in train['regular']}
    te_groups={r['group'] for r in test['regular']}
    assert not tr_groups&te_groups
    units=[('hard',[r]) for r in train['regular'] if r['condition']=='hard' and r['target'].any()]
    units.extend((p['kind'],p['views']) for p in train['pairs'] if any(r['target'].any() for r in p['views']))
    if arm=='base':
        rows,pairs=measure(None,test,seed,0)
        elapsed=0.
    else:
        torch.manual_seed(seed)
        model=p34.Correction(arm)
        optimizer=torch.optim.AdamW(model.parameters(),lr=C.COMBINER['lr'],weight_decay=1e-4)
        rng=np.random.default_rng(seed)
        size=C.COMBINER['batch']
        rows,pairs=[],[]
        start=time.perf_counter()
        for ep in range(1,16):
            model.train()
            order=rng.permutation(len(units))
            for k in range(0,len(order),size):
                batch=order[k:k+size]
                optimizer.zero_grad()
                for i in batch:
                    loss=objective(model,units[i],seed,mode=='paired')/len(batch)
                    if not torch.isfinite(loss): raise ValueError('Nonfinite training loss')
                    loss.backward()
                optimizer.step()
            if ep in PASSES:
                a,b=measure(model.eval(),test,seed,ep)
                rows.extend(a);pairs.extend(b)
                print(key,'pass',ep,round(time.perf_counter()-start,1),'seconds',flush=True)
        elapsed=time.perf_counter()-start
    for records,tag in [(rows,'ordinary'),(pairs,'pairs')]:
        df=pd.DataFrame(records).assign(train_half=which,arm=arm,mode=mode)
        csv_write(df,out/f'{key}_{tag}.csv.gz')
    from reference import save
    if arm!='base':
        save(dict(weights=model.state_dict(),train_half=which,seed=seed,arm=arm,supervision=mode,
                  passes=15),CACHE/f'{key}_last.pt')
    import json
    (out/f'{key}.json').write_text(json.dumps(dict(train_half=which,seed=seed,arm=arm,mode=mode,units=len(units),seconds=elapsed)))


if __name__=='__main__':
    run(half,seed,arm,mode)
