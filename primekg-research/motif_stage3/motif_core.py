"""Development-only MOTIF architecture experiment on real PrimeKG relationships.

The input is five supplied proteins, four recorded members and one annotation-
matched replacement. A union of two FIXED retrievers supplies eligible answers.
Every training query loses its entire pathway-overlap group BEFORE retrieval,
graph construction, and MOTIF relation-motif construction. Reserved pathways
are never scored. `bad` is never provided to a predictor.

Training changes the last two genuine MOTIF entity message-passing layers and
the original scoring head. Earlier layers and the relation encoder are frozen;
caching their outputs is numerically equivalent to recomputing those layers.
The proposed addition is candidate-dependent attention over five separately
computed clue representations. Equal pooling is its matched ablation.
"""
from pathlib import Path
import argparse, copy, hashlib, json, os, sys, time
ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('PRIMEKG_PILOT_DATA', ROOT/'data'))
sys.path[:0] = [str(ROOT/'.deps'),str(ROOT/'upstream'),str(DATA),str(DATA/'pilot'),str(DATA.parent/'legacy')]
import numpy as np
import pandas as pd
import torch
from torch import nn
from scipy import sparse
from torch_geometric.data import Data
from motif import models, tasks
from walk_common import episode, clue_wise_walks, geometric_mean, rank_candidates
import common as pk
torch.set_num_threads(1)
OUT=ROOT/'results'; CACHE=ROOT/'cache'
OUT.mkdir(exist_ok=True); CACHE.mkdir(exist_ok=True)
CHECKSUM='0f2e4f7d21e01dc7c54d10b0db1a5de55c467a76f4ea2708f3ce6556a7654f8c'

def load_model():
    """Strictly load the authors' published pretrained model, without random keys."""
    conf=dict(input_dim=64,hidden_dims=[64]*6,aggregate_func='sum',short_cut=True)
    model=models.MOTIF(dict(conf),dict(conf,message_func='distmult',layer_norm=True))
    path=ROOT/'upstream/ckpts/motif_3g.pth'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==CHECKSUM
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True)['model'],strict=True)
    for layer in [*model.relation_model.layers,*model.entity_model.layers]: layer.use_triton=False
    return model.eval()

def rank(score,allowed=None):
    ids=np.arange(len(score)) if allowed is None else np.asarray(allowed)
    return ids[np.lexsort((pk.tie[ids],-score[ids]))]

def masked_membership(u, split):
    """Remove all training pathway rows in the query's overlap group, not one row."""
    assert split in ('train','dev')
    allowed=pk.groups[pk.train]!=pk.groups[u]
    if split=='dev': assert allowed.all()
    m=pk.mem_train.multiply(allowed[:,None]).tocsr();m.eliminate_zeros()
    assert m[~allowed].nnz==0
    return m,allowed

def retrieve(clues,m):
    """No hidden labels are arguments. Fixed vote and restart walk share the mask."""
    overlap=np.asarray(m[:,clues].sum(1)).ravel()
    weights=(overlap/np.maximum(1,pk.sizes[pk.train]+len(clues)-overlap))**2
    vote=np.asarray(m.T@weights).ravel()
    a=sparse.bmat([[(pk.P>0).astype(float),m.T,(pk.G>0).astype(float)],
                  [m,None,None],[(pk.G.T>0).astype(float),None,None]],format='csr')
    links=np.asarray(a.sum(0)).ravel()
    transition=(a@sparse.diags(1/np.maximum(links,1))).tocsr()
    walk=geometric_mean(clue_wise_walks(transition,links,len(pk.cand),clues))
    allowed=np.setdiff1d(np.arange(len(pk.cand)),clues)
    vr=rank(vote,allowed);wr=rank(walk,allowed)
    pool=np.union1d(vr[:64],wr[:64])
    rv=np.full(len(pk.cand),len(pk.cand));rw=rv.copy()
    rv[vr]=np.arange(len(vr));rw[wr]=np.arange(len(wr))
    return pool,1/(61+rv[pool])+1/(61+rw[pool]),vote[pool],walk[pool]

