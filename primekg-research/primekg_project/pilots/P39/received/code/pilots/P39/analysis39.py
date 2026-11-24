"""Paired pathway-level results and ranking audit for a fixed candidate pool."""
from hashlib import sha256
import json
import platform
import numpy as np
import pandas as pd
import torch
from context39 import ARMS,HERE,INNER,MODELS,OUTER,RESULTS,SEEDS,ref
from graphs39 import read_rows
from joint39 import JointRanker,collate
from p37_metrics import estimates

ALL=('current','disabled','once','joint','shuffled')


def table(df,name):
    opts={'compression':{'method':'gzip','mtime':0}} if name.endswith('.gz') else {}
    df.to_csv(RESULTS/name,index=False,**opts)


def ordered(pool,score,tie):
    return pool[np.lexsort((tie[pool],-score.astype('float64')))]


def load_models():
    models={}
    for a in ARMS:
        for s in SEEDS:
            model=JointRanker()
            state=torch.load(MODELS/f'joint39_{a}_{s}.pt',weights_only=True)
            assert (state['arm'],state['seed'])==(a,s)
            model.load_state_dict(state['state'])
            models[a,s]=model.eval()
    return models


@torch.no_grad()
def predict(kg,rows):
    models=load_models()
    entries=[];ranks=[];queries=[];turn=[];named=[];fixed=[]
    names=pd.read_csv(ref.C.NAMES).set_index('index')['name'].to_dict()
    for start in range(0,len(rows),12):
        batch_rows=rows[start:start+12]
        batch=collate(batch_rows)
        out={(a,s):models['joint' if a=='shuffled' else a,s](
             batch,'joint' if a=='shuffled' else a,shuffle=(a=='shuffled')).numpy()
             for a in ALL[1:] for s in SEEDS}
        stop_after_one={s:models['joint',s](batch,'once').numpy() for s in SEEDS}
        for j,r in enumerate(batch_rows):
            pool=r['pool'];hidden=pool[r['y']]
            assert len(set(pool))==256 and not np.intersect1d(pool,r['excluded']).size
            k=r['den']
            base=ordered(pool,r['base'],kg.tie)
            meta={f:r[f] for f in ('path','group','draw','condition')}
            queries.append(dict(**meta,clues=' '.join(map(str,r['obs'])),den=k,
                retrieved=len(hidden),coverage=100*len(hidden)/k,ceiling=100*min(20,len(hidden))/k,
                reference=100*np.isin(base[:20],hidden).sum()/k,
                **{n:int((r['w'][:,i,:]>0).sum()) for i,n in enumerate(('ppi_edges','function_edges','pathway_edges'))}))
            for s in SEEDS:
                all_ranks={'current':base,**{a:ordered(pool,out[a,s][j],kg.tie) for a in ALL[1:]}}
                for a,order in all_ranks.items():
                    assert np.array_equal(np.sort(order),pool)
                    hit=int(np.isin(order[:20],hidden).sum())
                    entries.append(dict(**meta,seed=s,arm=a,den=k,hits=hit,recall=100*hit/k))
                    ranks.append(order)
                top=all_ranks['joint'][:20]
                once_same=ordered(pool,stop_after_one[s][j],kg.tie)[:20]
                fixed.append(dict(**meta,seed=s,changed_slots=len(np.setdiff1d(top,once_same)),
                                  delta=100*(int(np.isin(top,hidden).sum())-int(np.isin(once_same,hidden).sum()))/k))
                for a in ('current','disabled','once','shuffled'):
                    other=all_ranks[a][:20]
                    before=np.setdiff1d(other,top)
                    after=np.setdiff1d(top,other)
                    gained=np.intersect1d(after,hidden)
                    lost=np.intersect1d(before,hidden)
                    turn.append(dict(**meta,seed=s,ref=a,swaps=len(after),new_hits=len(gained),lost_hits=len(lost),
                                     gain_points=100*len(gained)/k,loss_points=100*len(lost)/k))
                    if r['condition']=='hard' and r['draw']==20 and s==11 and a in ('current','disabled'):
                        for name,group in [('gained',gained),('displaced',lost)]:
                            for g in group:
                                named.append(dict(path_id=r['path'],pathway=names.get(r['path'],''),ref=a,
                                    change=name,protein_id=int(kg.cand[g]),protein=names.get(int(kg.cand[g]),''),
                                    joint_rank=int(np.flatnonzero(all_ranks['joint']==g)[0])+1,
                                    ref_rank=int(np.flatnonzero(all_ranks[a]==g)[0])+1))
    df=pd.DataFrame(entries)
    table(df,'query_scores.csv.gz')
    np.savez_compressed(RESULTS/'rankings.npz',ranking=np.asarray(ranks,dtype='int16'))
    table(pd.DataFrame(queries),'query_inputs.csv.gz')
    table(pd.DataFrame(named,columns=['path_id','pathway','ref','change','protein_id','protein','joint_rank','ref_rank']),'named_changes.csv')
    table(pd.DataFrame(fixed),'fixed_weights_second_step.csv.gz')
    td=pd.DataFrame(turn)
    table(td,'turnover.csv.gz')
    table(td.groupby(['condition','ref'],as_index=False).agg(rankings=('swaps','size'),swaps=('swaps','sum'),
         new_hits=('new_hits','sum'),lost_hits=('lost_hits','sum')),'turnover_summary.csv')
    return df,pd.DataFrame(queries)


