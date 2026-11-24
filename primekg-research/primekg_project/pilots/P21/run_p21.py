"""P21: score saved GNNs after evidence disappears BEFORE candidate retrieval.

Run with the P18-P20 bundle's environment and --base path. Outputs contain no
reserved predictions. A fixed-pool arm isolates downstream susceptibility;
a rebuilt-pool arm measures the combined retrieval and local-context effect.
This script does not train, tune, or select models using its results.
"""
from pathlib import Path
import argparse, concurrent.futures, hashlib, json, os, sys, time
P=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base',type=Path,default=P.parents[2]/'motif_stage3')
parser.add_argument('--workers',type=int,default=4)
args=parser.parse_args()
BASE=args.base.resolve();sys.path.insert(0,str(BASE))
import next_stage as n
import motif_core as c
import stage2 as old
import numpy as np
import pandas as pd
import torch
CONF=json.loads((P/'protocol.json').read_text());OUT=P/'results';OUT.mkdir(exist_ok=True)
MODELS={};PRE=None

def init():
    global PRE
    torch.set_num_threads(1);PRE=c.load_model()
    for arm in CONF['trained_arms']:
        for seed in CONF['seeds']:
            model=n.NextRanker(arm,seed)
            model.load_state_dict(torch.load(BASE/'results'/f'{arm}_{seed}.pt',weights_only=True)['state_dict'])
            MODELS[arm,seed]=model.eval()

def job(spec):
    u,draw,condition=spec
    assert u in set(c.pk.valid) and u not in set(c.pk.test)
    context,active,excluded,truth=old.query(u,'hard',draw)
    m,allowed=c.masked_membership(u,'dev');assert allowed.all()
    intact=torch.load(n.file_for('dev',u,draw,'hard'),weights_only=False)
    assert np.array_equal(context,intact['clues'])
    scores=old.fixed_scores(context,m,condition) # hidden targets not arguments
    records=[];audit=[]
    for policy,pool in [('fixed_intact_pool',intact['pool']),('rebuild_after_deletion',scores['pool'])]:
        proteins=np.r_[context,pool];assert len(proteins)==len(set(proteins))
        graph=old.graph(proteins,active,m,condition)
        removed=(1,4) if condition=='no_ppi' else (2,5)
        assert not torch.isin(graph.edge_type,torch.tensor(removed)).any()
        view=c.prefix(PRE,graph)
        visible=~np.isin(pool,excluded);target=np.isin(pool,truth)&visible
        row=dict(pool=pool,views=[view],visible=visible,target=target,den=len(truth)-5)
        common=dict(path=int(c.pk.ids[u]),group=int(c.pk.groups[u]),draw=draw,
                    condition=condition,policy=policy,hidden=row['den'])
        audit.append(dict(**common,pool_size=len(pool),retrieved_targets=int(target.sum()),
            coverage=float(target.sum()/row['den']),ceiling=float(min(20,target.sum())/row['den']),
            graph_nodes=graph.num_nodes,graph_edges=graph.num_edges,
            pool_changed=not np.array_equal(pool,intact['pool'])))
        with torch.no_grad():
            for (arm,seed),model in MODELS.items():
                hits,recall=c.evaluate_scores(row,model(row).numpy())
                records.append(dict(**common,arm=arm,seed=seed,hits=hits,recall=recall))
            for arm in ['vote','walk','rrf']:
                hits,recall=c.evaluate_scores(row,scores[arm][pool])
                records.append(dict(**common,arm=arm,seed=0,hits=hits,recall=recall))
    return records,audit

def main():
    started=time.monotonic()
    jobs=[(int(u),draw,condition) for condition in CONF['conditions'] for draw in CONF['draws'] for u in c.pk.valid]
    inputs={str(x.relative_to(BASE)):hashlib.sha256(x.read_bytes()).hexdigest() for x in
        [BASE/'data/pilot/edges.npz',BASE/'motif_core.py',BASE/'stage2.py',BASE/'next_stage.py']+
        [BASE/'results'/f'{a}_{s}.pt' for a in CONF['trained_arms'] for s in CONF['seeds']]}
    (OUT/'input_manifest.json').write_text(json.dumps(inputs,indent=2))
    records=[];audits=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers,initializer=init) as ex:
        for i,(r,a) in enumerate(ex.map(job,jobs,chunksize=3)):
            records+=r;audits+=a
            if (i+1)%100==0:print('evaluated',i+1,'/',len(jobs),'seconds',round(time.monotonic()-started,1),flush=True)
    df=pd.DataFrame(records);ad=pd.DataFrame(audits)
    assert set(df.path).isdisjoint(set(c.pk.ids[c.pk.test]))
    df.to_csv(OUT/'predictions.csv',index=False);ad.to_csv(OUT/'retrieval_audit.csv',index=False)
    # Recompute the previous one-draw frozen-pool neural predictions exactly.
    checks=[]
    for arm in CONF['trained_arms']:
        olddf=pd.read_csv(BASE/'results'/f'{arm}_predictions.csv')
        new=df[(df.arm==arm)&(df.draw==110)&(df.policy=='fixed_intact_pool')]
        merged=new.merge(olddf,on=['path','group','draw','condition','arm','seed'],validate='one_to_one',suffixes=('_new','_old'))
        assert len(merged)==804
        mismatch=int((merged.hits_new!=merged.hits_old).sum());assert mismatch==0
        checks.append(dict(arm=arm,matched_rows=len(merged),hit_mismatches=mismatch))
    (OUT/'checks.json').write_text(json.dumps(dict(queries=len(jobs),prediction_rows=len(df),
        unique_pathways=df.path.nunique(),overlap_groups=df.group.nunique(),reserved_predictions=0,
        replay=checks,seconds=time.monotonic()-started),indent=2))
    print('P21 complete',json.loads((OUT/'checks.json').read_text()),flush=True)

if __name__=='__main__':main()
