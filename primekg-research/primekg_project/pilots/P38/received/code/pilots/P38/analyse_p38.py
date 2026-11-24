"""Paired, pathway-level estimates, membership recheck, teacher audit and archive cross-check."""
import json
from hashlib import sha256
import platform
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from support_fit import C,HERE,INNER,MODELS,OUTER,RESULTS,ROOT,data,episode,fitting,key
from p37_metrics import estimates
from student import Student,read_rows
from teacher import cross_list_accuracy

SEEDS=(11,17,31)
STUDENTS=('labels','genuine','substitute')
COMPS=('current','union',*STUDENTS)
KEYS=['path','group','draw','condition','seed']


def save_table(table,name):
    kw={'compression':{'method':'gzip','mtime':0}} if name.endswith('.gz') else {}
    table.to_csv(RESULTS/name,index=False,**kw)


def rank(pool,scores,tie):
    return pool[np.lexsort((tie[pool],-scores.astype('float64')))[:256]]


def summarize(df):
    metrics=['recall','coverage','new_hit_points','lost_hit_points','pair_accuracy']
    macro=df.groupby(['path','group','condition','arm'],as_index=False)[metrics].mean()
    save_table(macro,'per_pathway.csv.gz')
    save_table(macro.groupby(['condition','arm'],as_index=False)[metrics].mean(),'scores.csv')
    seed=df.groupby(['seed','condition','arm','path'],as_index=False)[metrics].mean()
    save_table(seed.groupby(['seed','condition','arm'],as_index=False)[metrics].mean(),'by_seed.csv')
    out=[]
    for cond,g in macro.groupby('condition'):
        for metric in ('recall','coverage','pair_accuracy'):
            wide=g.pivot(index=['path','group'],columns='arm',values=metric)
            for left,right in [('genuine',r) for r in ('current','union','labels','substitute')]+[('labels','current'),('substitute','current'),('union','current')]:
                w=(wide[left]-wide[right]).dropna()
                if w.empty:
                    continue
                val,lo,hi=estimates(w)
                out.append(dict(condition=cond,metric=metric,arm=left,ref=right,paths=len(w),
                                groups=w.index.get_level_values('group').nunique(),delta=val,low=lo,high=hi))
    save_table(pd.DataFrame(out),'contrasts.csv')


@torch.no_grad()
def predictions(eval_rows,kg):
    models={}
    for a in STUDENTS:
        for s in SEEDS:
            saved=torch.load(MODELS/f'student_{a}_{s}.pt',weights_only=True)
            assert saved['arm']==a and saved['seed']==s
            model=Student()
            model.load_state_dict(saved['state'])
            models[a,s]=model.eval()
    output=[];rankings=[]
    paths={int(kg.ids[u]):u for u in kg.train if kg.folds[u]==OUTER}
    max_invariance_error=0.
    for i,r in enumerate(eval_rows):
        u=paths[r['path']]
        assert 'teacher' not in r and 'extras' not in r and r['held']=='1'
        clues,excluded,hidden=episode(kg,u,r['draw'],r['condition'])
        assert np.array_equal(clues,r['obs']) and np.array_equal(hidden,r['hidden'])
        ids=r['ids'].astype(int)
        assert np.array_equal(r['y'],np.isin(ids,hidden)) and not np.intersect1d(excluded,ids).size
        x=torch.from_numpy(r['x']);ev=torch.from_numpy(r['ev'])
        baseline=r['current']
        uni=rank(ids,r['base'],kg.tie)
        cur=ids[r['x'][:,4].astype(bool)]
        learned=ids[r['x'][:,5].astype(bool)]
        assert np.array_equal(cur,np.sort(baseline)) and len(learned)==256
        for s in SEEDS:
            for arm in COMPS:
                if arm=='current':
                    order=baseline; pair_acc=np.nan
                else:
                    score=r['base'] if arm=='union' else models[arm,s](x,ev).numpy()
                    if arm in STUDENTS and (i==0 or r['condition'] in ('omit4','omit3') and i<15):
                        change=(models[arm,s](x,ev.flip(1))-torch.tensor(score)).abs().max().item()
                        max_invariance_error=max(max_invariance_error,change)
                    order=uni if arm=='union' else rank(ids,score,kg.tie)
                    pair_acc=cross_list_accuracy(ids,score,hidden,cur,learned)
                assert len(order)==len(np.unique(order))==256 and not np.intersect1d(order,excluded).size
                hits=len(np.intersect1d(order[:20],hidden));den=len(hidden)
                new=len(np.intersect1d(np.setdiff1d(order[:20],baseline[:20]),hidden))
                lost=len(np.intersect1d(np.setdiff1d(baseline[:20],order[:20]),hidden))
                assert hits==len(np.intersect1d(baseline[:20],hidden))+new-lost
                cov=len(np.intersect1d(order,hidden))
                output.append(dict(path=r['path'],group=r['group'],draw=r['draw'],condition=r['condition'],seed=s,
                                   arm=arm,den=den,pool=len(ids),hits=hits,retrieved=cov,recall=100*hits/den,
                                   coverage=100*cov/den,new_hits=new,lost_hits=lost,new_hit_points=100*new/den,
                                   lost_hit_points=100*lost/den,pair_accuracy=pair_acc))
                rankings.append(order)
    assert max_invariance_error<1e-5
    df=pd.DataFrame(output)
    assert not df.duplicated(KEYS+['arm']).any()
    ar=np.stack(rankings).astype(np.int16)
    np.savez_compressed(RESULTS/'rankings.npz',ranking=ar)
    save_table(df,'queries.csv.gz')
    return df,max_invariance_error


