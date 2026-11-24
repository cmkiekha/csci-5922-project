"""P18–P20: matched component, training and message-gating experiments.

All predictions use the existing DEVELOPMENT pathways. Reserved groups are
never selected. Preparation recomputes graph-dependent frozen features after
each deletion. Cached features are not outputs of a component being trained.
See next_protocol.json for decisions written before outcomes.
"""
from pathlib import Path
import argparse, concurrent.futures, gc, hashlib, json, time
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch_geometric.data import Data
import motif_core as c
import stage2 as old
from motif import tasks

ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'next_cache'; OUT=ROOT/'results'; CACHE.mkdir(exist_ok=True)
CONF=json.loads((ROOT/'next_protocol.json').read_text())
ARMS=('partial','head_only','family_drop','random_drop','static_gate','message_gate','random_bio_drop')
pk=c.pk

def chosen_family(u,draw):
    """Fixed across seeds and arms, unrelated to labels or observed performance."""
    x=np.random.default_rng([1820,int(pk.ids[u]),draw]).random()
    return 'intact' if x<.5 else 'no_ppi' if x<.75 else 'no_functions'

def raw_data(graph,keep):
    """Discard old relation motifs before rebuilding them from the edited graph."""
    return tasks.build_relation_hypergraph(Data(edge_index=graph.edge_index[:,keep],
        edge_type=graph.edge_type[keep],num_nodes=graph.num_nodes,
        num_relations=6,device=torch.device('cpu')))

def random_deletion(graph,family,path,draw,preserve_membership=False):
    """Match deleted message-edge count, keeping reciprocal roles together.

    PPI's symmetric base records are grouped too: removing a PPI unit deletes
    all four directed message roles. Other biological units delete two roles.
    Query attachments are protected. This controls count, not degree/topology.
    A shuffled greedy sample is repaired if its final one-record deficit needs
    replacing a selected size-one unit with an unselected size-two PPI unit.
    It is a reproducible count-constrained random control, not uniform over all
    possible subsets of the specified edge count.
    """
    edges=graph.edge_index.numpy(); types=graph.edge_type.numpy()
    half=len(types)//2
    assert np.array_equal(types[half:],types[:half]+3)
    assert np.array_equal(edges[:,half:],edges[:,:half][::-1])
    target=int(np.sum(types[:half]==(1 if family=='no_ppi' else 2)))
    grouped={}
    for i in range(half):
        a,b=int(edges[0,i]),int(edges[1,i]);r=int(types[i])
        if a==0 or b==0:continue
        if preserve_membership and r==0:continue
        key=(r,min(a,b),max(a,b)) if r==1 else (r,a,b)
        grouped.setdefault(key,[]).append(i)
    units=list(grouped.values()); weights=np.array([len(x) for x in units])
    assert np.isin(weights,[1,2]).all()
    order=np.random.default_rng([1920,int(path),int(draw)]).permutation(len(units))
    selected=[];left=target
    for j in order:
        if weights[j]<=left:selected.append(int(j));left-=int(weights[j])
        if left==0:break
    if left:
        assert left==1
        removed=next(j for j in selected if weights[j]==1)
        selected.remove(removed)
        picked=set(selected)
        added=next(int(j) for j in order if j not in picked and weights[j]==2)
        selected.append(added);left=0
    base_removed=np.array([i for j in selected for i in units[j]],dtype=int)
    assert len(base_removed)==target
    keep=torch.ones(len(types),dtype=torch.bool)
    keep[torch.tensor(np.r_[base_removed,base_removed+half])]=False
    assert int((~keep).sum())==2*target
    assert keep[torch.tensor((edges==0).any(0))].all()
    result=raw_data(graph,keep)
    p=result.edge_index[:,result.edge_type==1].numpy().T
    assert set(map(tuple,p))==set(map(tuple,p[:,::-1]))
    return result

def file_for(split,u,draw,condition):
    return CACHE/f'{split}_{int(pk.ids[u])}_{draw}_{condition}.pt'

