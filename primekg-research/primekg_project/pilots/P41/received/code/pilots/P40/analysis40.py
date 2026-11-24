"""Freeze deployment rankings first. Verify and score using ground truth in a separate step."""
from hashlib import sha256
import json
import platform
import numpy as np
import pandas as pd
import torch
from context40 import ROOT,HERE,INNER,OUTER,ARMS,SEEDS,ref
from views40 import attach
from model40 import load_model,obs_batch
from joint39 import collate
from graphs39 import read_rows
from p37_metrics import estimates

RESULTS=ROOT/'results'
KEY=['path','group','draw','condition']
ALL=('current',*ARMS)

@torch.no_grad()
def predict():
    rows=attach([OUTER],False)
    assert all('target' not in r and r['held']==(OUTER,) and r['pairs'] is None for r in rows)
    kg=ref.data.load()
    models={(arm,seed):load_model(arm,seed,'final')[0] for arm in ARMS for seed in SEEDS}
    ranks=[];entries=[]
    for i in range(0,len(rows),16):
        batch=rows[i:i+16]
        b=collate(batch); view,candidates=obs_batch(batch)
        scores={(a,s):m(b,view,candidates).numpy() for (a,s),m in models.items()}
        for j,r in enumerate(batch):
            for s in SEEDS:
                for a in ALL:
                    values=r['base'] if a=='current' else scores[a,s][j]
                    assert np.isfinite(values).all()
                    ix=np.lexsort((kg.tie[r['pool']],-values.astype('float64')))
                    ranks.append(r['pool'][ix]);entries.append({**{k:r[k] for k in KEY},'arm':a,'seed':s})
    np.savez_compressed(RESULTS/'rankings.npz',ranking=np.asarray(ranks,np.int16))
    pd.DataFrame(entries).to_csv(RESULTS/'ranking_keys.csv.gz',index=False)