def summarize(df,queries):
    path=df.groupby(['path','group','condition','arm'],as_index=False).recall.mean()
    table(path,'per_pathway.csv.gz')
    table(path.groupby(['condition','arm'],as_index=False).recall.mean(),'scores.csv')
    sd=df.groupby(['seed','condition','arm','path'],as_index=False).recall.mean()
    table(sd.groupby(['condition','arm','seed'],as_index=False).recall.mean(),'by_seed.csv')
    contrasts=[]
    for cond,g in path.groupby('condition'):
        wide=g.pivot(index=['path','group'],columns='arm',values='recall')
        for left,right in [('joint',b) for b in ALL if b!='joint']+[('disabled','current'),('once','current'),('once','disabled')]:
            d=wide[left]-wide[right]
            v,lo,hi=estimates(d)
            contrasts.append(dict(condition=cond,arm=left,ref=right,delta=v,low=lo,high=hi,
                    improved=int((d>1e-10).sum()),tied=int((abs(d)<=1e-10).sum()),declined=int((d< -1e-10).sum())))
    ct=pd.DataFrame(contrasts)
    table(ct,'contrasts.csv')
    qt=queries.groupby(['condition','path'])[['coverage','ceiling','reference','ppi_edges','function_edges','pathway_edges']].mean()
    table(qt.groupby('condition').mean().reset_index(),'headroom.csv')
    return ct


def audit(df):
    old=pd.read_csv(ref.C.RECORDED/'crossval_strict_rows.csv.gz').query("fold==2 and seed==11 and arm=='motif_rules_evidence_256'")
    current=df.query("arm=='current' and seed==11 and condition in ('hard','clean')")
    keys=['path','group','draw','condition','seed']
    aud=current.merge(old,on=keys,validate='one_to_one',suffixes=('','_historical'))
    assert len(aud)==len(old)==len(current)
    table(aud[keys+['den','hits','hits_historical']],'baseline_audit.csv.gz')
    j=df[df.arm=='joint'].groupby(keys[:4],as_index=False).recall.mean()
    merged=j.merge(aud,on=keys[:4],suffixes=('','_current'),validate='one_to_one')
    merged['delta_vs_historical']=merged.recall-100*merged.hits_historical/merged.den
    table(merged.groupby(['condition','path']).delta_vs_historical.mean().groupby('condition').mean().reset_index(),'historical_sensitivity.csv')
    return len(aud),int((aud.hits==aud.hits_historical).sum())


def main():
    RESULTS.mkdir(exist_ok=True,parents=True)
    kg=ref.data.load()
    rows=read_rows([OUTER])
    train=read_rows(INNER)
    groups=lambda xs:{r['group'] for r in xs}
    paths=lambda xs:{r['path'] for r in xs}
    assert not groups(train)&groups(rows)
    assert len(rows)==len(paths(rows))*10 and len(train)==len(paths(train))*4
    assert all(r['held']==(OUTER,) and r['pairs'] is None for r in rows)
    assert all(set(r['held'])=={OUTER,r['fold']} and OUTER!=r['fold'] for r in train)
    count=len(train);eligible=sum(r['pairs'] is not None for r in train)
    checks=dict(train_paths=len(paths(train)),test_paths=len(paths(rows)),train_groups=len(groups(train)),
         test_groups=len(groups(rows)),train_queries=count,usable=eligible,test_queries=len(rows),
         reserved=len(kg.reserved),params=sum(p.numel() for p in JointRanker().parameters()))
    del train
    df,queries=predict(kg,rows)
    ct=summarize(df,queries)
    total,agree=audit(df)
    checks.update(rankings=len(df),historical_rows=total,historical_match=agree,protocol_sha256=sha256((HERE/'P39_Protocol.md').read_bytes()).hexdigest(),
        edge_sha256=sha256(ref.C.EDGES.read_bytes()).hexdigest(),torch=torch.__version__,numpy=np.__version__,python=platform.python_version())
    primary=ct[(ct.condition=='hard')&(ct.arm=='joint')].set_index('ref')
    clean=ct.query("condition=='clean' and arm=='joint' and ref=='current'").iloc[0]
    checks['advance']=bool(primary.loc['current','delta']>=1.5 and primary.loc['current','low']>0 and primary.loc['disabled','low']>0 and clean.delta>=-.5)
    checks['iterative_lower_above_zero']=bool(primary.loc['once','low']>0)
    (RESULTS/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    table(pd.DataFrame({'protein_index':np.arange(len(kg.cand)),'primekg_id':kg.cand}),'protein_index.csv.gz')
    records=[]
    for f in sorted(MODELS.glob('*.pt')):
        if f.name.startswith('joint39_'):
            continue
        held=tuple(map(int,f.stem.split('_')[1].split('-')))
        assert OUTER in held
        fits=ref.fitting(kg,held)
        records.append(dict(file=f.name,held=ref.key(held),fit_paths=len(fits),fit_groups=len(np.unique(kg.groups[fits])),
                            seed=11,sha256=sha256(f.read_bytes()).hexdigest()))
    table(pd.DataFrame(records),'reference_manifest.csv')
    print(json.dumps(checks,indent=2),flush=True)
    print(primary.to_string(),flush=True)


if __name__=='__main__':
    main()