def prepare_row(model,split,u,draw,condition):
    """Same pools, masks and graph as P15–P17, with only the merged view cached."""
    assert split in ('train','dev')
    assert u in (set(pk.train) if split=='train' else set(pk.valid))
    context,active,excluded,truth=old.query(u,condition,draw)
    m,allowed=c.masked_membership(u,split)
    base=old.fixed_scores(context,m,'clean' if condition=='clean' else 'hard')
    pool=base['pool'];proteins=np.r_[context,pool]
    graph=old.graph(proteins,active,m,condition)
    view=c.prefix(model,graph)
    visible=~np.isin(pool,excluded);target=np.isin(pool,truth)&visible
    row=dict(path=int(pk.ids[u]),group=int(pk.groups[u]),split=split,
        condition=condition,draw=draw,clues=context,active=active,pool=pool,
        visible=visible,target=target,den=len(truth)-5,masked_rows=int((~allowed).sum()),
        views=[view],graph_nodes=graph.num_nodes,graph_edges=graph.num_edges,
        **{name:base[name][pool] for name in ('vote','walk','rrf')})
    with torch.no_grad():row['head_features']=c.suffix(model,view,len(pool))
    return row,graph,m,proteins

_MODEL=None
def init_worker():
    global _MODEL
    torch.set_num_threads(1);_MODEL=c.load_model()

def prepare_job(job):
    split,u,draw,condition=job
    dest=file_for(*job)
    row,graph,m,proteins=prepare_row(_MODEL,*job)
    torch.save(row,dest)
    record=dict(split=split,path=row['path'],group=row['group'],draw=draw,
        condition=condition,file=dest.name,nodes=row['graph_nodes'],edges=row['graph_edges'],
        family='not_training',family_edges_removed=0,random_edges_removed=0)
    if split=='train':
        family=chosen_family(u,draw);record['family']=family
        if family!='intact':
            fg=old.graph(proteins,row['active'],m,family)
            rg=random_deletion(graph,family,row['path'],draw)
            assert graph.num_edges-fg.num_edges==graph.num_edges-rg.num_edges
            # Function deletion may drop now-isolated annotation nodes; this
            # matches the existing P17 implementation and is explicitly logged.
            for arm,g in [('family_drop',fg),('random_drop',rg)]:
                r=dict(row);r['views']=[c.prefix(_MODEL,g)]
                r.pop('head_features');r.update(training_condition=family,
                    graph_nodes=g.num_nodes,graph_edges=g.num_edges)
                p=file_for(split,u,draw,arm);torch.save(r,p)
                record[arm+'_file']=p.name
                record['family_edges_removed' if arm=='family_drop' else 'random_edges_removed']=graph.num_edges-g.num_edges
    return record

def jobs():
    ans=[('train',int(u),draw,'hard') for draw in CONF['training_draws'] for u in sorted(pk.train)]
    for condition,draws in CONF['evaluation'].items():
        ans += [('dev',int(u),draw,condition) for draw in draws for u in pk.valid]
    return ans

def prepare(workers):
    digest=hashlib.sha256()
    for n in ['next_stage.py','next_protocol.json','motif_core.py','stage2.py','data/pilot/edges.npz']:
        digest.update((ROOT/n).read_bytes())
    stamp=CACHE/'signature.json';signature=digest.hexdigest()
    if stamp.exists():
        assert json.loads(stamp.read_text())['sha256']==signature,'Use a fresh cache after changing preparation.'
    stamp.write_text(json.dumps(dict(sha256=signature)))
    todo=jobs();start=time.monotonic();records=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers,initializer=init_worker) as ex:
        for i,result in enumerate(ex.map(prepare_job,todo,chunksize=4)):
            records.append(result)
            if (i+1)%250==0:print('prepared',i+1,'of',len(todo),'elapsed',round(time.monotonic()-start,1),flush=True)
    manifest=pd.DataFrame(records);manifest.to_csv(OUT/'manifest.csv',index=False)
    assert set(manifest.path).isdisjoint(set(pk.ids[pk.test]))
    (OUT/'preparation.json').write_text(json.dumps(dict(queries=len(todo),
        files=len(list(CACHE.glob('*.pt'))),seconds=time.monotonic()-start,reserved_predictions=0),indent=2))

