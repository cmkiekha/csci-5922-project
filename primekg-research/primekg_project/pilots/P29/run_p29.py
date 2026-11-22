"""Fit/evaluate P29 on exported strict-fold files; no development/reserved support.

Commands: timing (20 training queries, no optimizer step); fit (all four added
arms plus baseline); analyze (pooled outer results). Software tests must pass
first. Full fits require a complete export and a real-query timing report.
"""
from pathlib import Path
import argparse, gzip, hashlib, json, time
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from evidence_graph import build_graph,descriptors,validate_paths,evidence_hash
from models import pack,make_model,n_parameters

ARMS=('summary','shared','unrolled','scrambled')
SEEDS=(11,17,31)

def validate_manifest(m):
    if m['policy']!='strict-v1' or m['outer'] not in range(5): raise ValueError('Wrong evidence policy')
    train={e['group'] for e in m['files']['train']}
    evaluated={e['group'] for s in ('hard','clean') for e in m['files'][s]}
    if train & evaluated: raise ValueError('Training and evaluation overlap groups intersect')
    for kind in ('train','hard','clean'):
        files=[e['file'] for e in m['files'][kind]]
        if not files or len(files)!=len(set(files)): raise ValueError('Missing or duplicate query files')

def load_query(root,entry,manifest):
    p=root/entry['file']
    if hashlib.sha256(p.read_bytes()).hexdigest()!=entry['sha256']: raise ValueError('Cache checksum mismatch')
    with gzip.open(p,'rt') as f: q=json.load(f)
    if q['protocol_hash']!=manifest['protocol_hash'] or q['source_commit']!=manifest['source_commit'] or q['policy']!='strict-v1':
        raise ValueError('Cache provenance mismatch')
    if manifest['outer'] not in q['held'] or q['fold'] not in q['held']: raise ValueError('Held-out folds missing')
    if (q['split']=='train')==(q['fold']==manifest['outer']): raise ValueError('Wrong evaluation fold')
    for b in q['bundles']:
        validate_paths(q['clues'],b['candidate'],b['paths'],q['forbidden_memberships'])
        if b['hash']!=evidence_hash(q['clues'],b['candidate'],b['paths']): raise ValueError('Evidence hash mismatch')
    n=len(q['candidate_ids'])
    if n!=len(set(q['candidate_ids'])) or [b['candidate'] for b in q['bundles']]!=q['candidate_ids']:
        raise ValueError('Candidate alignment mismatch')
    if len(q['labels'])!=n or len(q['tie'])!=n or q['hidden']<sum(q['labels']): raise ValueError('Label/denominator alignment mismatch')
    return q

def prepare(q,k,arm,mu=None,sd=None):
    own=np.array([descriptors(q['clues'],b['paths']) for b in q['bundles']])
    donor=np.asarray(q['donors']) if arm=='scrambled' else np.arange(len(own))
    if arm=='scrambled' and (np.any(donor==np.arange(len(own))) or len(set(donor))!=len(own)):
        raise ValueError('Scrambling is not a derangement')
    x=np.column_stack([np.asarray(q['base_features'][k]),own[donor]])
    if mu is not None: x=(x-mu)/sd
    b=None
    if arm!='summary':
        b=pack([build_graph(q['clues'],q['bundles'][j]['candidate'],q['bundles'][j]['paths'],arm=='unrolled') for j in donor])
    score=np.asarray(q['baseline_scores'][k],dtype=np.float64)
    ref=(score-score.mean())/max(float(score.std()),1e-8)
    return b,torch.tensor(x,dtype=torch.float32),ref

def train_scaling(root,manifest,k):
    total=squares=None; n=0
    for e in manifest['files']['train']:
        q=load_query(root,e,manifest)
        x=np.column_stack([q['base_features'][k],[descriptors(q['clues'],b['paths']) for b in q['bundles']]]).astype(float)
        if total is None: total=np.zeros(x.shape[1]); squares=total.copy()
        total+=x.sum(0); squares+=(x*x).sum(0); n+=len(x)
    if not n: raise ValueError('No training candidates')
    mu=total/n; sd=np.sqrt(np.maximum(squares/n-mu*mu,0))+1e-6
    return mu,sd

def pair_loss(score,y):
    return F.softplus(score[~y][None,:]-score[y][:,None]).mean()

def ordered(score,tie): return np.lexsort((np.asarray(tie),-np.asarray(score,dtype=float)))