def teachers(rows):
    outcomes=[];target_export=[];pairs=[];true=[];fake=[];pools=[];labels=[]
    max_len=max(len(r['ids']) for r in rows)
    for r in rows:
        assert r['held']!='1' and len(r['obs'])==5 and r['extras'].shape==(2,2,2)
        assert not np.intersect1d(r['extras'],r['ids']).size
        assert not np.intersect1d(r['extras'],r['hidden']).size
        for diag in r['diagnostics']:
            outcomes.append(dict(path=r['path'],group=r['group'],draw=r['draw'],condition=r['condition'],held=r['held'],
                                 den=r['den'],recall=100*diag['hits']/r['den'],**diag))
        target_export.append(dict(path=r['path'],group=r['group'],draw=r['draw'],condition=r['condition'],held=r['held'],
                                  eligible=r['valid'],n=len(r['ids']),den=r['den'],obs=' '.join(map(str,r['obs'])),
                                  extras=json.dumps(r['extras'].tolist())))
        pools.append(np.pad(r['ids'],(0,max_len-len(r['ids'])),constant_values=-1))
        labels.append(np.pad(r['y'],(0,max_len-len(r['y']))))
        pairs.append(r['pairs']);true.append(r['teacher']['genuine']);fake.append(r['teacher']['substitute'])
    save_table(pd.DataFrame(target_export),'training_index.csv.gz')
    np.savez_compressed(RESULTS/'training_preferences.npz',ids=pools,recorded=labels,pairs=pairs,genuine=true,substitute=fake)
    df=pd.DataFrame(outcomes)
    save_table(df,'teacher_diagnostics.csv.gz')
    agg=df.groupby(['path','group','condition','arm'],as_index=False)[['recall','pair_accuracy']].mean()
    save_table(agg.groupby(['condition','arm'],as_index=False)[['recall','pair_accuracy']].mean(),'teacher_scores.csv')
    out=[]
    for cond,g in agg.groupby('condition'):
        for metric in ('recall','pair_accuracy'):
            wide=g.pivot(index=['path','group'],columns='arm',values=metric)
            for ctrl in ('five','substitute'):
                delta=(wide.genuine-wide[ctrl]).dropna()
                v,lo,hi=estimates(delta)
                out.append(dict(condition=cond,metric=metric,ref=ctrl,delta=v,low=lo,high=hi,paths=len(delta)))
    save_table(pd.DataFrame(out),'teacher_contrasts.csv')


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    kg=data.load()
    ev=read_rows([OUTER])
    tr=read_rows(INNER)
    pathways=lambda rs:{r['path'] for r in rs}
    groups=lambda rs:{r['group'] for r in rs}
    assert not pathways(ev)&pathways(tr) and not groups(ev)&groups(tr)
    assert len(ev)==10*len(pathways(ev)) and len(tr)==2*len(pathways(tr))
    for r in tr:
        assert len(r['obs'])==5 and r['held']==key((OUTER,kg.folds[int(np.where(kg.ids==r['path'])[0][0])]))
    df,err=predictions(ev,kg)
    summarize(df);teachers(tr)
    old=pd.read_csv(C.RECORDED/'crossval_strict_rows.csv.gz')
    old=old.query("fold==1 and seed==11 and arm=='motif_rules_evidence_256'")
    ref=df.query("arm=='current' and seed==11 and condition in ('hard','clean')")
    audit=ref.merge(old,on=['path','group','draw','condition','seed'],suffixes=('_p38','_historical'),validate='one_to_one')
    assert len(audit)==len(ref)==len(old)
    save_table(audit[['path','group','draw','condition','seed','hits_p38','hits_historical']],'reference_audit.csv.gz')
    checks=dict(train_paths=len(pathways(tr)),test_paths=len(pathways(ev)),train_groups=len(groups(tr)),test_groups=len(groups(ev)),
        train_queries=len(tr),eligible_queries=sum(int(r['valid']) for r in tr),test_queries=len(ev),rankings=len(df),
        student_params=sum(p.numel() for p in Student().parameters()),student_models=9,reference_seed=11,
        reference_rows=len(audit),historical_match=int((audit.hits_p38==audit.hits_historical).sum()),
        clue_permutation_max_abs_error=err,protocol_sha256=sha256((HERE/'P38_Protocol.md').read_bytes()).hexdigest(),
        edges_sha256=sha256(Path(C.EDGES).read_bytes()).hexdigest(),
        motif_checkpoint_sha256=C.CHECKPOINTS['motif'][1],n_reserved=len(kg.reserved),torch=torch.__version__,numpy=np.__version__,python=platform.python_version())
    mask_manifest=[]
    for f in sorted(MODELS.glob('*.pt')):
        if f.name.startswith('student'):
            continue
        kind,tag=f.stem.split('_')
        held=tuple(map(int,tag.split('-')))
        fit=fitting(kg,held)
        assert OUTER in held and not np.isin(kg.train_fold[np.isin(kg.train,fit)],held).any()
        mask_manifest.append(dict(model=f.name,held=tag,fit_pathways=len(fit),fit_groups=len(np.unique(kg.groups[fit])),
                                  seed=11,sha256=sha256(f.read_bytes()).hexdigest()))
    save_table(pd.DataFrame(mask_manifest),'fit_manifest.csv')
    pd.DataFrame({'protein_index':np.arange(len(kg.cand)),'primekg_id':kg.cand}).to_csv(RESULTS/'protein_index.csv.gz',index=False)
    (RESULTS/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    from describe import describe
    describe()
    print(json.dumps(checks,indent=2),flush=True)


if __name__=='__main__':
    main()
