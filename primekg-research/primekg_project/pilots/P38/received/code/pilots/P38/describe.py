"""Describe pathway-level changes and the gain attributable to simply combining shortlists."""
import numpy as np
import pandas as pd
from support_fit import RESULTS,C,data,episode
from p37_metrics import estimates


def describe():
    df=pd.read_csv(RESULTS/'queries.csv.gz')
    # Post hoc comparison with the original frozen archive, using the same pathways and denominators.
    archive=pd.read_csv(RESULTS/'reference_audit.csv.gz')
    by_query=df[df.arm=='genuine'].groupby(['path','group','draw','condition'],as_index=False).agg(den=('den','first'),student=('recall','mean'))
    paired=archive.merge(by_query,on=['path','group','draw','condition'],validate='one_to_one')
    paired['student_minus_historical']=paired.student-100*paired.hits_historical/paired.den
    paired.groupby(['condition','path']).student_minus_historical.mean().groupby('condition').mean().to_csv(
        RESULTS/'historical_sensitivity.csv')
    hard=df[df.condition=='hard']
    p=hard.groupby(['path','group','arm']).recall.mean().unstack()
    for ref in ['current','union','labels','substitute']:
        d=p.genuine-p[ref]
        p['gain_vs_'+ref]=d
    p.to_csv(RESULTS/'hard_pathway_changes.csv')
    cols=['seed','arm','recall','new_hits','lost_hits','net_hits']
    by=hard.groupby(['seed','arm']).agg(recall=('recall','mean'),new_hits=('new_hits','sum'),lost_hits=('lost_hits','sum')).reset_index()
    by['net_hits']=by.new_hits-by.lost_hits
    by[cols].to_csv(RESULTS/'hard_turnover.csv',index=False)
    arms=hard.groupby(['path','group','arm']).recall.mean().unstack()
    # This separates changes of candidate set and scorer without assuming candidate effects are additive.
    decomp=[]
    for a,b in [('union','current'),('labels','union'),('genuine','labels'),('genuine','union'),('genuine','current')]:
        d=arms[a]-arms[b]
        val,lo,hi=estimates(d)
        decomp.append(dict(arm=a,ref=b,estimate=val,low=lo,high=hi,
                           pathways_gained=int((d>1e-10).sum()),pathways_tied=int((abs(d)<=1e-10).sum()),
                           pathways_lost=int((d< -1e-10).sum())))
    pd.DataFrame(decomp).to_csv(RESULTS/'hard_decomposition.csv',index=False)

    kg=data.load()
    paths={int(kg.ids[u]):u for u in kg.train if kg.folds[u]==1}
    names=pd.read_csv(C.NAMES).set_index('index')['name'].to_dict()
    orders=np.load(RESULTS/'rankings.npz')['ranking']
    # Post hoc localization of recovered members across all paired hard rankings.
    band_records=[]
    for (path,draw),g in hard.groupby(['path','draw']):
        hidden=episode(kg,paths[path],draw,'hard')[2]
        base=orders[g.index[g.arm=='current'][0]]
        for i,row in g[g.arm=='genuine'].iterrows():
            student=orders[i]
            admitted=np.isin(student,hidden)&~np.isin(student,base)
            lost=np.isin(base,hidden)&~np.isin(base,student)
            band_records.append(dict(path=path,group=row.group,draw=draw,seed=row.seed,den=len(hidden),
                new_top20=int(admitted[:20].sum()),new_21_60=int(admitted[20:60].sum()),
                new_61_128=int(admitted[60:128].sum()),new_129_256=int(admitted[128:].sum()),
                lost_from_256=int(lost.sum()),old_top20_lost_from_256=int(lost[:20].sum()),
                ideal_student=100*min(20,int(np.isin(student,hidden).sum()))/len(hidden),
                ideal_current=100*min(20,int(np.isin(base,hidden).sum()))/len(hidden)))
    pd.DataFrame(band_records).to_csv(RESULTS/'admitted_members_by_rank.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    records=[]
    one=hard.query("seed==11 and draw==20")
    for path,rows in one.groupby('path'):
        u=paths[path]
        hidden=episode(kg,u,20,'hard')[2]
        student=orders[rows.index[rows.arm=='genuine'][0]]
        for ref in ('labels','current'):
            old=orders[rows.index[rows.arm==ref][0]]
            oldrank={int(g):j+1 for j,g in enumerate(old)}
            newrank={int(g):j+1 for j,g in enumerate(student)}
            for status,diff in [('gained',np.setdiff1d(student[:20],old[:20])),
                                ('displaced',np.setdiff1d(old[:20],student[:20]))]:
                for idx in np.intersect1d(diff,hidden):
                    protein=int(kg.cand[idx])
                    records.append(dict(path_id=path,pathway=names.get(path,''),ref=ref,status=status,
                                        protein_id=protein,protein=names.get(protein,''),student_rank=newrank.get(idx),
                                        ref_rank=oldrank.get(idx)))
    pd.DataFrame(records,columns=['path_id','pathway','ref','status','protein_id','protein','student_rank','ref_rank']).to_csv(
        RESULTS/'named_top20_changes.csv',index=False)


if __name__=='__main__':
    describe()
