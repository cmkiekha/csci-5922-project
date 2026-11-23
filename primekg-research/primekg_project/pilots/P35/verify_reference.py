"""Localize numerical drift by scoring the narrow MOTIF-only arm against the historical archive."""
import json
import sys
import pandas as pd
import torch
from reference import B,C,CACHE,P,SEEDS,data,nets,p34
from train import OUT


@torch.no_grad()
def main():
    kg=data.load()
    motif=B.load_backbone('motif')
    models=nets((0,))
    archive=pd.read_csv(C.RECORDED/'crossval_strict_rows.csv.gz')
    old=archive[(archive.fold==0)&(archive.condition=='hard')&(archive.arm=='motif_alone')]
    rows=[]
    for u,draw in data.training_queries(kg):
        if kg.folds[u]!=0:
            continue
        row=P.build_row(kg,{'motif':motif},u,draw,'hard',(0,))
        rec=P._record(row)
        for seed,net in models.items():
            s=net(row).numpy()[rec['vis']]
            hit=p34.recall_at_k(s,rec['tie'],rec['target'],rec['den'])[0]
            rows.append(dict(path=rec['path'],draw=draw,seed=seed,rebuilt_hits=hit))
    new=pd.DataFrame(rows).merge(old,on=['path','draw','seed'],validate='one_to_one')
    assert len(new)==1584
    new['mismatch']=new.rebuilt_hits!=new.hits
    OUT.mkdir(exist_ok=True,parents=True)
    new.to_csv(OUT/'backbone_audit.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    print(new.groupby('seed').mismatch.agg(['sum','size']))
    if '--check-fit' in sys.argv[2:]:
        paths=sorted(u for u in kg.train if kg.folds[u]!=0)
        with torch.enable_grad():
            canonical,_=B.fine_tune('motif',11,lambda draw:[
                P.build_row(kg,{'motif':motif},u,draw,'hard',(0,)) for u in paths])
        reference=models[11].state_dict()
        difference=max(float((value-reference[key]).abs().max()) for key,value in canonical.state_dict().items() if value.numel())
        (OUT/'canonical_refit.json').write_text(json.dumps({'seed':11,'fold':0,'max_parameter_difference':difference})+'\n')


if __name__=='__main__':
    main()