def local_graph(proteins,support,m):
    """Same background for each clue view; only query-to-clue attachments change.

    Reverse message edges are generated exactly as in the earlier MOTIF pilot,
    including its symmetric PPI convention, for compatibility with that model.
    The relation hypergraph is built AFTER the complete group mask.
    """
    n=len(proteins);go=pk.G[proteins].tocoo();terms,gidx=np.unique(go.col,return_inverse=True)
    bg=m[:,proteins].tocoo();cats,pidx=np.unique(bg.row,return_inverse=True)
    ppi=pk.P[proteins][:,proteins].tocoo()
    triples=np.concatenate([
      np.stack([n+1+len(terms)+pidx,1+bg.col,np.zeros(bg.nnz,int)],1),
      np.stack([1+ppi.row,1+ppi.col,np.ones(ppi.nnz,int)],1),
      np.stack([1+go.row,n+1+gidx,np.full(go.nnz,2,int)],1),
      np.array([[0,1+int(i),0] for i in support])])
    edge=torch.as_tensor(triples,dtype=torch.long);idx=edge[:,:2].T.contiguous()
    obj=Data(edge_index=torch.cat([idx,idx.flip(0)],1),edge_type=torch.cat([edge[:,2],edge[:,2]+3]),
             num_relations=6,num_nodes=n+1+len(terms)+len(cats),device=torch.device('cpu'))
    return tasks.build_relation_hypergraph(obj)

def relational_adjacencies(data):
    """Six sparse matrices, following the released CPU RSPMM convention.

    This exactly implements the published sum/DistMult operator using PyTorch
    sparse matrix multiplication, avoiding a platform-specific extension.
    Duplicate message edges retain their multiplicity when coalesced.
    """
    matrices=[]
    for r in range(6):
        # The released fused kernel uses edge_index[0] as OUTPUT row and [1]
        # as INPUT column (the opposite of PyG's usual unfused convention).
        # Preserve this checkpoint convention; parity against upstream is tested.
        ix=data.edge_index[:,data.edge_type==r]
        matrices.append(torch.sparse_coo_tensor(ix,torch.ones(ix.shape[1]),
                       (data.num_nodes,data.num_nodes)).coalesce())
    return matrices

def step(layer,h,boundary,rel,adj):
    """MOTIF DistMult messages, sum aggregation, boundary, update, residual."""
    relations=layer.relation_projection(rel)[0]
    update=boundary
    for r,a in enumerate(adj):
        update=update+torch.sparse.mm(a,h)*relations[r]
    out=layer.linear(torch.cat([h,update],-1))
    if layer.layer_norm is not None: out=layer.layer_norm(out)
    if layer.activation is not None: out=layer.activation(out)
    return h+out

@torch.no_grad()
def prefix(model,data):
    """Cache only FROZEN computations, never outputs of layers being trained."""
    rel=model.relation_model(data.relation_hypergraph,torch.zeros(1,dtype=torch.long))
    query=rel[0,0];boundary=torch.zeros(data.num_nodes,64);boundary[0]=query
    adj=relational_adjacencies(data);h=boundary
    for layer in model.entity_model.layers[:4]:h=step(layer,h,boundary,rel,adj)
    return dict(h=h,rel=rel,boundary=boundary,adj=adj)

def suffix(model,view,n_candidates):
    h=view['h']
    for layer in model.entity_model.layers[4:]:
        h=step(layer,h,view['boundary'],view['rel'],view['adj'])
    # Anonymous node 0, five clue proteins 1..5, answer candidates 6 onwards.
    h=h[6:6+n_candidates]
    return torch.cat([h,view['rel'][0,0].expand(len(h),-1)],-1)

def prepare_one(model,u,split,draw):
    clues,_,excluded,truth=episode(pk,int(u),'hard',draw)
    m,allowed=masked_membership(u,split)
    pool,rrf,vote,walk=retrieve(clues,m)
    proteins=np.r_[clues,pool]
    assert len(np.unique(proteins))==len(proteins)
    # Construct model inputs BEFORE constructing supervision and scoring masks.
    graphs=[local_graph(proteins,support,m) for support in [range(5),*[ [i] for i in range(5) ]]]
    views=[prefix(model,g) for g in graphs]
    visible=~np.isin(pool,excluded);target=np.isin(pool,truth)&visible
    assert not set(clues)&set(pool)
    row=dict(path=int(pk.ids[u]),group=int(pk.groups[u]),split=split,draw=draw,clues=clues,pool=pool,
      views=views,rrf=rrf,vote=vote,walk=walk,visible=visible,target=target,den=len(truth)-5,
      masked_rows=int((~allowed).sum()),graph_nodes=graphs[0].num_nodes,graph_edges=graphs[0].num_edges)
    return row

