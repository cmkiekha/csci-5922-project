"""Export the existing strict P26/P27a caches into the label-free P29 schema.

Run from a complete project checkout with the original motif_stage3 data/cache
directory and P28/results/frozen_system.pt. No raw PrimeKG re-preparation occurs.
The default exports a 20-query feasibility subset, not a performance dataset.
Use --full only after reviewing the feasibility report. Reserved pathways are
not evaluated. This adapter is dependency-checked here, but requires those local
research caches for a real end-to-end gate.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import gzip
import hashlib
import json
import sys
import numpy as np
from evidence_graph import retain_paths, validate_paths, evidence_hash

SOURCE_COMMIT='00367b6276166fd6837849cc1bcb606eaff303c1'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--outer',type=int,choices=range(5),required=True)
    ap.add_argument('--limit',type=int,default=20)
    ap.add_argument('--full',action='store_true')
    args=ap.parse_args(); here=Path(__file__).resolve().parent
    if (args.out/'manifest.json').exists(): raise SystemExit('Use a new export directory; do not overwrite a declared cache.')
    # Importing legacy scripts parses argv, so supply only their documented args.
    old=sys.argv; sys.argv=['p28.py','--base',str(args.base.resolve()),'analyze']
    sys.path.insert(0,str(here.parent/'P28'))
    try: import p28 as B
    finally: sys.argv=old
    import torch
    import pandas as pd
    A,S,pk=B.A,B.S,B.pk
    frozen_path=here.parent/'P28'/'results'/'frozen_system.pt'
    if not frozen_path.exists():
        raise SystemExit('Missing P28/results/frozen_system.pt. Run documented P28 freeze in your original environment; it is not committed to GitHub.')
    A.load_all()
    frozen=torch.load(frozen_path,map_location='cpu',weights_only=False)
    rules={(int(q['u']),int(q['draw'])):q for q in B.p24.load_rules()}
    reference=pd.read_csv(here.parent/'P27a'/'results'/'scores.csv.gz')
    reference=reference[reference.arm=='evidence_by_clue'].set_index(['input','seed','path','draw']).hits
    train_indices=set(map(int,pk.train))
    models={}
    for seed in B.SEEDS:
        f=frozen[(args.outer,seed)]['evidence']; model=A.EvidenceRanker(6,len(A.TYPES))
        model.load_state_dict(f['state']); models[seed]=(model.eval(),f)
    sets={'train':list(A.training_records(args.outer)), 'hard':A._REC[(args.outer,)], 'clean':A._CLEAN[args.outer]}
    args.out.mkdir(parents=True,exist_ok=True)
    protocol_hash=hashlib.sha256((here/'EXPERIMENT_PLAN.md').read_bytes()).hexdigest()
    manifest=dict(source_commit=SOURCE_COMMIT,protocol_hash=protocol_hash,policy=S.POLICY,outer=args.outer,
                  complete=bool(args.full),seeds=B.SEEDS,cap=4,files={},baseline_checks=0,
                  frozen_sha256=hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
                  note='Training baseline head is fitted on the outer training set; upstream training features are inner-held-out.')
    counts=[]
    for split,recs in sets.items():
        if not args.full: recs=recs[:args.limit]
        folder=args.out/split; folder.mkdir(exist_ok=True); manifest['files'][split]=[]
        for rec in recs:
            if int(rec['u']) not in train_indices: raise AssertionError('Non-training pathway refused')
            held=tuple(map(int,str(rec['held']).split('-')))
            if args.outer not in held or int(rec['fold']) not in held: raise AssertionError('Wrong held-out policy')
            if (split=='train') == (int(rec['fold'])==args.outer): raise AssertionError('Wrong fold for split')
            clues=np.asarray(rules[(int(rec['u']),int(rec['draw']))]['clean' if split=='clean' else 'context'])
            m,keep=S.strict_membership(rec['u'],held)
            forbidden=np.flatnonzero(~keep).tolist()
            mp=(m>0).T.tocsr()
            ctx=SimpleNamespace(q={'clues':clues},m=m,mp=mp,dm=np.asarray(mp.sum(1)).ravel().astype(float),ds=np.asarray(mp.sum(0)).ravel().astype(float))
            visible=np.flatnonzero(rec['visible']); ids=rec['pool'][visible]
            y=np.asarray(rec['target'][visible],dtype=bool)
            features=[]; scores=[]
            for k,seed in enumerate(B.SEEDS):
                x,yy,tie=S.features(rec,A.BASE_SOURCES,False,k); assert np.array_equal(y,yy)
                model,f=models[seed]
                with torch.no_grad():
                    score=model(torch.tensor((x-f['mu'])/f['sd'],dtype=torch.float32),torch.tensor((A.table(rec,'evidence_by_clue')-f['emu'])/f['esd'],dtype=torch.float32)).numpy()
                if split!='train':
                    hit=B.p25.recall20(score,tie,y,rec['den'])[0]
                    if int(hit)!=int(reference.loc[(split,seed,int(rec['path']),int(rec['draw']))]):
                        raise AssertionError('Rebuilt baseline differs from committed P27a hits')
                    manifest['baseline_checks']+=1
                features.append(x.tolist()); scores.append(score.tolist())
            bundles=[]; coverage=[]
            for candidate in ids:
                ci,ti,wt,recs_,_=B.paths(ctx,int(candidate))
                paths=[]
                for c,t,w,records in zip(ci,ti,wt,recs_):
                    rr=records[records>=0]; kind,a,b=B.parts(rr)
                    paths.append(dict(source=int(clues[c]),type=int(t),weight=float(w),records=np.stack([kind,a,b],1).tolist()))
                retained=retain_paths(paths,4)
                validate_paths(clues,int(candidate),retained,forbidden)
                bundles.append(dict(candidate=int(candidate),paths=retained,hash=evidence_hash(clues,int(candidate),retained)))
                coverage.append(dict(all_paths=len(paths),kept_paths=len(retained),total_weight=float(wt.sum()),kept_weight=sum(p['weight'] for p in retained)))
            q=dict(source_commit=SOURCE_COMMIT,protocol_hash=protocol_hash,policy=S.POLICY,split=split,
                   path=int(rec['path']),group=int(rec['group']),fold=int(rec['fold']),draw=int(rec['draw']),held=list(held),
                   clues=clues.tolist(),candidate_ids=ids.tolist(),tie=pk.tie[ids].tolist(),labels=y.tolist(),hidden=int(rec['den']),
                   base_features=features,baseline_scores=scores,seeds=B.SEEDS,bundles=bundles,
                   donors=A.donors(ids).tolist(),forbidden_memberships=forbidden,coverage=coverage)
            name=f'{int(rec["path"])}_{int(rec["draw"])}.json.gz'; dest=folder/name
            raw=json.dumps(q,separators=(',',':'),allow_nan=False).encode()
            with gzip.open(dest,'wb') as f: f.write(raw)
            manifest['files'][split].append(dict(file=f'{split}/{name}',sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),group=q['group'],path=q['path'],draw=q['draw']))
            counts.extend(coverage)
        print(split,len(recs),'queries exported',flush=True)
    train_groups={r['group'] for r in manifest['files']['train']}
    eval_groups={r['group'] for s in ('hard','clean') for r in manifest['files'][s]}
    assert not train_groups & eval_groups
    manifest['coverage']={k:sum(r[k] for r in counts) for k in counts[0]} if counts else {}
    manifest['cache_bytes']=sum(p.stat().st_size for p in args.out.rglob('*.json.gz'))
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('Manifest saved. No new architecture fitted; baseline hit-count gate passed.')

if __name__=='__main__': main()
