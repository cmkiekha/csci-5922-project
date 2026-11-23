"""Create the two strictly disjoint training/evaluation halves and their paired episodes."""
import os
import numpy as np
import torch
from reference import B, C, CACHE, SEEDS, data, evidence, fusion, load_reference, p33, p34, save
from pathway_completion import retrieval


def halves(kg):
    fold=kg.train[kg.train_fold==0]
    groups=np.random.default_rng(3501).permutation(np.unique(kg.groups[fold]))
    a=fold[np.isin(kg.groups[fold],groups[::2])]
    b=fold[np.isin(kg.groups[fold],groups[1::2])]
    assert not set(kg.groups[a]) & set(kg.groups[b])
    return a,b


def distractor(kg, exemplar, forbidden, rng):
    deg=np.floor(np.log2(np.maximum(1,kg.degree))).astype(int)
    ann=np.floor(np.log2(1+kg.n_functions)).astype(int)
    d=abs(deg-deg[exemplar])+abs(ann-ann[exemplar])
    d[forbidden]=d.max()+1
    return int(rng.choice(np.flatnonzero(d==d.min())))


def paired_specs(kg, part):
    member={u:kg.member[u].indices for u in part}
    result=[]
    for u in sorted(part):
        a=member[u]
        choices={}
        for v in part:
            if kg.groups[v]==kg.groups[u]:
                continue
            b=member[v]
            n=len(np.intersect1d(a,b,assume_unique=True))
            if n>=3 and min(len(a)-n,len(b)-n)>=2:
                choices.setdefault(int(kg.groups[v]),[]).append(int(v))
        rng=np.random.default_rng([3502,int(kg.ids[u])])
        available=sorted(choices)
        for t in range(2):
            if available:
                gr=int(rng.choice(available))
                if len(available)>1:
                    available.remove(gr)
                v=int(rng.choice(sorted(choices[gr])))
                b=member[v]
                shared=rng.choice(np.intersect1d(a,b),3,replace=False)
                left=int(rng.choice(np.setdiff1d(a,b)))
                right=int(rng.choice(np.setdiff1d(b,a)))
                bad=distractor(kg,left,np.union1d(a,b),rng)
                clues=[rng.permutation(np.r_[shared,c,bad]) for c in (left,right)]
                excluded=np.union1d(*clues)
                result.append(dict(kind="switch",u=int(u),v=v,t=t,clues=clues,excluded=excluded))
            q=data.make_query(kg,u,20+t,"hard")
            second=distractor(kg,int(q.excluded[4]),np.union1d(a,q.clues),rng)
            alt=q.clues.copy()
            alt[q.replaced]=second
            result.append(dict(kind="stable",u=int(u),v=int(u),t=t,
                               clues=[q.clues,rng.permutation(alt)],excluded=np.union1d(q.excluded,[second])))
    return result


def common_pool(kg, rules, excluded):
    # Round robin from both views, with symmetric tie keys if a cutoff separates same-rank items.
    eligible=np.setdiff1d(np.arange(len(kg.cand)),excluded)
    rank=[]
    for r in rules:
        key=r["best"][eligible].astype(np.int64)*(2*len(kg.cand))+r["by_vote"][eligible]
        order=np.argsort(key,kind="stable")
        rank.append(np.argsort(order))
    best=np.minimum(*rank)
    worst=np.maximum(*rank)
    indexes=np.lexsort((kg.tie[eligible],worst,best))[:C.WIDE_LIST]
    return np.sort(eligible[indexes])


@torch.no_grad()
def record(kg, clues, cand, m, r, u, omitted, reference):
    motif,nets,scorers=reference
    graph=B.query_graph(kg,np.r_[clues,cand],m)
    adj=B.adjacencies(graph)
    row=dict(pool=cand,adj=adj,views={"motif":B.frozen_view(motif,graph,adj,"motif")})
    ev=evidence.scale(evidence.counts(kg,clues,cand,m))
    tie=kg.tie[cand]
    ref={}
    for s in SEEDS:
        parts=dict(motif=nets[s](row).numpy(),vote=r["vote"][cand].astype("float32"),walk=r["walk"][cand].astype("float32"))
        ref[s]=p33.scorer_score(scorers[s],fusion.features(parts,p33.SOURCES,tie),ev,p33.ONES).astype("float32")
    ix,val=p34.operator(graph)
    truth=kg.member[u].indices
    assert len(cand)==len(np.unique(cand))==256 and not np.intersect1d(cand,omitted).size
    return dict(path=int(kg.ids[u]),group=int(kg.groups[u]),clues=np.array(clues,copy=True),cand=cand.astype("int32"),target=np.isin(cand,truth),
                den=len(np.setdiff1d(truth,omitted)),tie=tie,ev=ev,ref=ref,n=int(graph.num_nodes),
                nodes=np.arange(6,6+len(cand),dtype=np.int64),op_idx=ix,op_val=val)


def prepare_half(which):
    kg=data.load()
    part=halves(kg)[which]
    reference=load_reference()
    regular=[]
    original=[]
    for u in sorted(part):
        m=kg.masked_membership(u,(0,))
        p33.assert_masked(kg,m,u,(0,))
        for d in C.TRAIN_DRAWS:
            for cond in ["hard","clean"]:
                q=data.make_query(kg,u,d,cond)
                rule=retrieval.retrieve(kg,q.clues,m)
                cand=retrieval.wide_pool(kg,rule,q.excluded)
                rec=record(kg,q.clues,cand,m,rule,u,q.excluded,reference)
                assert rec['den']==q.hidden
                rec.update(draw=d,condition=cond)
                regular.append(rec)
                for s in SEEDS:
                    hit=p34.recall_at_k(rec['ref'][s],rec['tie'],rec['target'],rec['den'])[0]
                    original.append((cond,rec['path'],d,s,int(hit)))
    import pandas as pd
    archive=pd.read_csv(C.RECORDED/'crossval_strict_rows.csv.gz')
    archive=archive[(archive.arm=='motif_rules_evidence_256') & (archive.fold==0)]
    mine=pd.DataFrame(original,columns=['condition','path','draw','seed','hits'])
    matched=mine.merge(archive,on=['condition','path','draw','seed'],validate='one_to_one')
    mismatches=int((matched.hits_x!=matched.hits_y).sum())
    print('reference check, half',which,'matched',len(matched),'mismatches',mismatches,flush=True)
    assert len(matched)==len(mine)
    audit_dir=CACHE/'audit'
    audit_dir.mkdir(exist_ok=True)
    matched.to_csv(audit_dir/f'baseline_half{which}.csv.gz',index=False)
    if mismatches and os.environ.get('P35_LOCAL_REFERENCE')!='1':
        raise RuntimeError('The rebuilt reference differs from the archive. See the per-query audit.')
    pairs=[]
    for spec in paired_specs(kg,part):
        u,v=spec['u'],spec['v']
        m=kg.masked_membership(u,(0,))
        p33.assert_masked(kg,m,v,(0,))
        rules=[retrieval.retrieve(kg,cl,m) for cl in spec['clues']]
        pool=common_pool(kg,rules,spec['excluded'])
        views=[record(kg,cl,pool,m,r,target,spec['excluded'],reference)
               for cl,r,target in zip(spec['clues'],rules,(u,v))]
        pairs.append(dict(kind=spec['kind'],t=spec['t'],views=views))
    save(dict(regular=regular,pairs=pairs,matched=len(matched),mismatches=mismatches), CACHE/f'half{which}.pt')
    print('prepared',which,len(regular),len(pairs),flush=True)


if __name__=="__main__":
    import sys
    prepare_half(int(sys.argv[2]))
