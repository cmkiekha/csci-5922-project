"""First JEPA-inspired candidate-feature consistency experiment, not Graph-JEPA reproduction.

Usage: python run_p22.py --base /path/to/P18_P20_bundle
Requires its prepared next_cache. All teacher inputs obey the same group mask.
The auxiliary loss never uses membership labels to choose teacher targets.
"""
from pathlib import Path
import argparse, copy, hashlib, json, sys, time
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=P.parents[2]/'motif_stage3');a=p.parse_args()
BASE=a.base.resolve();sys.path.insert(0,str(BASE))
import next_stage as n
import motif_core as c
import numpy as np
import pandas as pd
import torch
from torch import nn
CONF=json.loads((P/'protocol.json').read_text());OUT=P/'results';OUT.mkdir(exist_ok=True)

def latent(model,row):
    """64 entity numbers per candidate; omit the shared relation-query vector."""
    return c.suffix(model,row['views'][0],len(row['pool']))[:,:64]

def feature_diagnostics(x):
    z=nn.functional.normalize(x.detach(),dim=-1)
    center=z-z.mean(0,keepdim=True)
    sv=torch.linalg.svdvals(center);var=sv.square();mass=var/var.sum().clamp_min(1e-12)
    effective=torch.exp(-(mass*torch.log(mass.clamp_min(1e-12))).sum())
    cosine=(z.sum(0).square().sum()-len(z))/(len(z)*(len(z)-1)) if len(z)>1 else torch.tensor(1.)
    return dict(normalized_std=float(z.std(0,unbiased=False).mean()),effective_rank=float(effective),
                mean_pair_cosine=float(cosine))

def derangement(count,path,draw):
    rng=np.random.default_rng([2222,int(path),int(draw)])
    order=rng.permutation(count);mapping=np.empty(count,dtype=int)
    mapping[order]=np.roll(order,1)
    assert count>1 and (mapping!=np.arange(count)).all()
    return torch.tensor(mapping)