def score():
    df=pd.read_csv(RESULTS/'ranking_keys.csv.gz')
    rank=np.load(RESULTS/'rankings.npz')['ranking']
    assert len(df)==len(rank)
    kg=ref.data.load(); by_id={int(x):i for i,x in enumerate(kg.ids)}
    hits=np.empty(len(df),int); den=np.empty(len(df),int)
    turns=[];queries=[]
    input_lookup={(r['path'],r['draw'],r['condition']):r for r in read_rows([OUTER])}
    for (p,g,d,c),ix in df.groupby(KEY,sort=False).indices.items():
        u=by_id[p]; obs,ex,hidden=ref.episode(kg,u,d,c);mask=ref.mask(kg,u,(OUTER,))
        pool=ref.retrieval.wide_pool(kg,ref.retrieval.retrieve(kg,obs,mask),ex)
        saved=input_lookup[p,d,c]
        np.testing.assert_array_equal(pool,saved['pool'])
        np.testing.assert_array_equal(np.sort(rank[ix],axis=1),np.broadcast_to(pool,(len(ix),len(pool))))
        assert not set(ex)&set(pool) and set(kg.reserved).isdisjoint([u]) and set(kg.dev).isdisjoint([u])
        top=rank[ix,:20]; h=np.isin(top,hidden).sum(1);hits[ix]=h;den[ix]=len(hidden)
        n_in=len(np.intersect1d(pool,hidden))
        queries.append(dict(path=p,group=g,draw=d,condition=c,hidden=len(hidden),retrieved=n_in,
                            ceiling=100*min(20,n_in)/len(hidden)))
        ids={(a,s):t for t,(a,s) in enumerate(df.iloc[ix][['arm','seed']].itertuples(index=False,name=None))}
        for s in SEEDS:
            t=top[ids['genuine',s]]
            for other in ALL:
                if other=='genuine': continue
                comparator=top[ids[other,s]]
                added=np.setdiff1d(t,comparator); lost=np.setdiff1d(comparator,t)
                gains=np.isin(added,hidden).sum(); losses=np.isin(lost,hidden).sum()
                assert gains-losses==h[ids['genuine',s]]-h[ids[other,s]]
                turns.append((p,g,d,c,s,other,len(added),gains,losses))
    df['hits']=hits;df['den']=den;df['recall']=100.*hits/den
    df.to_csv(RESULTS/'query_scores.csv.gz',index=False)
    td=pd.DataFrame(turns,columns=KEY+['seed','ref','swaps','gained','lost'])
    td.to_csv(RESULTS/'turnover.csv.gz',index=False)
    td.groupby(['condition','ref'])[['swaps','gained','lost']].sum().to_csv(RESULTS/'turnover_summary.csv')
    pd.DataFrame(queries).to_csv(RESULTS/'query_inputs.csv.gz',index=False)
    path=df.groupby(['path','group','condition','arm'],as_index=False).recall.mean()
    path.to_csv(RESULTS/'per_pathway.csv.gz',index=False)
    path.groupby(['condition','arm']).recall.mean().to_csv(RESULTS/'scores.csv')
    df.groupby(['condition','arm','seed','path']).recall.mean().groupby(level=[0,1,2]).mean().to_csv(RESULTS/'by_seed.csv')
    ct=[]
    for c,part in path.groupby('condition'):
        wide=part.pivot(index=['path','group'],columns='arm',values='recall')
        for a,b in [('genuine',o) for o in ALL if o!='genuine']+[('ordinary21','static21'),('ordinary21','current'),('static21','current')]:
            z=wide[a]-wide[b];v,lo,hi=estimates(z)
            ct.append(dict(condition=c,arm=a,ref=b,delta=v,low=lo,high=hi,improved=sum(z>1e-10),tied=sum(abs(z)<=1e-10),declined=sum(z< -1e-10)))
    con=pd.DataFrame(ct);con.to_csv(RESULTS/'contrasts.csv',index=False)
    old=pd.read_csv(ref.C.RECORDED/'crossval_strict_rows.csv.gz').query("fold==3 and seed==11 and arm=='motif_rules_evidence_256'")
    refscore=df.query("arm=='current' and seed==11 and condition in ('hard','clean')")
    audit=refscore.merge(old,on=KEY+['seed'],suffixes=('','_archive'),validate='one_to_one')
    assert len(audit)==len(refscore)==len(old)
    audit.to_csv(RESULTS/'reference_audit.csv.gz',index=False)
    train=read_rows(INNER)
    assert all(set(r['held'])=={r['fold'],OUTER} for r in train)
    assert set(r['group'] for r in train).isdisjoint(path.group.unique())
    audit['archive_gap']=100*(audit.hits-audit.hits_archive)/audit.den
    primary=con.query("condition=='hard' and arm=='genuine'").set_index('ref')
    clean=con.query("condition=='clean' and arm=='genuine' and ref=='current'").iloc[0]
    checks=dict(train_paths=len({r['path'] for r in train}),train_groups=len({r['group'] for r in train}),
        training_queries=len(train),eligible=sum(r['pairs'] is not None for r in train),test_paths=path.path.nunique(),
        test_groups=path.group.nunique(),test_queries=len(queries),reserved=len(kg.reserved),development=len(kg.dev),
        rankings=len(rank),reference_rows=len(audit),reference_matches=int((audit.hits==audit.hits_archive).sum()),
        reference_minus_archive=audit.groupby(['condition','path']).archive_gap.mean().groupby(level=0).mean().to_dict(),
        rank_gate=bool(primary.loc['current','delta']>=1.5 and primary.loc['current','low']>0 and primary.loc['ordinary21','low']>0 and primary.loc['shuffled','low']>0 and clean.delta>=-.5),
        edge_sha256=sha256(ref.C.EDGES.read_bytes()).hexdigest(),protocol_sha256=sha256((HERE/'P40_JEPA_Protocol.md').read_bytes()).hexdigest(),
        python=platform.python_version(),torch=torch.__version__,numpy=np.__version__)
    pd.DataFrame({'protein_index':np.arange(len(kg.cand)),'primekg_id':kg.cand}).to_csv(RESULTS/'protein_index.csv.gz',index=False)
    return checks

def analyse():
    from probes40 import probes
    RESULTS.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1)
    predict()
    print('Frozen',RESULTS/'rankings.npz',flush=True)
    checks=score()
    probes()
    diag=pd.read_csv(RESULTS/'probe_summary.csv').query("phase=='warm' and probe=='ridge' and arm=='genuine' and ref in ('shuffled','chance')")
    checks['pairing_gate']=bool((diag.low>0).all() and len(diag)==2)
    (RESULTS/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks,indent=2),flush=True)
