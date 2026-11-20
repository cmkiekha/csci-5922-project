"""Compute P22's prespecified comparisons and progression decision."""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parents[2]/'motif_stage3'))
from analyze_next import interval
R=P/'results';d=pd.read_csv(R/'predictions.csv')
assert len(d)==10854 and d.path.nunique()==134
m=d[d.condition.isin(['no_ppi','no_functions'])].copy();m['condition']='missing_links'
expanded=pd.concat([d,m]);paths=expanded.groupby(['condition','arm','path','group']).recall.mean().reset_index()
seeds=expanded.groupby(['condition','arm','seed']).agg(recall=('recall','mean'),hits=('hits','sum'),hidden=('hidden','sum')).reset_index()
summary=[];contrasts=[]
for (cond,arm),g in paths.groupby(['condition','arm']):
    si=seeds[(seeds.condition==cond)&(seeds.arm==arm)]
    stats=interval(g.recall,g.group)
    summary.append(dict(condition=cond,arm=arm,recall=stats.pop('difference'),**stats,
        seed_min=si.recall.min(),seed_max=si.recall.max(),hits_min=int(si.hits.min()),hits_max=int(si.hits.max()),hidden=int(si.hidden.iloc[0])))
for cond,g in paths.groupby('condition'):
    w=g.pivot(index=['path','group'],columns='arm',values='recall')
    for x,y in [('latent_aligned','rank_only'),('latent_aligned','latent_shuffled'),('latent_shuffled','rank_only')]:
        contrasts.append(dict(condition=cond,left=x,right=y,**interval(w[x]-w[y],w.index.get_level_values('group'))))
ct=pd.DataFrame(contrasts)
for name,df in [('summary',pd.DataFrame(summary)),('contrasts',ct),('seeds',seeds)]:df.to_csv(R/f'{name}.csv',index=False)
rep=pd.read_csv(R/'representation_diagnostics.csv')
rd=rep.groupby(['arm','representation'])[['normalized_std','effective_rank','mean_pair_cosine']].agg(['mean','min','max'])
rd.to_csv(R/'representation_summary.csv')
primary=ct[(ct.condition=='missing_links')&(ct.left=='latent_aligned')&(ct.right=='rank_only')].iloc[0]
mechanism=ct[(ct.condition=='missing_links')&(ct.left=='latent_aligned')&(ct.right=='latent_shuffled')].iloc[0]
clean=ct[(ct.condition=='clean')&(ct.left=='latent_aligned')&(ct.right=='rank_only')].iloc[0]
decision=dict(primary_gain_at_least_one_point=bool(primary.difference>=.01),primary_interval_above_zero=bool(primary.low>0),
 mechanism_interval_above_zero=bool(mechanism.low>0),clean_descriptive_drop_less_than_one_point=bool(clean.difference>-.01),
 representation_diagnostics='Descriptive only; no universal threshold proves absence of collapse.',
 advance=bool(primary.difference>=.01 and primary.low>0 and mechanism.low>0 and clean.difference>-.01),
 note='Development selection is exploratory. A failure does not rule out other JEPA-style targets, architectures or schedules.')
(R/'decision.json').write_text(json.dumps(decision,indent=2))
print(pd.DataFrame(summary).pivot(index='arm',columns='condition',values='recall').mul(100).round(3).to_string())
print(ct[ct.condition.isin(['hard','clean','missing_links'])].to_string(index=False))
print(rd.to_string());print(decision)