class NextRanker(nn.Module):
    """Matched merged model, with optional static/adaptive aggregate-message gate."""
    def __init__(self,arm,seed):
        super().__init__();assert arm in ARMS;torch.manual_seed(seed)
        self.arm=arm;self.model=c.load_model();self.last_gates=[]
        for p in self.model.parameters():p.requires_grad_(False)
        mods=[self.model.entity_model.mlp]
        if arm!='head_only':mods+=list(self.model.entity_model.layers[4:])
        for module in mods:
            for p in module.parameters():p.requires_grad_(True)
        if arm in ('static_gate','message_gate'):
            self.message_gates=nn.ModuleList([nn.Sequential(nn.Linear(192,16),nn.ReLU(),nn.Linear(16,1)) for _ in range(2)])
            for gate in self.message_gates:
                nn.init.zeros_(gate[-1].weight);nn.init.zeros_(gate[-1].bias)

    def gated_step(self,layer,h,view,gate):
        rel=layer.relation_projection(view['rel'])[0]
        update=view['boundary'];norm_h=nn.functional.normalize(h,dim=-1)
        weights=[]
        for r,a in enumerate(view['adj']):
            message=torch.sparse.mm(a,h)*rel[r]
            rr=nn.functional.normalize(rel[r],dim=0).expand_as(h)
            features=torch.cat([rr,rr,rr],-1) if self.arm=='static_gate' else torch.cat([norm_h,nn.functional.normalize(message,dim=-1),rr],-1)
            alpha=2*torch.sigmoid(gate(features))
            update=update+alpha*message;weights.append(alpha.detach())
        out=layer.linear(torch.cat([h,update],-1))
        if layer.layer_norm is not None:out=layer.layer_norm(out)
        if layer.activation is not None:out=layer.activation(out)
        self.last_gates.append(torch.cat(weights,dim=1))
        return h+out

    def forward(self,row):
        if self.arm=='head_only':features=row['head_features']
        elif self.arm in ('static_gate','message_gate'):
            view=row['views'][0];h=view['h'];self.last_gates=[]
            for layer,gate in zip(self.model.entity_model.layers[4:],self.message_gates):
                h=self.gated_step(layer,h,view,gate)
            count=len(row['pool']);h=h[6:6+count]
            features=torch.cat([h,view['rel'][0,0].expand(len(h),-1)],-1)
        else:features=c.suffix(self.model,row['views'][0],len(row['pool']))
        return self.model.entity_model.mlp(features).squeeze(-1)

def train(arms):
    """Same order and optimizer schedule as P15, with separate optimizers/seeds."""
    manifest=pd.read_csv(OUT/'manifest.csv');models={};opts={};rngs={};logs={};initial={};grad={}
    for arm in arms:
        for seed in CONF['seeds']:
            key=(arm,seed);net=NextRanker(*key);models[key]=net
            opts[key]=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=1e-4,weight_decay=1e-4)
            rngs[key]=np.random.default_rng(seed);logs[key]=[];grad[key]={}
            initial[key]={n:p.detach().clone() for n,p in net.named_parameters()}
    for epoch,draw in enumerate(CONF['training_draws'],1):
        frame=manifest[(manifest.split=='train')&(manifest.draw==draw)]
        base=[torch.load(CACHE/f,map_location='cpu',weights_only=False) for f in frame.file]
        extra={}
        for arm in set(arms)&{'family_drop','random_drop','random_bio_drop'}:
            extra[arm]=[base[i] if pd.isna(f) else torch.load(CACHE/f,map_location='cpu',weights_only=False) for i,f in enumerate(frame[arm+'_file'])]
        for key,net in models.items():
            start=time.monotonic();losses=[];skipped=0;rows=extra.get(key[0],base)
            for i in rngs[key].permutation(len(rows)):
                row=rows[i]
                if not row['target'].any():skipped+=1;continue
                opts[key].zero_grad();scores=net(row);loss=c.loss_fn(scores,row)
                if loss is None:skipped+=1;continue
                assert torch.isfinite(loss);loss.backward()
                if not grad[key]:grad[key]={n:float(p.grad.norm()) for n,p in net.named_parameters() if p.requires_grad and p.grad is not None}
                torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad],1.)
                opts[key].step();losses.append(float(loss.detach()))
            rec=dict(arm=key[0],seed=key[1],epoch=epoch,draw=draw,loss=float(np.mean(losses)),updates=len(losses),skipped=skipped,seconds=time.monotonic()-start)
            logs[key].append(rec);print(rec,flush=True)
            pd.DataFrame(logs[key]).to_csv(OUT/f'{key[0]}_{key[1]}_training.csv',index=False)
        del base,extra;gc.collect()
    for key,net in models.items():
        changes={n:float((p.detach()-initial[key][n]).norm()) for n,p in net.named_parameters()}
        frozen=[n for n,p in net.named_parameters() if not p.requires_grad]
        assert all(changes[n]==0 for n in frozen)
        assert any(v>0 for n,v in changes.items() if 'mlp' in n)
        if key[0]!='head_only':assert all(any(v>0 for n,v in changes.items() if f'layers.{i}.' in n) for i in [4,5])
        diag=dict(arm=key[0],seed=key[1],trainable_parameters=sum(p.numel() for p in net.parameters() if p.requires_grad),
            frozen_parameter_max_change=max(changes[n] for n in frozen),first_gradients=grad[key],updates={n:v for n,v in changes.items() if n not in frozen})
        (OUT/f'{key[0]}_{key[1]}_diagnostics.json').write_text(json.dumps(diag,indent=2))
        torch.save(dict(state_dict=net.state_dict(),arm=key[0],seed=key[1]),OUT/f'{key[0]}_{key[1]}.pt')
    evaluate(arms,models)

