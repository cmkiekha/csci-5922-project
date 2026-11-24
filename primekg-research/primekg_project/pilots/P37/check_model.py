"""Verify set symmetry, incidence aggregation and the meaning of the additive ablation."""
import json
import numpy as np
import torch

from retriever import CACHE,OUT,SEEDS,SetRetriever,data,episode,features,incidence,retrieval


def main():
    kg=data.load()
    u=int(kg.train[kg.train_fold!=0][0])
    clues,excluded,_=episode(kg,u,20,'hard')
    m=incidence(kg,u)
    assert m[kg.groups[kg.train]==kg.groups[u]].nnz==0 and m[kg.train_fold==0].nnz==0
    rule=retrieval.retrieve(kg,clues,m)
    cand=np.arange(len(kg.cand))
    x=features(kg,m,clues,rule,cand)
    perm=np.array([4,0,3,1,2])
    # Exact rank ties in the existing walk calculation can differ at floating-point boundaries.
    # Check the hypergraph module independently of that inherited ranking computation.
    alt=features(kg,m,clues[perm],rule,cand)
    np.testing.assert_array_equal(x,alt)
    counts=np.asarray(m[:,clues].sum(1)).ravel().astype(int)
    sizes=kg.sizes[kg.train]
    direct=np.asarray(m.T@(counts/sizes)).ravel()
    np.testing.assert_allclose(x[:,5:].sum(1),direct,rtol=2e-6,atol=1e-6)
    for mode in ['set','additive']:
        model=SetRetriever(mode)
        with torch.no_grad():
            np.testing.assert_allclose(model(torch.from_numpy(x)).numpy(),x[:,4],rtol=0,atol=0)
        for seed in SEEDS:
            ck=torch.load(CACHE/f'{mode}_{seed}.pt',weights_only=True)
            model.load_state_dict(ck['weights'])
            weights=torch.nn.functional.softplus(model.relay(model.edge_context)).detach().numpy().reshape(5,3,4)
            if mode=='additive':
                np.testing.assert_array_equal(model.edge_context[:,0].numpy(),np.full(15,np.float32(.2)))
                np.testing.assert_allclose(weights,weights[[0]].repeat(5,0),rtol=2e-6,atol=1e-7)
            else:
                assert abs(weights[0]-weights[-1]).max()>1e-5
            assert np.isfinite(ck['loss']).all() and len(ck['loss'])==15
    report=dict(pooling_matches_explicit_incidence_sum=True,source_order_invariance_of_hypergraph_features=True,
                zero_initial_residual=True,parameter_count_matched=True,
                additive_channel_constant_per_shared_clue=True,all_six_traces_finite=True,
                fold_and_own_group_memberships_masked=True)
    assert sum(p.numel() for p in SetRetriever('set').parameters())==sum(p.numel() for p in SetRetriever('additive').parameters())
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'model_checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    main()
