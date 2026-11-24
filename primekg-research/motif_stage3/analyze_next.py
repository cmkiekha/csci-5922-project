"""Matched analysis of completed next-stage arms, without reserved evaluation."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parent/'results'

def interval(values,groups):
    v=np.asarray(values);g=np.asarray(groups);unique=np.unique(g)
    sums=np.array([v[g==u].sum() for u in unique]);counts=np.array([(g==u).sum() for u in unique])
    ix=np.random.default_rng(20261119).integers(len(unique),size=(5000,len(unique)))
    estimates=sums[ix].sum(1)/counts[ix].sum(1)
    return dict(difference=float(v.mean()),low=float(np.quantile(estimates,.025)),high=float(np.quantile(estimates,.975)))

def run():
    check=json.loads((R/'reproduction_check.json').read_text())
    if check['hit_mismatches']:
        from validate_reproduction import validate
        assert validate()['passed']
    files=sorted(R.glob('*_predictions.csv'));assert files
    d=pd.concat([pd.read_csv(f) for f in files],ignore_index=True)
    assert not d.duplicated(['arm','seed','path','draw','condition']).any()
    assert set(d.groupby(['arm','seed']).size())=={1206}
    assert d.path.nunique()==134 and d.group.nunique()==93
    assert np.allclose(d.recall,d.hits/d.hidden)
    # Add an explicit equal-weight average of the two missing-link conditions.
    missing=d[d.condition.isin(['no_ppi','no_functions'])].copy();missing['condition']='missing_links'
    expanded=pd.concat([d,missing],ignore_index=True)
    seed=expanded.groupby(['condition','arm','seed'],as_index=False).agg(recall=('recall','mean'),hits=('hits','sum'),hidden=('hidden','sum'))
    paths=expanded.groupby(['condition','arm','path','group'],as_index=False).recall.mean()
    summary=[];contrasts=[]
    for (condition,arm),g in paths.groupby(['condition','arm']):
        z=interval(g.recall,g.group);s=seed[(seed.condition==condition)&(seed.arm==arm)]
        summary.append(dict(condition=condition,arm=arm,recall=z.pop('difference'),**z,
            seed_min=s.recall.min(),seed_max=s.recall.max(),hits_min=int(s.hits.min()),hits_max=int(s.hits.max()),
            hidden_occurrences=int(s.hidden.iloc[0]),pathways=len(g),groups=g.group.nunique()))
    pairs=[('partial','head_only'),('family_drop','random_drop'),('family_drop','partial'),
        ('random_drop','partial'),('message_gate','partial'),('message_gate','static_gate'),('static_gate','partial'),
        ('family_drop','random_bio_drop'),('random_bio_drop','partial'),('random_bio_drop','random_drop')]
    for cond,g in paths.groupby('condition'):
        wide=g.pivot(index=['path','group'],columns='arm',values='recall')
        for a,b in pairs:
            if a in wide and b in wide:
                contrasts.append(dict(condition=cond,left=a,right=b,**interval(wide[a]-wide[b],wide.index.get_level_values('group'))))
    # All missing-evidence changes use hard draw110 as their matched origin.
    single=d[d.draw==110].groupby(['arm','condition','path','group']).recall.mean().unstack('condition')
    changes=[]
    for arm,g in single.groupby(level='arm'):
        for cond in ['three_clues','no_ppi','no_functions']:
            changes.append(dict(arm=arm,condition=cond,**interval(g[cond]-g.hard,g.index.get_level_values('group'))))
    for name,frame in [('summary',pd.DataFrame(summary)),('contrasts',pd.DataFrame(contrasts)),('seed_summary',seed),('pathway_summary',paths),('evidence_changes',pd.DataFrame(changes))]:
        frame.to_csv(R/(name+'.csv'),index=False)
    logs=pd.concat([pd.read_csv(f) for f in R.glob('*_training.csv')],ignore_index=True)
    logs.groupby(['arm','seed']).agg(updates=('updates','sum'),skipped=('skipped','sum'),fit_seconds=('seconds','sum')).to_csv(R/'training_totals.csv')
    design=pd.read_csv(R/'manifest.csv');train=design[design.split=='train']
    assert (train.family_edges_removed==train.random_edges_removed).all()
    audit=dict(fits=len(logs.groupby(['arm','seed'])),arms=sorted(d.arm.unique()),
        unique_evaluation_queries=len(d[['path','draw','condition']].drop_duplicates()),
        prediction_records=len(d),training_presentations_per_fit=2984,development_pathways=134,
        development_groups=93,reserved_predictions=0,deletion_counts_matched=True,
        training_condition_counts={k:int(v) for k,v in train.family.value_counts().items()},
        node_and_edge_counts={k:float(v) for k,v in train[['edges','family_edges_removed']].mean().items()})
    (R/'analysis_audit.json').write_text(json.dumps(audit,indent=2))
    print(pd.DataFrame(summary).pivot(index='arm',columns='condition',values='recall').mul(100).round(3).to_string())
    primary=[x for x in contrasts if (x['condition'],x['left'],x['right']) in
        [('hard','partial','head_only'),('missing_links','family_drop','random_drop'),
         ('hard','message_gate','partial'),('hard','message_gate','static_gate')]]
    print('PRIMARY AND MECHANISM CONTRASTS:',json.dumps(primary,indent=2));print(json.dumps(audit,indent=2))

if __name__=='__main__':run()
