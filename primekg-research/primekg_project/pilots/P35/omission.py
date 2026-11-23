"""Evaluate frozen six-view fits on truly shorter queries using new graph evidence and lists."""
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from analyse import interval
from queries import halves, retrieval
from reference import B,C,CACHE,data,evidence,fusion,load_reference,p33,p34
from six_view import SixViewCorrection
from train import OUT


def backbone_scores(net,graph_view,adj,k,n_candidates):
    """The package's ranker with its candidate offset generalized from five clues to k."""
    h=graph_view['h']
    rel=graph_view['rel']
    boundary=torch.zeros_like(h)
    boundary[0]=rel[0,0]
    for layer in net.model.entity_model.layers[C.FROZEN_LAYERS:]:
        h=B.step(layer,h,boundary,rel,adj)
    candidates=h[1+k:1+k+n_candidates]
    features=torch.cat([candidates,rel[0,0].expand(len(candidates),-1)],dim=-1)
    return net.model.entity_model.mlp(features).squeeze(-1)


def query_scores(kg,clues,mask,motif,net,combiner):
    k=len(clues)
    ranks=retrieval.retrieve(kg,clues,mask)
    cand=retrieval.wide_pool(kg,ranks,clues)
    graph=B.query_graph(kg,np.r_[clues,cand],mask,support=range(k))
    adj=B.adjacencies(graph)
    view=B.frozen_view(motif,graph,adj,'motif')
    neural=backbone_scores(net,view,adj,k,len(cand))
    if k==5:
        torch.testing.assert_close(neural,net(dict(pool=cand,views={'motif':view},adj=adj)),rtol=0,atol=0)
    ev=evidence.scale(evidence.counts(kg,clues,cand,mask))
    parts={'motif':neural.numpy(),**{key:ranks[key][cand].astype('float32') for key in ('vote','walk')}}
    tie=kg.tie[cand]
    score=p33.scorer_score(combiner,fusion.features(parts,p33.SOURCES,tie),ev,np.ones(k))
    ix,val=p34.operator(graph)
    assert not np.intersect1d(cand,clues).size and len(cand)==256
    return score,dict(n=int(graph.num_nodes),clues=clues,op_idx=ix,op_val=val,nodes=np.arange(1+k,1+k+len(cand))),cand,tie


@torch.no_grad()
def main():
    kg=data.load()
    motif,nets,scorers=load_reference()
    rows=[]
    for eval_half,paths in enumerate(halves(kg)):
        models={}
        for name in ['full','uniform','learned']:
            model=SixViewCorrection(name)
            state=torch.load(CACHE/f'six_h{1-eval_half}_{name}_last.pt',weights_only=True)
            assert state['train_half']==1-eval_half
            model.load_state_dict(state['weights'])
            models[name]=model.eval()
        for u in paths:
            q=data.make_query(kg,u,20,'clean')
            mask=kg.masked_membership(u,(0,))
            p33.assert_masked(kg,mask,u,(0,))
            for k in (5,4,3):
                visible=q.clues[:k]
                base,record,cand,tie=query_scores(kg,visible,mask,motif,nets[11],scorers[11])
                scores={name:base+model(record).numpy() for name,model in models.items()}
                scores['frozen']=base
                hidden=np.setdiff1d(q.truth,visible);omitted=q.clues[k:]
                for name,score in scores.items():
                    selected=cand[np.lexsort((tie,-score.astype('float64')))[:20]]
                    hits=np.intersect1d(selected,hidden)
                    rows.append(dict(path=int(kg.ids[u]),group=int(kg.groups[u]),eval_half=eval_half,draw=20,seed=11,
                                     clues=k,readout=name,den=len(hidden),hits=len(hits),retrieved=len(np.intersect1d(cand,hidden)),
                                     deliberately_omitted=len(omitted),omitted_hits=len(np.intersect1d(selected,omitted)),
                                     recovered=' '.join(map(str,hits))))
    out=OUT/'omission'
    out.mkdir(exist_ok=True,parents=True)
    raw=pd.DataFrame(rows)
    assert len(raw)==132*3*4 and not raw.duplicated(['path','clues','readout']).any()
    raw['recall']=100*raw.hits/raw.den
    raw.to_csv(out/'predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    levels=[];contrasts=[]
    for k,df in raw.groupby('clues'):
        w=df.pivot(index=['path','group'],columns='readout',values='recall')
        for model,v in df.groupby('readout'):
            levels.append(dict(clues=k,readout=model,recall=v.recall.mean(),pool_coverage=(v.retrieved/v.den).mean()*100,
                               omitted_hits=v.omitted_hits.sum(),omitted=v.deliberately_omitted.sum()))
        for right in ['full','frozen']:
            contrasts.append(dict(clues=k,left='learned',right=right,**interval(w.learned-w[right])))
    pd.DataFrame(levels).to_csv(out/'recall.csv',index=False)
    pd.DataFrame(contrasts).to_csv(out/'contrasts.csv',index=False)
    print(pd.DataFrame(levels).to_string(index=False))


if __name__=='__main__':
    main()