class Ranker(nn.Module):
    """Three arms: original merged clues; separate/mean; separate/learned gate.

    The gate sees a candidate's representation from one clue, the average
    representation from the other clues, and their difference. Its shared
    weights do not depend on clue position. Softmax is across the five clues.
    It does not see the identity of the deliberately replaced clue.
    """
    def __init__(self,mode,seed):
        super().__init__();torch.manual_seed(seed)
        self.model=load_model();self.mode=mode
        for p in self.model.parameters():p.requires_grad_(False)
        for module in [*self.model.entity_model.layers[4:],self.model.entity_model.mlp]:
            for p in module.parameters():p.requires_grad_(True)
        if mode in ('gate','global'):
            self.gate=nn.Sequential(nn.Linear(384,32),nn.ReLU(),nn.Linear(32,1))
            nn.init.zeros_(self.gate[-1].weight);nn.init.zeros_(self.gate[-1].bias)
        assert mode in ('merged','mean','gate','max','global')

    def forward(self,row,perm=None,uniform=False):
        count=len(row['pool'])
        if self.mode=='merged':
            return self.model.entity_model.mlp(suffix(self.model,row['views'][0],count)).squeeze(-1)
        views=row['views'][1:]
        if perm is not None:views=[views[i] for i in perm]
        h=torch.stack([suffix(self.model,v,count) for v in views])
        logits=self.model.entity_model.mlp(h).squeeze(-1)
        if self.mode=='mean' or uniform:return logits.mean(0)
        if self.mode=='max':return logits.max(0).values
        others=(h.sum(0,keepdim=True)-h)/(len(views)-1)
        inputs=torch.cat([h,others,h-others],-1)
        if self.mode=='global':inputs=inputs.mean(1,keepdim=True)
        weights=torch.softmax(self.gate(inputs).squeeze(-1),dim=0).expand_as(logits)
        self.last_weights=weights.detach()
        return (weights*logits).sum(0)

def evaluate_scores(row,scores):
    eligible=np.flatnonzero(row['visible'])
    order=eligible[np.lexsort((pk.tie[row['pool'][eligible]],-np.asarray(scores)[eligible]))][:20]
    hits=int(row['target'][order].sum())
    return hits,hits/row['den']

def cache_jobs(ntrain=192,draws=(110,111,112)):
    """Choose training pathways by a fixed hash, unrelated to model outcomes."""
    choose=sorted(pk.train,key=lambda u:hashlib.sha256(f'20261119:{pk.ids[u]}'.encode()).hexdigest())[:ntrain]
    return [('train',int(u),20) for u in choose]+[('dev',int(u),draw) for draw in draws for u in pk.valid]

def prepare(ntrain=192,draws=(110,111,112)):
    model=load_model();start=time.monotonic();manifest=[]
    for i,(split,u,rep) in enumerate(cache_jobs(ntrain,draws)):
        path=CACHE/f'{split}_{pk.ids[u]}_{rep}.pt'
        if not path.exists():torch.save(prepare_one(model,u,split,rep),path)
        manifest.append(dict(split=split,path=int(pk.ids[u]),group=int(pk.groups[u]),draw=rep,file=path.name))
        if (i+1)%10==0:print('prepared',i+1,'elapsed',round(time.monotonic()-start,1),flush=True)
    pd.DataFrame(manifest).to_csv(OUT/'manifest.csv',index=False)

def load_rows(split):
    assert split in ('train','dev')
    manifest=pd.read_csv(OUT/'manifest.csv')
    return [torch.load(CACHE/f,map_location='cpu',weights_only=False) for f in manifest.loc[manifest.split==split,'file']]

def loss_fn(score,row):
    """All retrieved known positives versus unrecorded candidates, query-balanced.

    Unrecorded is not biologically confirmed negative. Queries with no retrieved
    recorded positives cannot provide a ranking gradient and are logged/skipped.
    """
    positive=torch.tensor(row['target']);negative=torch.tensor(row['visible']&~row['target'])
    if not positive.any() or not negative.any():return None
    return torch.nn.functional.softplus(score[negative][None,:]-score[positive][:,None]).mean()

