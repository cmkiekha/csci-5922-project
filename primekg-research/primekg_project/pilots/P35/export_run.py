"""Archive local reference deltas, fitted weights, score audit and reproducibility metadata."""
import hashlib
import io
import json
import platform
import sys
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import numpy
import pandas as pd
import scipy
import sklearn
import torch
from reference import B,C,CACHE,SEEDS,save
from train import OUT


def archive(dest,paths):
    with ZipFile(dest,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for path in paths:
            info=ZipInfo(path.name,date_time=(1980,1,1,0,0,0))
            z.writestr(info,path.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=6)


def main():
    files=OUT/'checkpoints'
    files.mkdir(exist_ok=True,parents=True)
    for s in SEEDS:
        # The reference starts at the released MOTIF checkpoint. Store every fine-tuned parameter.
        model=B.Ranker('motif',s)
        frozen=model.state_dict()
        local=torch.load(CACHE/f'net_0_{s}.pt',weights_only=True)
        delta={k:v for k,v in local.items() if not torch.equal(v,frozen[k])}
        copy={**frozen,**delta}
        assert all(torch.equal(copy[k],v) for k,v in local.items())
        expected={k for k,p in model.named_parameters() if p.requires_grad}
        assert set(delta)<=expected
        compact=CACHE/f'outer0_motif_changed_{s}.pt'
        buffer=io.BytesIO()
        torch.save(delta,buffer)
        compact.write_bytes(buffer.getvalue())
        archive(files/f'reference_seed{s}.zip',[compact,CACHE/f'scorer_{s}.pt'])
        if '--references-only' in sys.argv[2:]:
            continue
        for h in [0,1]:
            names=[CACHE/f'h{h}_s{s}_{arm}_{mode}_last.pt' for arm in ['separate','nongraph'] for mode in ['ordinary','paired']]
            if s==11: names += [CACHE/f'six_h{h}_{mode}_last.pt' for mode in ['full','uniform','learned']]
            archive(files/f'corrections_seed{s}_half{h}.zip',names)
    if '--references-only' in sys.argv[2:]:
        return
    rows=pd.concat([pd.read_csv(CACHE/'audit'/f'baseline_half{h}.csv.gz') for h in [0,1]],ignore_index=True)
    raw=pd.read_csv(OUT/'ordinary_predictions.csv.gz')
    ref=raw[raw.arm=='base']
    keys=['path','draw','seed','condition','group']
    rows=rows.merge(ref[keys+['den','hits']],on=keys,validate='one_to_one')
    assert (rows.hits_x==rows.hits).all() and len(rows)==3168
    rows=rows.rename(columns={'hits_x':'rebuilt_hits','hits_y':'archived_hits','recall':'archived_recall'})
    rows['rebuilt_recall']=rows.rebuilt_hits/rows.den
    rows['mismatch']=rows.rebuilt_hits!=rows.archived_hits
    keep=keys+['den','rebuilt_hits','archived_hits','rebuilt_recall','archived_recall','mismatch']
    rows[keep].to_csv(OUT/'reference_audit.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    summary=[]
    for condition,d in rows.groupby('condition'):
        macro=d.groupby('path')[['archived_recall','rebuilt_recall']].mean().mean()*100
        summary.append(dict(condition=condition,rows=len(d),mismatches=int(d.mismatch.sum()),
            archived_recall=macro.archived_recall,rebuilt_recall=macro.rebuilt_recall,drift_points=macro.rebuilt_recall-macro.archived_recall))
    pd.DataFrame(summary).to_csv(OUT/'reference_audit_summary.csv',index=False)
    metadata=dict(Python=platform.python_version(),PyTorch=str(torch.__version__),NumPy=numpy.__version__,
                  pandas=pd.__version__,SciPy=scipy.__version__,scikit_learn=sklearn.__version__,
                  torch_threads=torch.get_num_threads(),device='cpu',MOTIF_revision='30b2ff3c64892a14f1715b3e929855fc1abd2c81',
                  released_MOTIF_checkpoint_sha256=C.CHECKPOINTS['motif'][1],
                  reduced_graph_sha256=hashlib.sha256(C.EDGES.read_bytes()).hexdigest())
    (OUT/'environment.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(pd.DataFrame(summary).to_string(index=False))


if __name__=='__main__':
    main()