def evaluate(model,root,manifest,k,arm,mu,sd,out):
    rows=[]; model.eval() if model is not None else None
    for kind in ('hard','clean'):
        for entry in manifest['files'][kind]:
            q=load_query(root,entry,manifest)
            if model is None:
                raw=np.asarray(q['baseline_scores'][k],dtype=float); score=(raw-raw.mean())/max(raw.std(),1e-8)
            else:
                b,x,ref=prepare(q,k,arm,mu,sd)
                with torch.no_grad(): delta=model(b,x).numpy()
                score=ref+delta.astype(float)
            y=np.asarray(q['labels'],dtype=bool); hit=int(y[ordered(score,q['tie'])[:20]].sum())
            if q['hidden']<=0 or hit>q['hidden']: raise ValueError('Invalid recall denominator')
            name=f"{arm}_{kind}_fold{manifest['outer']}_seed{SEEDS[k]}_{q['path']}_{q['draw']}.npz"
            np.savez_compressed(out/'scores'/name,scores=score,tie=q['tie'],labels=y,hidden=q['hidden'],candidate_ids=q['candidate_ids'])
            rows.append(dict(arm=arm,input=kind,fold=manifest['outer'],seed=SEEDS[k],path=q['path'],group=q['group'],draw=q['draw'],hits=hit,hidden=q['hidden'],recall=hit/q['hidden'],score_file=f'scores/{name}'))
    return rows

def timing(root,manifest,out):
    durations=[]; max_nodes=max_edges=0; torch.set_num_threads(1)
    model=make_model('shared',11)
    for e in manifest['files']['train'][:20]:
        start=time.perf_counter(); q=load_query(root,e,manifest); b,x,ref=prepare(q,0,'shared')
        y=torch.tensor(q['labels'],dtype=torch.bool)
        score=torch.tensor(ref,dtype=torch.float32)+model(b,x)
        if y.any() and (~y).any(): pair_loss(score,y).backward(); model.zero_grad(set_to_none=True)
        durations.append(time.perf_counter()-start); max_nodes=max(max_nodes,len(b['x'])); max_edges=max(max_edges,len(b['src']))
    result=dict(real_queries=len(durations),mean_seconds=float(np.mean(durations)),max_nodes=max_nodes,max_directed_edges=max_edges,
                weights_updated=False,accuracy_measured=False,protocol_hash=manifest['protocol_hash'],
                note='Timings include loading, validation, graph construction, forward and backward. No optimizer step. CPU timing is a feasibility estimate, not a full runtime promise.')
    (out/'timing.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))

def fit(root,manifest,out,smoke=False):
    here=Path(__file__).resolve().parent
    if (out/'query_scores.csv').exists(): raise ValueError('Use a new results directory; existing results are preserved')
    gates=json.loads((here/'results'/'software_checks.json').read_text())
    if not gates['passed']: raise ValueError('Software checks have not passed')
    for name,digest in gates['source_hashes'].items():
        if hashlib.sha256((here/name).read_bytes()).hexdigest()!=digest: raise ValueError('Code changed after software checks')
    if not smoke:
        if not manifest['complete']: raise ValueError('Use a full export; this one is feasibility-only')
        t=json.loads((out/'timing.json').read_text())
        if t['real_queries']<20 or t['protocol_hash']!=manifest['protocol_hash']: raise ValueError('20-query timing gate missing')
    torch.set_num_threads(1); rows=[]; fits=[]
    (out/'scores').mkdir(exist_ok=True); (out/'checkpoints').mkdir(exist_ok=True)
    for k,seed in enumerate(SEEDS[:1] if smoke else SEEDS):
        mu,sd=train_scaling(root,manifest,k)
        rows+=evaluate(None,root,manifest,k,'baseline',mu,sd,out)
        for arm in ARMS:
            start=time.perf_counter(); model=make_model(arm,seed); opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0001)
            rng=np.random.default_rng(seed); losses=[]; skipped=0; used=0
            for epoch in range(1 if smoke else 15):
                model.train(); pending=0; opt.zero_grad(set_to_none=True)
                entries=manifest['files']['train'][:4] if smoke else manifest['files']['train']
                for ii in rng.permutation(len(entries)):
                    q=load_query(root,entries[int(ii)],manifest); y=torch.tensor(q['labels'],dtype=torch.bool)
                    if not y.any() or not (~y).any(): skipped+=1; continue
                    b,x,ref=prepare(q,k,arm,mu,sd)
                    loss=pair_loss(torch.tensor(ref,dtype=torch.float32)+model(b,x),y)
                    if not torch.isfinite(loss): raise FloatingPointError('Nonfinite loss')
                    (loss/16).backward(); pending+=1; used+=1; losses.append(float(loss.detach()))
                    if pending==16: opt.step(); opt.zero_grad(set_to_none=True); pending=0
                if pending:
                    for p in model.parameters():
                        if p.grad is not None: p.grad.mul_(16/pending)
                    opt.step(); opt.zero_grad(set_to_none=True)
            torch.save(dict(state=model.state_dict(),mu=mu,sd=sd,arm=arm,seed=seed,manifest=manifest,
                            protocol_hash=manifest['protocol_hash'],smoke=smoke),out/'checkpoints'/f'{arm}_{seed}.pt')
            rows+=evaluate(model,root,manifest,k,arm,mu,sd,out)
            fits.append(dict(arm=arm,seed=seed,parameters=n_parameters(model),seconds=time.perf_counter()-start,used_queries=used,skipped_queries=skipped,mean_training_loss=float(np.mean(losses))))
            pd.DataFrame(rows).to_csv(out/'query_scores.csv',index=False)
            (out/'fits.json').write_text(json.dumps(dict(smoke=smoke,source_commit=manifest['source_commit'],protocol_hash=manifest['protocol_hash'],fits=fits),indent=2))
            print(arm,seed,'completed',round(fits[-1]['seconds'],1),'seconds',flush=True)