def train_arm(mode,seed,epochs=4):
    train=load_rows('train');dev=load_rows('dev');net=Ranker(mode,seed)
    parameters=[p for p in net.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(parameters,lr=1e-4,weight_decay=1e-4)
    initial={n:p.detach().clone() for n,p in net.named_parameters() if p.requires_grad}
    log=[];start=time.monotonic();gradient={};rng=np.random.default_rng(seed)
    for epoch in range(epochs):
        losses=[];skipped=0
        for j in rng.permutation(len(train)):
            row=train[j];optimizer.zero_grad();score=net(row);loss=loss_fn(score,row)
            if loss is None:skipped+=1;continue
            loss.backward()
            if not gradient:
                gradient={n:float(p.grad.norm()) for n,p in net.named_parameters() if p.requires_grad and p.grad is not None}
            torch.nn.utils.clip_grad_norm_(parameters,1.0);optimizer.step();losses.append(float(loss.detach()))
        log.append(dict(mode=mode,seed=seed,epoch=epoch+1,loss=float(np.mean(losses)),trained_queries=len(losses),
                        skipped_queries=skipped,seconds=time.monotonic()-start))
        print(log[-1],flush=True)
    rows=[]
    with torch.no_grad():
        for row in dev:
            score=net(row).numpy();hits,recall=evaluate_scores(row,score)
            record=dict(mode=mode,seed=seed,path=row['path'],group=row['group'],draw=row['draw'],
                       hidden=row['den'],hits=hits,recall=recall)
            if mode in ('gate','global'):
                weights=net.last_weights.numpy()
                record['weight_max_mean']=float(weights.max(0).mean())
                record['weight_entropy_mean']=float(-(weights*np.log(weights+1e-12)).sum(0).mean())
                uniform=net(row,uniform=True).numpy();record['recall_force_uniform']=evaluate_scores(row,uniform)[1]
            rows.append(record)
    update={n:float((p.detach()-initial[n]).norm()) for n,p in net.named_parameters() if p.requires_grad}
    diagnostics=dict(mode=mode,seed=seed,trainable_parameters=sum(p.numel() for p in parameters),
                     first_gradient_norms=gradient,parameter_update_norms=update,epochs=epochs)
    # A nonzero GNN parameter update is mandatory before calling this GNN training.
    assert any(v>0 for n,v in update.items() if 'layers.4.' in n)
    assert any(v>0 for n,v in update.items() if 'layers.5.' in n)
    stem=f'{mode}_{seed}'
    pd.DataFrame(rows).to_csv(OUT/f'{stem}_predictions.csv',index=False)
    pd.DataFrame(log).to_csv(OUT/f'{stem}_training.csv',index=False)
    (OUT/f'{stem}_diagnostics.json').write_text(json.dumps(diagnostics,indent=2))
    torch.save({'state_dict':net.state_dict(),'mode':mode,'seed':seed,'epochs':epochs},OUT/f'{stem}.pt')

def baselines():
    net=Ranker('merged',11);rows=[]
    with torch.no_grad():
        for row in load_rows('dev'):
            for name,score in [('vote',row['vote']),('walk',row['walk']),('rrf',row['rrf']),
                               ('frozen_motif',net(row).numpy())]:
                hits,r=evaluate_scores(row,score)
                rows.append(dict(mode=name,seed=0,path=row['path'],group=row['group'],draw=row['draw'],
                                 hidden=row['den'],hits=hits,recall=r))
    pd.DataFrame(rows).to_csv(OUT/'baselines_predictions.csv',index=False)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','train','baselines'])
    parser.add_argument('--mode',choices=['merged','mean','gate','max','global'],default='gate')
    parser.add_argument('--seed',type=int,default=11);parser.add_argument('--epochs',type=int,default=4)
    parser.add_argument('--ntrain',type=int,default=192)
    args=parser.parse_args()
    if args.command=='prepare':prepare(args.ntrain)
    elif args.command=='train':train_arm(args.mode,args.seed,args.epochs)
    else:baselines()