def evaluate(arms,models=None):
    if models is None:
        models={}
        for a in arms:
            for s in CONF['seeds']:
                net=NextRanker(a,s);net.load_state_dict(torch.load(OUT/f'{a}_{s}.pt',weights_only=True)['state_dict']);models[a,s]=net
    manifest=pd.read_csv(OUT/'manifest.csv');records=[]
    with torch.no_grad():
        for condition in CONF['evaluation']:
            frame=manifest[(manifest.split=='dev')&(manifest.condition==condition)]
            for f in frame.file:
                row=torch.load(CACHE/f,map_location='cpu',weights_only=False)
                assert row['path'] not in set(pk.ids[pk.test])
                common={k:row[k] for k in ['path','group','draw','condition']}
                for (arm,seed),net in models.items():
                    score=net(row).numpy();assert np.isfinite(score).all()
                    hits,recall=c.evaluate_scores(row,score)
                    records.append(dict(**common,arm=arm,seed=seed,hits=hits,hidden=row['den'],recall=recall))
            print('evaluated',condition,len(frame),'queries for',list(arms),flush=True)
    all_results=pd.DataFrame(records)
    for arm in arms:all_results[all_results.arm==arm].to_csv(OUT/f'{arm}_predictions.csv',index=False)
    if 'partial' in arms:
        prior=pd.read_csv(ROOT/'prior_results/predictions.csv');prior=prior[prior['mode']=='merged']
        new=all_results[all_results.arm=='partial']
        match=new.merge(prior,on=['path','group','draw','condition','seed'],suffixes=('_new','_old'),validate='one_to_one')
        assert len(match)==3618
        mismatches=int((match.hits_new!=match.hits_old).sum())
        err=float(np.max(np.abs(match.recall_new-match.recall_old)))
        (OUT/'reproduction_check.json').write_text(json.dumps(dict(matched_predictions=len(match),hit_mismatches=mismatches,max_recall_error=err),indent=2))
        if mismatches:
            # See the explicit reproduction_amendment.json. Never silently
            # call approximate retraining an exact archived reproduction.
            from validate_reproduction import validate
            validate()

def checks():
    model=c.load_model();u=int(sorted(pk.train)[0])
    row,g,m,proteins=prepare_row(model,'train',u,20,'hard')
    base=NextRanker('partial',11);head=NextRanker('head_only',11)
    records={}
    for arm in ('head_only','static_gate','message_gate'):
        net=NextRanker(arm,11);error=float((net(row)-base(row)).abs().max().detach())
        assert error<2e-6;records[arm+'_initial_error']=error
    for fam in ('no_ppi','no_functions'):
        fg=old.graph(proteins,row['active'],m,fam);rg=random_deletion(g,fam,row['path'],20)
        assert rg.num_edges==fg.num_edges;records[fam+'_removed']=g.num_edges-rg.num_edges
    # Test multiple graph sizes and both edge families, including zero PPI cases.
    for u in sorted(pk.train)[::75]:
        r,gg,mm,pp=prepare_row(model,'train',int(u),21,'hard')
        for fam in ('no_ppi','no_functions'):
            ff=old.graph(pp,r['active'],mm,fam);rr=random_deletion(gg,fam,r['path'],21)
            assert ff.num_edges==rr.num_edges
    # Non-neutral gates must propagate gradients into gate and trainable GNN.
    net=NextRanker('message_gate',11)
    with torch.no_grad():
        for gate in net.message_gates:nn.init.normal_(gate[-1].weight,0,.01)
    loss=c.loss_fn(net(row),row);loss.backward()
    assert all(gate[0].weight.grad.norm()>0 for gate in net.message_gates)
    assert net.model.entity_model.layers[4].linear.weight.grad.norm()>0
    records.update(reserved_queries=0,random_graphs_checked=22,gate_gradient_check=True)
    (OUT/'next_checks.json').write_text(json.dumps(records,indent=2));print(records)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['checks','prepare','train','evaluate'])
    p.add_argument('--workers',type=int,default=4);p.add_argument('--arms',default=','.join(ARMS));a=p.parse_args()
    arms=a.arms.split(',');assert set(arms)<=set(ARMS)
    if a.command=='checks':checks()
    elif a.command=='prepare':prepare(a.workers)
    elif a.command=='train':train(arms)
    else:evaluate(arms)
