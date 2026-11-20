"""P15 scaling, P16 clean inputs, P17 controlled removal of graph evidence.

No reserved evaluation. Previous results are preserved in motif_innovation.
The hard-answer pool is fixed before P17 interventions; all graph-dependent
representations and fixed ranking scores are recomputed after each intervention.
"""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,os,time
import motif_core as c
import numpy as np
import pandas as pd
import torch
from scipy import sparse
from torch_geometric.data import Data
from motif import tasks
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'results';CACHE=ROOT/'cache'
CONF=json.loads((ROOT/'protocol.json').read_text());OLD=ROOT.parent/'motif_innovation'
pk=c.pk

def identity():
    """Changing protocol, graph, or preparation code requires a fresh cache."""
    h=hashlib.sha256()
    for p in [ROOT/'protocol.json',ROOT/'stage2.py',ROOT/'motif_core.py',ROOT/'data/pilot/edges.npz']:
        h.update(p.read_bytes())
    return h.hexdigest()

def query(u,condition,draw):
    hard,_,excluded,truth=c.episode(pk,u,'hard',draw)
    if condition=='clean':
        true5,_,_=pk.sample(u,draw)
        order=np.random.default_rng([763,int(pk.ids[u]),draw]).permutation(5)
        context=true5[order]
    else:context=hard
    active=np.arange(3 if condition=='three_clues' else 5)
    return context,active,excluded,truth

def fixed_scores(clues,m,condition):
    """Return scores for the full protein universe, never supplied hidden labels."""
    overlap=np.asarray(m[:,clues].sum(1)).ravel()
    weights=(overlap/np.maximum(1,pk.sizes[pk.train]+len(clues)-overlap))**2
    vote=np.asarray(m.T@weights).ravel()
    interactions=(pk.P>0).astype(float)
    functions=(pk.G>0).astype(float)
    if condition=='no_ppi':interactions=sparse.csr_matrix(interactions.shape)
    if condition=='no_functions':functions=sparse.csr_matrix(functions.shape)
    a=sparse.bmat([[interactions,m.T,functions],[m,None,None],[functions.T,None,None]],format='csr')
    links=np.asarray(a.sum(0)).ravel();transition=(a@sparse.diags(1/np.maximum(links,1))).tocsr()
    walk=c.geometric_mean(c.clue_wise_walks(transition,links,len(pk.cand),clues))
    allowed=np.setdiff1d(np.arange(len(pk.cand)),clues)
    vr=c.rank(vote,allowed);wr=c.rank(walk,allowed)
    rv=np.full(len(pk.cand),len(pk.cand));rw=rv.copy()
    rv[vr]=np.arange(len(vr));rw[wr]=np.arange(len(wr))
    return dict(vote=vote,walk=walk,rrf=1/(61+rv)+1/(61+rw),pool=np.union1d(vr[:64],wr[:64]))

def graph(proteins,support,m,condition):
    """Remove the requested edge family BEFORE constructing relation motifs."""
    if condition not in ('no_ppi','no_functions'):return c.local_graph(proteins,support,m)
    n=len(proteins)
    go=pk.G[proteins].tocoo()
    if condition=='no_functions':go=sparse.coo_matrix(go.shape)
    terms,gidx=np.unique(go.col,return_inverse=True)
    bg=m[:,proteins].tocoo();cats,pidx=np.unique(bg.row,return_inverse=True)
    inter=pk.P[proteins][:,proteins].tocoo()
    if condition=='no_ppi':inter=sparse.coo_matrix(inter.shape)
    triples=np.concatenate([
        np.stack([n+1+len(terms)+pidx,1+bg.col,np.zeros(bg.nnz,int)],1),
        np.stack([1+inter.row,1+inter.col,np.ones(inter.nnz,int)],1),
        np.stack([1+go.row,n+1+gidx,np.full(go.nnz,2,int)],1),
        np.array([[0,1+int(i),0] for i in support])])
    edges=torch.tensor(triples,dtype=torch.long);idx=edges[:,:2].T.contiguous()
    obj=Data(edge_index=torch.cat([idx,idx.flip(0)],1),edge_type=torch.cat([edges[:,2],edges[:,2]+3]),
             num_relations=6,num_nodes=n+1+len(terms)+len(cats),device=torch.device('cpu'))
    removed=(1,4) if condition=='no_ppi' else (2,5)
    assert not torch.isin(obj.edge_type,torch.tensor(removed)).any()
    return tasks.build_relation_hypergraph(obj)

