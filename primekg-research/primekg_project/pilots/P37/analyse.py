"""Verify frozen-ranker replay, inspect displacement, and estimate paired pathway-macro differences."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from retriever import ARMS,CACHE,HERE,OUT,PACKAGE,SEEDS,SetRetriever,data,episode

METRICS = ['recall','coverage','ceiling']
COMPARISONS = [('set','current'),('set','cooccurrence'),('set','additive'),
               ('additive','current'),('cooccurrence','current'),('protected','current')]


def estimates(values):
    sums = values.groupby(level='group').sum()
    counts = values.groupby(level='group').size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums),size=(5000,len(sums)))
    sims = sums.to_numpy()[idx].sum(axis=1)/counts[idx].sum(axis=1)
    return values.mean(), *np.quantile(sims,[.025,.975])


def reference_lookup():
    cache = Path(os.environ.get('P35_CACHE_DIR',PACKAGE/'cache'/'p35_fold0_v1'))
    old = {}
    for i in (0,1):
        records = torch.load(cache/f'half{i}.pt',weights_only=False)['regular']
        for r in records:
            for seed in SEEDS:
                ix = np.lexsort((r['tie'],-r['ref'][seed].astype('float64')))
                old[r['path'],r['draw'],r['condition'],seed] = r['cand'][ix]
    return old


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    kg = data.load()
    paths = {int(kg.ids[u]):int(u) for u in kg.train if kg.folds[u]==0}
    names = pd.read_csv(PACKAGE/'data'/'node_names.csv').set_index('index').name.to_dict()
    ref = reference_lookup()
    frames,orders = [],[]
    for i in range(12):
        f = pd.read_csv(CACHE/f'eval_{i}.csv.gz')
        ranking = np.load(CACHE/f'eval_{i}.npz')['ranking']
        assert len(f)==len(ranking)
        frames.append(f)
        orders.append(ranking)
    df = pd.concat(frames,ignore_index=True)
    ranks = np.concatenate(orders)
    keys = ['path','group','draw','condition','seed']
    assert not df.duplicated(keys+['arm']).any()
    assert len(df)==132*10*3*5 and df.group.nunique()==88
    assert set(df.arm)==set(ARMS)
    checks=0
    named=[]
    for (pid,draw,cond),group in df.groupby(['path','draw','condition']):
        _,excluded,hidden = episode(kg,paths[pid],draw,cond)
        group_ranks = ranks[group.index]
        assert not np.isin(group_ranks,excluded).any()
        assert (np.diff(np.sort(group_ranks,axis=1),axis=1)>0).all()
        membership = np.isin(group_ranks,hidden)
        np.testing.assert_array_equal(group.retrieved,membership.sum(axis=1))
        np.testing.assert_array_equal(group.hits,membership[:,:20].sum(axis=1))
        assert (group.den==len(hidden)).all()
        for seed,part in group.groupby('seed'):
            by_arm=part.set_index('arm')
            base=ranks[part.index[part.arm=='current'][0]]
            if cond in ('hard','clean'):
                np.testing.assert_array_equal(base,ref[pid,draw,cond,seed])
                checks+=1
            np.testing.assert_array_equal(by_arm.retrieved-by_arm.at['current','retrieved'],
                                          by_arm.added_recorded-by_arm.displaced_recorded)
            np.testing.assert_array_equal(by_arm.hits-by_arm.at['current','hits'],
                                          by_arm.new_hits-by_arm.lost_hits)
            if seed==11 and cond=='hard':
                new=ranks[part.index[part.arm=='set'][0]]
                for tag,ids in [('newly_retrieved_and_in_top20',np.setdiff1d(new[:20],base)),
                                ('lost_top20_member_removed_from_shortlist',np.setdiff1d(base[:20],new))]:
                    for protein in np.intersect1d(ids,hidden):
                        node=int(kg.cand[protein])
                        named.append(dict(path=pid,pathway=names[pid],draw=draw,seed=seed,
                                          event=tag,protein_node=node,protein=names[node]))
    assert checks==3168
    df['recall']=100*df.hits/df.den
    df['coverage']=100*df.retrieved/df.den
    df['ceiling']=100*df.retrieved.clip(upper=20)/df.den
    path=df.groupby(['path','group','condition','arm'])[METRICS].mean().reset_index()
    summary=path.groupby(['condition','arm'])[METRICS].mean().reset_index()
    contrasts=[]
    for cond,sub in path.groupby('condition'):
        for metric in METRICS:
            w=sub.pivot(index=['path','group'],columns='arm',values=metric)
            for left,right in COMPARISONS:
                est,lo,hi=estimates(w[left]-w[right])
                contrasts.append(dict(condition=cond,metric=metric,left=left,right=right,estimate=est,low=lo,high=hi))
    c=pd.DataFrame(contrasts)
    # Independent check of primary directly from inspection of the saved rankings.
    hard=df[df.condition=='hard']
    wide=hard.pivot(index=keys+['den'],columns='arm',values='hits').reset_index()
    direct=(100*(wide['set']-wide.current)/wide.den).groupby(wide.path).mean().mean()
    internal=c.query("condition=='hard' and metric=='recall' and left=='set' and right=='current'").iloc[0]
    np.testing.assert_allclose(direct,internal.estimate,atol=1e-10)
    accounting=['added_candidates','added_recorded','displaced_recorded','entrants_top20','displaced_old_top20',
                'new_hits','lost_hits']
    df.groupby(['condition','arm'])[accounting].sum().to_csv(OUT/'turnover.csv')
    df.groupby(['condition','arm','seed'])[METRICS].mean().to_csv(OUT/'by_seed.csv')
    path.to_csv(OUT/'per_pathway.csv',index=False)
    summary.to_csv(OUT/'scores.csv',index=False)
    c.to_csv(OUT/'contrasts.csv',index=False)
    df.to_csv(OUT/'queries.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    np.savez_compressed(OUT/'rankings.npz',ranking=ranks)
    pd.DataFrame(named,columns=['path','pathway','draw','seed','event','protein_node','protein']).to_csv(OUT/'named_changes.csv',index=False)
    j=dict(fit_pathways=int((kg.train_fold!=0).sum()),test_pathways=len(paths),fit_groups=int(len(np.unique(
        kg.groups[kg.train[kg.train_fold!=0]]))),test_groups=df.group.nunique(),proteins=len(kg.cand),
        fit_examples=int((kg.train_fold!=0).sum())*4,unique_queries=len(df[['path','draw','condition']].drop_duplicates()),
        scored_lists=len(df),baseline_256_order_exact_matches=checks,independent_primary_delta=float(direct),
        trainable_parameters=sum(p.numel() for p in SetRetriever('set').parameters()),
        hard_queries_with_multiple_clues_in_visible_set=int((hard[(hard.arm=='current')&(hard.seed==11)].multi_clue_sets>0).sum()))
    (OUT/'checks.json').write_text(json.dumps(j,indent=2)+'\n')
    print(summary.to_string(index=False))
    print(c.query("condition=='hard' and metric=='recall'").to_string(index=False))
    print(json.dumps(j))


if __name__=='__main__':
    main()
