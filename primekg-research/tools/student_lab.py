"""Hands-on MOTIF exercises using real PrimeKG data and train/dev pathways only.

inspect-data: describe the existing reduced graph and fixed split.
demo: compare unchanged pretrained MOTIF and two saved adapted checkpoints.
smoke-train: exercise a few optimizer updates; NOT a scientific comparison.

All new outputs go into a NEW runs directory. Archived results are not changed.
The full preparation cache is not required. The project GNN environment and
pinned upstream code/checkpoint must already be installed for these commands.
"""
from pathlib import Path
import argparse, csv, hashlib, json, platform, sys, time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'motif_stage3'))

def fresh_output(path):
    path=path.resolve()
    if path.exists():raise SystemExit(f'Choose a NEW output directory: {path}')
    path.mkdir(parents=True)
    return path

def write_csv(path,rows):
    if not rows:return
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def inspect(n):
    import numpy as np
    pk=n.pk
    z=np.load(ROOT/'motif_stage3/data/pilot/edges.npz')
    result=dict(source='Reduced real PrimeKG; recorded membership recovery',
        source_pairs={name:int(len(z[name])) for name in z.files},
        candidate_proteins=int(len(pk.cand)),eligible_pathways=int(len(pk.ids)),
        training_pathways=int(len(pk.train)),development_pathways=int(len(pk.valid)),
        reserved_pathways=int(len(pk.test)),reserved_scored=0,
        groups_disjoint=bool(set(pk.groups[pk.train]).isdisjoint(pk.groups[pk.valid]) and
                             set(pk.groups[pk.test]).isdisjoint(set(pk.groups[pk.train])|set(pk.groups[pk.valid]))))
    print(json.dumps(result,indent=2))
    return result

def demo(n,output):
    import numpy as np, pandas as pd, torch
    pk=n.pk;u=int(pk.valid[0]);model=n.c.load_model()
    row,_,_,_=n.prepare_row(model,'dev',u,110,'hard')
    labels=pd.read_csv(ROOT/'motif_stage3/node_labels.csv').set_index('primekg_index')
    summaries=[];records=[]
    with torch.no_grad():
        for name in ('pretrained','head_only','partial'):
            if name=='pretrained':scores=model.entity_model.mlp(row['head_features']).squeeze(-1)
            else:
                p=ROOT/f'motif_stage3/results/{name}_11.pt'
                if not p.exists():raise SystemExit('Restore the companion checkpoint archive first.')
                net=n.NextRanker(name,11)
                net.load_state_dict(torch.load(p,map_location='cpu',weights_only=True)['state_dict'])
                net.eval();scores=net(row)
            scores=scores.numpy();hits,recall=n.c.evaluate_scores(row,scores)
            summaries.append(dict(method=name,hits=int(hits),hidden=int(row['den']),recall=float(recall)))
            eligible=np.flatnonzero(row['visible'])
            ranked=eligible[np.lexsort((pk.tie[row['pool'][eligible]],-scores[eligible]))][:20]
            for rank,j in enumerate(ranked,1):
                idx=int(pk.cand[row['pool'][j]])
                records.append(dict(method=name,rank=rank,protein=labels.loc[idx,'name'],
                    primekg_index=idx,score=float(scores[j]),recorded_hidden_member=bool(row['target'][j])))
    write_csv(output/'top20.csv',records)
    result=dict(purpose='One prespecified teaching example, not an estimate of general performance.',
        pathway=labels.loc[pk.ids[u],'name'],path=int(pk.ids[u]),selection='First fixed development pathway; draw110; seed11',
        starting_proteins=[labels.loc[pk.cand[x],'name'] for x in row['clues']],
        retrieved_pool=int(len(row['pool'])),hidden=int(row['den']),results=summaries,reserved_scored=0)
    (output/'demo.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

def smoke(n,args,output):
    import numpy as np, torch
    torch.set_num_threads(1)
    net=n.NextRanker(args.arm,args.seed)
    before={name:p.detach().clone() for name,p in net.named_parameters()}
    trainable=[p for p in net.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(trainable,lr=args.lr,weight_decay=1e-4)
    prefix=n.c.load_model();rows=[];log=[]
    order=np.random.default_rng(args.seed).permutation(sorted(n.pk.train))
    start=time.monotonic()
    for u in order:
        row,_,_,_=n.prepare_row(prefix,'train',int(u),20,'hard')
        if not row['target'].any():continue
        rows.append(row)
        if len(rows)>=args.steps:break
    if len(rows)!=args.steps:raise SystemExit('Insufficient usable training questions.')
    for i,row in enumerate(rows,1):
        net.train();opt.zero_grad();loss=n.c.loss_fn(net(row),row)
        if loss is None or not torch.isfinite(loss):raise RuntimeError('Invalid training loss')
        loss.backward()
        grad=float(torch.nn.utils.clip_grad_norm_(trainable,1.))
        opt.step()
        log.append(dict(update=i,training_pathway=row['path'],loss=float(loss.detach()),gradient_norm=grad))
    changed={name:float((p.detach()-before[name]).abs().max()) for name,p in net.named_parameters()}
    frozen=[name for name,p in net.named_parameters() if not p.requires_grad]
    assert all(changed[name]==0 for name in frozen),'Frozen parameter changed'
    assert any(changed[name]>0 for name,p in net.named_parameters() if p.requires_grad),'No learned parameter changed'
    assert all(np.isfinite(r['gradient_norm']) and r['gradient_norm']>0 for r in log)
    write_csv(output/'training_log.csv',log)
    result=dict(purpose='Software/training exercise ONLY. No held-out performance claim.',
        arm=args.arm,seed=args.seed,updates=len(log),learning_rate=args.lr,
        trainable_parameters=sum(p.numel() for p in trainable),
        frozen_max_change=max(changed[name] for name in frozen),
        changed_parameter_tensors=sum(x>0 for x in changed.values()),
        training_queries=len(rows),development_scored=0,reserved_scored=0,
        seconds=time.monotonic()-start,torch=torch.__version__,python=platform.python_version())
    torch.save(dict(state_dict=net.state_dict(),exercise=result),output/'exercise_only.pt')
    (output/'training_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['inspect-data','demo','smoke-train'])
    parser.add_argument('--output',type=Path)
    parser.add_argument('--steps',type=int,default=12)
    parser.add_argument('--arm',choices=['partial','head_only'],default='partial')
    parser.add_argument('--seed',type=int,default=11)
    parser.add_argument('--lr',type=float,default=1e-4)
    args=parser.parse_args()
    if not 1<=args.steps<=746:parser.error('--steps must be between 1 and 746')
    if args.lr<=0:parser.error('--lr must be positive')
    if args.command!='inspect-data' and args.output is None:parser.error('--output is required')
    import next_stage as n
    if args.command=='inspect-data':inspect(n);return
    output=fresh_output(args.output)
    if args.command=='demo':demo(n,output)
    else:smoke(n,args,output)

if __name__=='__main__':main()