def path_for(split,u,draw,condition):return CACHE/f'{split}_{condition}_{int(pk.ids[u])}_{draw}.pt'

def prepare_one(model,split,u,draw,condition):
    context,active,excluded,truth=query(u,condition,draw)
    m,allowed=c.masked_membership(u,split)
    # Exact old caches may be reused only for unchanged hard queries.
    old=OLD/'cache'/f'{split}_{int(pk.ids[u])}_{draw}.pt'
    if condition=='hard' and old.exists():
        row=torch.load(old,map_location='cpu',weights_only=False)
        assert np.array_equal(row['clues'],context)
        assert row['masked_rows']==int((~allowed).sum())
        row.update(condition=condition,active=active)
        return row
    base=fixed_scores(context,m,'hard' if condition!='clean' else 'clean')
    pool=base['pool']
    scores=base if condition in ('hard','clean') else fixed_scores(context[active],m,condition)
    proteins=np.r_[context,pool]
    graphs=[graph(proteins,support,m,condition) for support in [active,*[[i] for i in active]]]
    views=[c.prefix(model,g) for g in graphs]
    visible=~np.isin(pool,excluded);target=np.isin(pool,truth)&visible
    assert len(set(proteins))==len(proteins)
    return dict(path=int(pk.ids[u]),group=int(pk.groups[u]),split=split,condition=condition,draw=draw,
                clues=context,active=active,pool=pool,views=views,visible=visible,target=target,
                den=len(truth)-5,masked_rows=int((~allowed).sum()),
                graph_nodes=graphs[0].num_nodes,graph_edges=graphs[0].num_edges,
                **{name:scores[name][pool] for name in ('vote','walk','rrf')})

def jobs():
    train=[('train',int(u),draw,'hard') for draw in CONF['training_draw_per_epoch'] for u in sorted(pk.train)]
    dev=[('dev',int(u),draw,condition) for condition in ('hard','clean') for draw in (110,111,112) for u in pk.valid]
    dev += [('dev',int(u),110,condition) for condition in ('three_clues','no_ppi','no_functions') for u in pk.valid]
    return train+dev

_MODEL=None
def init_worker():
    global _MODEL
    torch.set_num_threads(1);_MODEL=c.load_model()

def worker(job):
    split,u,draw,condition=job;dest=path_for(*job)
    if not dest.exists():torch.save(prepare_one(_MODEL,*job),dest)
    return dict(split=split,path=int(pk.ids[u]),group=int(pk.groups[u]),draw=draw,condition=condition,file=dest.name)

def prepare(workers=4):
    stamp=ROOT/'cache_signature.json';signature=identity()
    if stamp.exists() and json.loads(stamp.read_text())['signature']!=signature:
        raise RuntimeError('Preparation code/protocol/data changed. Preserve old results and use a fresh cache directory.')
    stamp.write_text(json.dumps(dict(signature=signature),indent=2))
    start=time.monotonic();rows=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers,initializer=init_worker) as pool:
        for i,row in enumerate(pool.map(worker,jobs(),chunksize=5)):
            rows.append(row)
            if (i+1)%100==0:print('prepared',i+1,'of',len(jobs()),'seconds',round(time.monotonic()-start,1),flush=True)
    pd.DataFrame(rows).to_csv(OUT/'manifest.csv',index=False)
    (OUT/'preparation.json').write_text(json.dumps(dict(queries=len(rows),seconds=time.monotonic()-start,workers=workers),indent=2))

def load(split,draw=None,condition=None):
    assert split in ('train','dev')
    manifest=pd.read_csv(OUT/'manifest.csv');keep=manifest.split==split
    if draw is not None:keep&=manifest.draw==draw
    if condition is not None:keep&=manifest.condition==condition
    return [torch.load(CACHE/f,map_location='cpu',weights_only=False) for f in manifest.loc[keep,'file']]