def interval(values,groups):
    groups=np.asarray(groups); values=np.asarray(values,float)
    _,inv=np.unique(groups,return_inverse=True); sums=np.bincount(inv,weights=values); counts=np.bincount(inv)
    picks=np.random.default_rng(2929).integers(0,len(sums),size=(5000,len(sums)))
    draws=sums[picks].sum(1)/counts[picks].sum(1)
    return dict(difference=float(values.mean()),low=float(np.quantile(draws,.025)),high=float(np.quantile(draws,.975)))

def analyze(files,out):
    # Require complete five-fold, three-seed data. Never turn smoke output into a result.
    identities=set()
    for file in files:
        info=json.loads((file.parent/'fits.json').read_text())
        if info['smoke']: raise ValueError('Smoke output is not scientific evidence')
        identities.add((info['source_commit'],info['protocol_hash']))
    if len(identities)!=1: raise ValueError('Cannot pool different protocols or source snapshots')
    d=pd.concat([pd.read_csv(f) for f in files],ignore_index=True)
    keys=['input','fold','seed','path','group','draw']
    if d.duplicated(['arm']+keys).any(): raise ValueError('Duplicate evaluation rows')
    if set(d.fold)!=set(range(5)) or set(d.seed)!=set(SEEDS): raise ValueError('All five folds and three seeds are required')
    p=d.pivot(index=keys,columns='arm',values='recall')
    if set(p.columns)!={'baseline',*ARMS} or p.isna().any().any(): raise ValueError('Unmatched arm rows')
    contrasts=[]
    for kind in ('hard','clean'):
        s=p.xs(kind,level='input')
        for other in ('baseline','summary','unrolled','scrambled'):
            v=(s.shared-s[other]).groupby(level=['path','group']).mean()
            r=dict(input=kind,left='shared',right=other,**interval(v.values,v.index.get_level_values('group')))
            r['by_seed']={int(seed):float((s.shared-s[other]).xs(seed,level='seed').groupby(level='path').mean().mean()) for seed in SEEDS}
            contrasts.append(r)
    get=lambda k,o: next(r for r in contrasts if r['input']==k and r['right']==o)
    primary=get('hard','baseline')['low']>0; clean=get('clean','baseline')['low']>-.005
    controls=all(get('hard',o)['low']>0 for o in ('summary','unrolled','scrambled'))
    verdict=('screen passed with architecture controls' if primary and clean and controls else
             'predictive screen passed; structural attribution unresolved' if primary and clean else
             'screen not passed; inspect estimate and uncertainty, do not claim equivalence')
    (out/'contrasts.json').write_text(json.dumps(contrasts,indent=2))
    (out/'decision.json').write_text(json.dumps(dict(primary=primary,clean=clean,controls=controls,verdict=verdict,confirmation=False),indent=2))
    print(verdict)

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('command',choices=['timing','fit','analyze'])
    ap.add_argument('--data',type=Path); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--smoke',action='store_true')
    ap.add_argument('--scores',type=Path,nargs='*'); args=ap.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    if args.command=='analyze': analyze(args.scores,args.out); return
    if args.data is None: ap.error('--data is required')
    m=json.loads((args.data/'manifest.json').read_text())
    validate_manifest(m)
    expected=hashlib.sha256((Path(__file__).parent/'EXPERIMENT_PLAN.md').read_bytes()).hexdigest()
    if m['protocol_hash']!=expected: raise ValueError('Protocol changed; regenerate export')
    if args.command=='timing': timing(args.data,m,args.out)
    else: fit(args.data,m,args.out,args.smoke)

if __name__=='__main__': main()
