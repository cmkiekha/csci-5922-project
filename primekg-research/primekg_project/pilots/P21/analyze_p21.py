"""Pathway-weighted summaries and paired group-bootstrap intervals for P21."""
from pathlib import Path
import sys
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parents[2]/'motif_stage3'))
from analyze_next import interval
import pandas as pd
d=pd.read_csv(P/'results/predictions.csv');a=pd.read_csv(P/'results/retrieval_audit.csv')
missing=d.copy();missing['condition']='missing_average';d=pd.concat([d,missing])
am=a.copy();am['condition']='missing_average';a=pd.concat([a,am])
paths=d.groupby(['condition','policy','arm','path','group']).recall.mean().reset_index()
seeds=d.groupby(['condition','policy','arm','seed']).agg(recall=('recall','mean'),hits=('hits','sum'),hidden=('hidden','sum')).reset_index()
summary=[];contrasts=[]
for (condition,policy,arm),g in paths.groupby(['condition','policy','arm']):
    si=seeds[(seeds.condition==condition)&(seeds.policy==policy)&(seeds.arm==arm)]
    stats=interval(g.recall,g.group)
    summary.append(dict(condition=condition,policy=policy,arm=arm,recall=stats.pop('difference'),**stats,
        seed_min=si.recall.min(),seed_max=si.recall.max(),hits_min=int(si.hits.min()),hits_max=int(si.hits.max()),hidden=int(si.hidden.iloc[0])))
for (cond,pol),g in paths.groupby(['condition','policy']):
    w=g.pivot(index=['path','group'],columns='arm',values='recall')
    for x,y in [('family_drop','partial'),('family_drop','random_bio_drop'),('random_bio_drop','partial'),('family_drop','rrf')]:
        contrasts.append(dict(condition=cond,policy=pol,left=x,right=y,**interval(w[x]-w[y],w.index.get_level_values('group'))))
for (cond,arm),g in paths.groupby(['condition','arm']):
    w=g.pivot(index=['path','group'],columns='policy',values='recall')
    contrasts.append(dict(condition=cond,policy='retrieval_change',left=arm+'_rebuilt',right=arm+'_fixed',
        **interval(w.rebuild_after_deletion-w.fixed_intact_pool,w.index.get_level_values('group'))))
for name,df in [('summary',pd.DataFrame(summary)),('contrasts',pd.DataFrame(contrasts)),('seeds',seeds),
    ('coverage_summary',a.groupby(['condition','policy'])[['coverage','ceiling','pool_size']].mean().reset_index())]:
    df.to_csv(P/'results'/f'{name}.csv',index=False)
print(pd.DataFrame(summary).query("condition=='missing_average'").to_string(index=False))
print(pd.DataFrame(contrasts).query("condition=='missing_average'").to_string(index=False))
print(a.groupby(['condition','policy'])[['coverage','ceiling']].mean().to_string())