def train_all():
    """Load one training draw at a time and update all paired models on that draw.

    This avoids loading several gigabytes repeatedly for each model. Each model
    has its own optimizer, RNG and exact same per-seed pathway permutation.
    """
    import gc
    models={};optimizers={};initial={};rngs={};logs={};diagnostics={}
    for mode in CONF['models']:
        for seed in CONF['training_seeds']:
            key=(mode,seed);net=c.Ranker(mode,seed);models[key]=net
            parameters=[p for p in net.parameters() if p.requires_grad]
            optimizers[key]=torch.optim.AdamW(parameters,lr=1e-4,weight_decay=1e-4)
            initial[key]={n:p.detach().clone() for n,p in net.named_parameters() if p.requires_grad}
            rngs[key]=np.random.default_rng(seed);logs[key]=[];diagnostics[key]={}
    for epoch,draw in enumerate(CONF['training_draw_per_epoch'],1):
        rows=load('train',draw,'hard')
        for key,net in models.items():
            start=time.monotonic();optimizer=optimizers[key];losses=[];skipped=0
            for i in rngs[key].permutation(len(rows)):
                row=rows[i]
                if not row['target'].any():skipped+=1;continue
                optimizer.zero_grad();score=net(row);loss=c.loss_fn(score,row)
                if loss is None:skipped+=1;continue
                assert torch.isfinite(loss);loss.backward()
                if not diagnostics[key]:
                    diagnostics[key]={n:float(p.grad.norm()) for n,p in net.named_parameters() if p.requires_grad and p.grad is not None}
                torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad],1.0)
                optimizer.step();losses.append(float(loss.detach()))
            record=dict(mode=key[0],seed=key[1],epoch=epoch,draw=draw,loss=float(np.mean(losses)),
                        trained_queries=len(losses),skipped=skipped,seconds=time.monotonic()-start)
            logs[key].append(record);print(record,flush=True)
            pd.DataFrame(logs[key]).to_csv(OUT/f'{key[0]}_{key[1]}_training.csv',index=False)
        del rows;gc.collect()
    for key,net in models.items():
        mode,seed=key
        update={n:float((p.detach()-initial[key][n]).norm()) for n,p in net.named_parameters() if p.requires_grad}
        assert any(v>0 for n,v in update.items() if 'layers.4.' in n)
        assert any(v>0 for n,v in update.items() if 'layers.5.' in n)
        (OUT/f'{mode}_{seed}_diagnostics.json').write_text(json.dumps(dict(mode=mode,seed=seed,
           trainable_parameters=sum(p.numel() for p in net.parameters() if p.requires_grad),
           first_gradient_norms=diagnostics[key],parameter_update_norms=update),indent=2))
        torch.save(dict(state_dict=net.state_dict(),mode=mode,seed=seed,epochs=4),OUT/f'{mode}_{seed}.pt')
    evaluate(models)

def evaluate(models=None):
    """Predictions for all locked development conditions, never reserved pathways."""
    if models is None:
        models={}
        for mode in CONF['models']:
            for seed in CONF['training_seeds']:
                net=c.Ranker(mode,seed);saved=torch.load(OUT/f'{mode}_{seed}.pt',map_location='cpu',weights_only=True)
                net.load_state_dict(saved['state_dict'],strict=True);models[(mode,seed)]=net
    frozen=c.Ranker('merged',11);records=[];characteristics=[]
    for condition in ('hard','clean','three_clues','no_ppi','no_functions'):
        rows=load('dev',condition=condition)
        with torch.no_grad():
            for row in rows:
                common=dict(path=row['path'],group=row['group'],draw=row['draw'],condition=condition,hidden=row['den'])
                nh=int(row['target'].sum())
                characteristics.append(dict(**common,pool=len(row['pool']),retrieved_targets=nh,
                   coverage=nh/row['den'],ceiling20=min(20,nh)/row['den'],graph_nodes=row['graph_nodes'],graph_edges=row['graph_edges']))
                for (mode,seed),net in models.items():
                    score=net(row).numpy();assert np.isfinite(score).all()
                    hits,r=c.evaluate_scores(row,score)
                    records.append(dict(**common,mode=mode,seed=seed,hits=hits,recall=r))
                for mode,score in [('rrf',row['rrf']),('vote',row['vote']),('walk',row['walk']),('frozen_motif',frozen(row).numpy())]:
                    hits,r=c.evaluate_scores(row,score)
                    records.append(dict(**common,mode=mode,seed=0,hits=hits,recall=r))
        print('evaluated',condition,len(rows),'queries',flush=True)
        pd.DataFrame(records).to_csv(OUT/'predictions.csv',index=False)
        pd.DataFrame(characteristics).to_csv(OUT/'query_characteristics.csv',index=False)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','train','evaluate']);parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    if args.command=='prepare':prepare(args.workers)
    elif args.command=='train':train_all()
    else:evaluate()
