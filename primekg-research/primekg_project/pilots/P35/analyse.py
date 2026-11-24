"""Pool paired out-of-half predictions and calculate group-clustered descriptive intervals."""
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(os.environ.get("P35_RESULTS_DIR",Path(__file__).resolve().parent/"results")).resolve()
KEY=['train_half','path','group','draw','condition','seed','passes']
ARMS=['separate_ordinary','separate_paired','nongraph_ordinary','nongraph_paired','base_frozen']
CONTRASTS=[('separate_paired','separate_ordinary'),('nongraph_paired','nongraph_ordinary'),
           ('separate_paired','nongraph_paired'),('separate_ordinary','nongraph_ordinary'),
           ('separate_paired','base_frozen'),('separate_ordinary','base_frozen')]


def interval(series):
    df=series.rename('d').reset_index()
    g=df.groupby('group').d.agg(['sum','size'])
    rng=np.random.default_rng(20261119)
    ix=rng.integers(len(g),size=(5000,len(g)))
    sims=g['sum'].values[ix].sum(1)/g['size'].values[ix].sum(1)
    return dict(estimate=series.mean(),low=np.quantile(sims,.025),high=np.quantile(sims,.975))


def combined(file):
    df=pd.concat([pd.read_csv(p,keep_default_na=False) for p in sorted((ROOT/'runs').glob('*_'+file+'.csv.gz'))],
                 ignore_index=True)
    df['model']=df.arm+'_'+df['mode']
    base=df[df.arm=='base'].copy()
    return pd.concat([df[df.arm!='base']]+[base.assign(passes=t) for t in [5,10,15]],ignore_index=True)


def main():
    raw=combined('ordinary')
    assert set(raw.model)==set(ARMS)
    assert set(raw.seed)=={11,17,31} and set(raw.passes)=={5,10,15}
    n_paths=raw.path.nunique()
    assert len(raw)==n_paths*4*2*3*3*5 and not raw.duplicated(KEY+['model']).any()
    raw['recall']=raw.hits/raw.den*100
    summary=[]; contrasts=[]; composition=[]
    for condition,df in raw.groupby('condition'):
        for label,sub in [('mean',df)]+[(str(t),df[df.passes==t]) for t in (5,10,15)]:
            wide=sub.groupby(['path','group','model']).recall.mean().unstack('model')
            for name in ARMS:
                summary.append(dict(condition=condition,passes=label,model=name,recall=wide[name].mean()))
            for left,right in CONTRASTS:
                contrasts.append(dict(condition=condition,passes=label,left=left,right=right,**interval(wide[left]-wide[right])))
            diff=(wide.separate_paired-wide.separate_ordinary)-(wide.nongraph_paired-wide.nongraph_ordinary)
            contrasts.append(dict(condition=condition,passes=label,left='training-by-architecture',right='interaction',**interval(diff)))
            if label=='mean':
                for left,right in CONTRASTS[:2]:
                    idx=sub.pivot(index=KEY,columns='model',values='recovered')
                    a=idx[left].map(lambda x:set(str(x).split()))
                    b=idx[right].map(lambda x:set(str(x).split()))
                    composition.append(dict(condition=condition,left=left,right=right,comparisons=len(idx),
                                            gained=sum(len(x-y) for x,y in zip(a,b)),lost=sum(len(y-x) for x,y in zip(a,b))))
    p=raw.groupby(['path','group','condition','model']).recall.mean().unstack('model')
    deltas=(p.separate_paired-p.separate_ordinary).unstack('condition')
    contrasts.append(dict(condition='hard minus clean',passes='mean',left='separate_paired',right='separate_ordinary',
                          **interval(deltas.hard-deltas.clean)))
    pair=combined('pairs')
    assert not pair.duplicated(['train_half','kind','path','partner','t','seed','passes','model']).any()
    pair_res=[]
    for name,df in pair.groupby('kind'):
        n=len(df[['path','partner','t']].drop_duplicates())
        neligible=len(df[df.eligible][['path','partner','t']].drop_duplicates())
        for pop,sub in [('all',df),('eligible',df[df.eligible])]:
            w=sub.groupby(['path','model']).value.mean().unstack('model')
            for model in ARMS:
                pair_res.append(dict(kind=name,population=pop,model=model,episodes=n,eligible=neligible,
                                     anchors=w.index.size,percent=100*w[model].mean()))
    pd.DataFrame(summary).to_csv(ROOT/'recall.csv',index=False)
    pd.DataFrame(contrasts).to_csv(ROOT/'contrasts.csv',index=False)
    pd.DataFrame(composition).to_csv(ROOT/'hit_changes.csv',index=False)
    pd.DataFrame(pair_res).to_csv(ROOT/'pair_diagnostics.csv',index=False)
    raw.groupby(['condition','model','seed']).apply(lambda s:s.groupby('path').recall.mean().mean(),include_groups=False).rename('recall').to_csv(ROOT/'by_seed.csv')
    p.reset_index().to_csv(ROOT/'per_pathway.csv',index=False)
    for tag,frame in [('ordinary',raw),('paired',pair)]:
        export=frame[~((frame.arm=='base') & (frame.passes!=5))].copy()
        export.loc[export.arm=='base','passes']=0
        export.to_csv(ROOT/f'{tag}_predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    timings=pd.DataFrame([json.loads(f.read_text()) for f in sorted((ROOT/'runs').glob('*.json'))])
    timings.to_csv(ROOT/'compute.csv',index=False)
    print('pathways',n_paths,'groups',raw.group.nunique())
    print(pd.DataFrame(contrasts).query("passes=='mean'").to_string(index=False))


if __name__=='__main__':
    main()