def main():
    torch.set_num_threads(1);manifest=pd.read_csv(BASE/'results/manifest.csv')
    models={};teachers={};predictors={};optimizers={};rngs={};logs=[];initial={};checks=[]
    input_files=[BASE/'next_protocol.json',BASE/'motif_core.py',BASE/'next_stage.py',BASE/'data/pilot/edges.npz',BASE/'upstream/ckpts/motif_3g.pth']
    (OUT/'input_manifest.json').write_text(json.dumps({str(x.relative_to(BASE)):hashlib.sha256(x.read_bytes()).hexdigest() for x in input_files},indent=2))
    for arm in CONF['arms']:
        for seed in CONF['seeds']:
            key=arm,seed
            model=n.NextRanker('family_drop',seed);models[key]=model
            teacher=copy.deepcopy(model.model);teacher.requires_grad_(False);teachers[key]=teacher.eval()
            torch.manual_seed(seed+2200)
            predictor=nn.Sequential(nn.Linear(64,64),nn.ReLU(),nn.Linear(64,64));predictors[key]=predictor
            params=[x for x in model.parameters() if x.requires_grad]+list(predictor.parameters())
            optimizers[key]=torch.optim.AdamW(params,lr=1e-4,weight_decay=1e-4);rngs[key]=np.random.default_rng(seed)
            initial[key]={name:x.detach().clone() for name,x in model.named_parameters()}
    for epoch,draw in enumerate(CONF['training_draws'],1):
        frame=manifest[(manifest.split=='train')&(manifest.draw==draw)]
        full=[torch.load(n.CACHE/f,weights_only=False) for f in frame.file]
        masked=[full[i] if pd.isna(f) else torch.load(n.CACHE/f,weights_only=False) for i,f in enumerate(frame.family_drop_file)]
        assert len(full)==746
        for key,net in models.items():
            start=time.monotonic();rank_losses=[];aux_losses=[];grad_check=False
            predictor=predictors[key];teacher=teachers[key];optimizer=optimizers[key]
            for j in rngs[key].permutation(len(full)):
                row=masked[j];parent=full[j]
                if not row['target'].any():continue
                assert row['path']==parent['path'] and np.array_equal(row['pool'],parent['pool'])
                assert row['masked_rows']==parent['masked_rows']
                optimizer.zero_grad();features=c.suffix(net.model,row['views'][0],len(row['pool']))
                scores=net.model.entity_model.mlp(features).squeeze(-1);ranking=c.loss_fn(scores,row)
                if ranking is None:continue
                loss=ranking
                if row.get('training_condition','intact')!='intact':
                    with torch.no_grad():target=nn.functional.normalize(latent(teacher,parent),dim=-1)
                    if key[0]=='latent_shuffled':target=target[derangement(len(target),row['path'],draw)]
                    predicted=nn.functional.normalize(predictor(features[:,:64]),dim=-1)
                    mask=torch.tensor(row['visible'])
                    aux=(1-(predicted[mask]*target[mask]).sum(-1)).mean()
                    # Do not append a zero-weight auxiliary branch to the
                    # baseline's autograd graph: even zero gradients can alter
                    # floating-point accumulation order over many updates.
                    if key[0]!='rank_only':loss=loss+.1*aux
                    aux_losses.append(float(aux.detach()))
                assert torch.isfinite(loss);loss.backward()
                if not grad_check and row.get('training_condition','intact')!='intact':
                    gnn_grad=float(net.model.entity_model.layers[4].linear.weight.grad.norm())
                    pred_grad=0. if predictor[0].weight.grad is None else float(predictor[0].weight.grad.norm())
                    assert gnn_grad>0
                    assert pred_grad>0 if key[0]!='rank_only' else pred_grad==0
                    checks.append(dict(arm=key[0],seed=key[1],epoch=epoch,gnn_gradient=gnn_grad,predictor_gradient=pred_grad,teacher_has_gradient=any(x.grad is not None for x in teacher.parameters())))
                    assert not checks[-1]['teacher_has_gradient'];grad_check=True
                torch.nn.utils.clip_grad_norm_([x for x in net.parameters() if x.requires_grad]+list(predictor.parameters()),1.)
                optimizer.step()
                with torch.no_grad():
                    for t,s in zip(teacher.parameters(),net.model.parameters()):
                        if s.requires_grad:t.mul_(.99).add_(s,alpha=.01)
                rank_losses.append(float(ranking.detach()))
            rec=dict(arm=key[0],seed=key[1],epoch=epoch,updates=len(rank_losses),ranking_loss=float(np.mean(rank_losses)),auxiliary_loss=float(np.mean(aux_losses)),seconds=time.monotonic()-start)
            logs.append(rec);print(rec,flush=True)
        pd.DataFrame(logs).to_csv(OUT/'training.csv',index=False)
    # Store weights and demonstrate that every intended GNN layer changed.
    updates=[]
    for key,net in models.items():
        changes={name:float((x.detach()-initial[key][name]).norm()) for name,x in net.named_parameters()}
        assert all(changes[name]==0 for name,x in net.named_parameters() if not x.requires_grad)
        for k in [4,5]:assert any(v>0 for name,v in changes.items() if f'layers.{k}.' in name)
        torch.save(dict(state_dict=net.state_dict(),predictor=predictors[key].state_dict(),teacher=teachers[key].state_dict(),arm=key[0],seed=key[1]),OUT/f'{key[0]}_{key[1]}.pt')
        updates.append(dict(arm=key[0],seed=key[1],gnn_trainable=sum(x.numel() for x in net.parameters() if x.requires_grad),aux_parameters=sum(x.numel() for x in predictors[key].parameters()),parameter_changes=changes))
    rows=[];diags=[]
    with torch.no_grad():
        for i,f in enumerate(manifest.loc[manifest.split=='dev','file']):
            row=torch.load(n.CACHE/f,weights_only=False)
            assert row['path'] not in set(c.pk.ids[c.pk.test])
            for key,net in models.items():
                score=net(row).numpy();hits,recall=c.evaluate_scores(row,score)
                rows.append(dict(arm=key[0],seed=key[1],**{k:row[k] for k in ['path','group','draw','condition']},hits=hits,hidden=row['den'],recall=recall))
                if row['condition']=='hard' and row['draw']==110:
                    h=latent(net.model,row);target=latent(teachers[key],row)
                    for kind,v in [('student',h),('teacher',target),('prediction',predictors[key](h))]:
                        diags.append(dict(arm=key[0],seed=key[1],path=row['path'],representation=kind,**feature_diagnostics(v)))
    df=pd.DataFrame(rows);df.to_csv(OUT/'predictions.csv',index=False)
    pd.DataFrame(diags).to_csv(OUT/'representation_diagnostics.csv',index=False)
    # The rank-only fit must reproduce the saved family-drop reference exactly.
    replay=[]
    saved=pd.read_csv(BASE/'results/family_drop_predictions.csv')
    joined=df[df.arm=='rank_only'].merge(saved,on=['seed','path','group','draw','condition'],suffixes=('_new','_old'),validate='one_to_one')
    mismatches=int((joined.hits_new!=joined.hits_old).sum());assert len(joined)==3618 and mismatches==0
    (OUT/'checks.json').write_text(json.dumps(dict(fits=9,prediction_rows=len(df),unique_evaluation_queries=1206,
       reserved_predictions=0,rank_only_replay_rows=len(joined),rank_only_hit_mismatches=mismatches,gradient_checks=checks,updates=updates),indent=2))
    print('P22 complete',len(df),'prediction rows; reference mismatches',mismatches,flush=True)

if __name__=='__main__':main()
