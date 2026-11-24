"""Software tests only. Artificial graphs are not PrimeKG pilot results."""
from pathlib import Path
import copy,json,time,hashlib
import numpy as np
import torch
from evidence_graph import *
from models import *
from run_p29 import pair_loss,ordered,prepare,validate_manifest

def fixture(candidate=9):
    clues=[0,1,2,3,4]
    paths=[dict(source=0,type=1,weight=.2,records=[[0,0,7],[0,7,candidate]]),
           dict(source=1,type=1,weight=.3,records=[[0,1,7],[0,7,candidate]]),
           dict(source=2,type=2,weight=.1,records=[[1,2,5],[1,candidate,5]]),
           dict(source=3,type=4,weight=.15,records=[[0,3,8],[1,8,5],[1,candidate,5]]),
           dict(source=4,type=3,weight=.25,records=[[2,6,4],[2,6,candidate]])]
    return clues,paths

def main():
    torch.set_num_threads(1); torch.manual_seed(29); start=time.perf_counter(); checks={}
    clues,paths=fixture(); validate_paths(clues,9,paths)
    checks['canonical_reciprocal_records']=canonical([0,7,0])==canonical([0,0,7])
    bad=copy.deepcopy(paths); bad[0]['records']=bad[0]['records'][:1]
    try: validate_paths(clues,9,bad); checks['incomplete_path_rejected']=False
    except ValueError: checks['incomplete_path_rejected']=True
    try: validate_paths(clues,9,paths,[6]); checks['forbidden_membership_rejected']=False
    except ValueError: checks['forbidden_membership_rejected']=True
    g=build_graph(clues,9,paths); u=build_graph(clues,9,paths,True)
    checks['unrolled_has_more_nodes']=len(u['x'])>len(g['x'])
    original={key[:-1]:v for key,v in zip(g['keys'],g['x'])}
    checks['copied_nodes_keep_same_attributes']=all(np.array_equal(original[key[:-1]],v) for key,v in zip(u['keys'],u['x']))
    checks['path_sampling_order_invariant']=retain_paths(paths[::-1])==retain_paths(paths)
    checks['descriptor_clue_order_invariant']=bool(np.array_equal(descriptors(clues,paths),descriptors(clues[::-1],paths)))
    model=EvidenceGNN().double(); b=pack([g,u]); x=torch.randn(2,36,dtype=torch.double)
    checks['zero_initial_residual']=bool(torch.equal(model(b,x),torch.zeros(2,dtype=torch.double)))
    with torch.no_grad(): model.head[-1].weight.normal_(0,.1)
    s1=model(b,x); s2=model(b,x,reference=True)
    diff=float((s1-s2).abs().max().detach()); checks['edge_loop_score_agreement']=diff<1e-9
    ga=torch.autograd.grad(s1.square().sum(),tuple(model.parameters()),allow_unused=True)
    gb=torch.autograd.grad(s2.square().sum(),tuple(model.parameters()),allow_unused=True)
    gd=max(float((a-bb).abs().max()) for a,bb in zip(ga,gb) if a is not None and bb is not None)
    checks['edge_loop_gradient_agreement']=gd<1e-8
    rev=pack([build_graph(clues[::-1],9,paths)])
    checks['clue_order_invariant']=bool(torch.allclose(model(pack([g]),x[:1]),model(rev,x[:1]),atol=1e-9,rtol=0))
    rng=np.random.default_rng(29); perm=rng.permutation(len(g['x'])); inv=np.argsort(perm)
    gp=dict(g,x=g['x'][perm],src=inv[g['src']],dst=inv[g['dst']],clues=inv[g['clues']],target=int(inv[g['target']]),facts=inv[g['facts']])
    checks['node_renumbering_invariant']=bool(torch.allclose(model(pack([g]),x[:1]),model(pack([gp]),x[:1]),atol=1e-9,rtol=0))
    checks['sharing_changes_representation']=float((model.encode(pack([g]))-model.encode(pack([u]))).abs().max().detach())>1e-6
    empty=build_graph(clues,9,[])
    checks['empty_evidence_retained']=bool(torch.isfinite(model(pack([empty]),x[:1])).all())
    n=n_parameters(EvidenceGNN()); ns=n_parameters(SummaryMLP(matched_summary_width()))
    checks['capacity_within_ten_percent']=abs(n-ns)/n<.1
    # A short artificial optimization check: all added encoder parameters train.
    train=EvidenceGNN(); opt=torch.optim.AdamW(train.parameters(),lr=.005)
    batch=pack([g,empty]); xx=torch.zeros(2,36); y=torch.tensor([True,False]); losses=[]; encoder_grad=0.
    for step in range(30):
        opt.zero_grad(); score=train(batch,xx); loss=pair_loss(score,y); loss.backward()
        if step>0: encoder_grad=max(encoder_grad,float(train.input.weight.grad.abs().max()))
        opt.step(); losses.append(float(loss.detach()))
    checks['encoder_receives_gradient']=encoder_grad>1e-8
    checks['artificial_training_loss_decreases']=losses[-1]<losses[0]*.5
    score=np.array([.2,.3,.3,.8],dtype=float); tie=np.array([1,3,2,0])
    z=(score-score.mean())/score.std()
    checks['baseline_affine_ranking_unchanged']=bool(np.array_equal(ordered(score,tie),ordered(z,tie)))
    b2=dict(candidate=10,paths=fixture(10)[1]); b1=dict(candidate=9,paths=paths)
    q=dict(clues=clues,bundles=[b1,b2],donors=[0,1],base_features=[np.zeros((2,6)).tolist()],baseline_scores=[[.1,.2]])
    try: prepare(q,0,'scrambled'); checks['self_donor_rejected']=False
    except ValueError: checks['self_donor_rejected']=True
    m=dict(policy='strict-v1',outer=0,files={'train':[dict(file='a',group=1)],'hard':[dict(file='b',group=1)],'clean':[dict(file='c',group=2)]})
    try: validate_manifest(m); checks['overlap_group_leak_rejected']=False
    except ValueError: checks['overlap_group_leak_rejected']=True
    out=dict(passed=all(checks.values()),checks=checks,graph_parameters=n,summary_parameters=ns,summary_width=matched_summary_width(),
             max_score_difference=diff,max_gradient_difference=gd,seconds=time.perf_counter()-start,
             torch_version=torch.__version__,scope='Artificial software checks only. No PrimeKG architecture performance was measured.',
             source_hashes={n:hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ['evidence_graph.py','models.py','run_p29.py','export_primekg.py','test_p29.py','recheck.py','EXPERIMENT_PLAN.md']},
             not_run=['real-cache adapter end-to-end','20 real-query timing','full outer-fold fits','reserved-pathway confirmation'])
    folder=Path(__file__).parent/'results'; folder.mkdir(exist_ok=True)
    (folder/'software_checks.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
    if not out['passed']: raise SystemExit(1)

if __name__=='__main__': main()
