"""Meaningful correctness checks for the architecture pilot, without reserved scoring."""
import json, copy
import numpy as np
import motif_core as p
import torch

def run():
    model=p.load_model()
    # Algebra and gradients: sparse operator versus explicit per-edge messages.
    from torch_geometric.data import Data
    g=Data(edge_index=torch.tensor([[0,0,1,2,2],[1,1,2,0,1]]),
           edge_type=torch.tensor([0,0,1,2,0]),num_nodes=3)
    torch.manual_seed(101)
    h=torch.randn(3,64,requires_grad=True);b=torch.randn(3,64)
    rel=torch.randn(1,6,64,requires_grad=True);layer=copy.deepcopy(model.entity_model.layers[4])
    got=p.step(layer,h,b,rel,p.relational_adjacencies(g))
    projected=layer.relation_projection(rel)[0]
    update=b.clone().index_add(0,g.edge_index[0],h[g.edge_index[1]]*projected[g.edge_type])
    expected=h+layer.activation(layer.layer_norm(layer.linear(torch.cat([h,update],-1))))
    err=float((got-expected).abs().max().detach());assert torch.allclose(got,expected,atol=2e-6)
    grad_got=torch.autograd.grad(got.square().sum(),h,retain_graph=True)[0]
    grad_ref=torch.autograd.grad(expected.square().sum(),h)[0]
    grad_err=float((grad_got-grad_ref).abs().max());assert torch.allclose(grad_got,grad_ref,atol=5e-5,rtol=1e-5)
    # A genuinely overlapping training group loses every member, not only its query.
    u=next(int(u) for u in p.pk.train if (p.pk.groups[p.pk.train]==p.pk.groups[u]).sum()>1)
    m,allowed=p.masked_membership(u,'train');assert (~allowed).sum()>1 and m[~allowed].nnz==0
    assert set(p.pk.groups[p.pk.train]).isdisjoint(p.pk.groups[p.pk.valid])
    assert not any(u in set(p.pk.test) for _,u,_ in p.cache_jobs())
    # Neural invariance: initialize a NONUNIFORM gate so this isn't a trivial equal-weight test.
    row=p.prepare_one(model,int(p.cache_jobs()[0][1]),'train',20)
    a=p.Ranker('mean',11);bnet=p.Ranker('gate',11)
    with torch.no_grad():
        init_error=float((a(row)-bnet(row)).abs().max());assert init_error<1e-5
        torch.nn.init.normal_(bnet.gate[-1].weight,0,.05)
        normal=bnet(row);permuted=bnet(row,perm=[3,0,4,1,2])
        perm_error=float((normal-permuted).abs().max());assert perm_error<1e-5
        weights=bnet.last_weights
        assert torch.allclose(weights.sum(0),torch.ones(weights.shape[1]),atol=1e-6)
    assert 'bad' not in row
    result=dict(explicit_operator_max_error=err,explicit_gradient_max_error=grad_err,
                mean_gate_initial_error=init_error,permutation_max_error=perm_error,
                overlap_group_rows_removed=int((~allowed).sum()),reserved_queries=0,
                checks_passed=8)
    p.OUT.joinpath('operator_checks.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

if __name__=='__main__':run()
