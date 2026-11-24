"""Descriptive diagnostics for distinguishing shortlist turnover from changes in final ranking."""
import numpy as np
import pandas as pd
from retriever import OUT, data, episode


def main():
    kg=data.load()
    paths={int(kg.ids[u]):int(u) for u in kg.train if kg.folds[u]==0}
    df=pd.read_csv(OUT/'queries.csv.gz')
    ranks=np.load(OUT/'rankings.npz')['ranking']
    rows=[]
    upper=[]
    overlaps=[]
    hard=df[df.condition=='hard']
    for (path,draw),all_seeds in hard.groupby(['path','draw']):
        hidden=episode(kg,paths[path],draw,'hard')[2]
        for seed,s in all_seeds.groupby('seed'):
            mats={a:ranks[s.index[s.arm==a][0]] for a in ('current','set','additive','protected')}
            ref=mats['current']
            new=mats['set']
            base_hits=len(np.intersect1d(ref[:20],hidden))
            entrants=np.setdiff1d(np.intersect1d(new,hidden),ref)
            joint=np.union1d(np.intersect1d(new,hidden),np.intersect1d(ref,hidden))
            upper.append(dict(path=path,draw=draw,seed=seed,
                ideal_new_hits=100*min(len(entrants),20-base_hits)/len(hidden),
                union_list_ceiling=100*min(20,len(joint))/len(hidden)))
            for arm in ('set','additive','protected'):
                rank=mats[arm]
                take=np.isin(rank,hidden)&~np.isin(rank,ref)
                bins=np.histogram(np.flatnonzero(take)+1,bins=[1,21,61,129,257])[0]
                rows.append(dict(arm=arm,path=path,group=int(s.group.iloc[0]),draw=draw,seed=seed,
                      r1_20=bins[0],r21_60=bins[1],r61_128=bins[2],r129_256=bins[3]))
            overlaps.append(dict(path=path,draw=draw,seed=seed,
                shared_256=len(np.intersect1d(mats['set'],mats['additive'])),
                shared_20=len(np.intersect1d(mats['set'][:20],mats['additive'][:20]))))
    b=pd.DataFrame(rows).groupby('arm')[['r1_20','r21_60','r61_128','r129_256']].sum()
    expected=hard.groupby('arm').added_recorded.sum()
    np.testing.assert_array_equal(b.sum(axis=1),expected[b.index])
    b.to_csv(OUT/'entrant_rank_bins.csv')
    q=pd.DataFrame(upper).groupby('path')[['ideal_new_hits','union_list_ceiling']].mean()
    q.mean().rename('percent_or_points').to_csv(OUT/'union_opportunity.csv')
    s=hard[hard.arm=='set'].copy()
    s['new_from_outside']=100*s.entrants_top20/s.den
    s['removed_old_hits']=100*s.displaced_old_top20/s.den
    s['retained_net']=100*(s.new_hits-s.lost_hits-s.entrants_top20+s.displaced_old_top20)/s.den
    s.groupby('path')[['new_from_outside','removed_old_hits','retained_net']].mean().mean().rename('points').to_csv(OUT/'turnover_decomposition.csv')
    pd.DataFrame(overlaps)[['shared_256','shared_20']].describe().to_csv(OUT/'set_additive_overlap.csv')
    training=hard[(hard.arm=='current')&(hard.seed==11)].copy()
    print('Hard views with a multi-clue visible hyperedge:',(training.multi_clue_sets>0).sum(),'of',len(training))
    print(b.to_string())


if __name__=='__main__':
    main()
