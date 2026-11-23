"""Check output completeness and independently recompute the primary point estimate and interval."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from analyse import ROOT


def main():
    frames=pd.read_csv(ROOT/'ordinary_predictions.csv.gz',keep_default_na=False)
    keys=['path','draw','seed','passes','condition','model']
    assert not frames.duplicated(keys).any()
    assert frames.path.nunique()==132 and frames.group.nunique()==88
    assert (frames.hits<=frames.den).all() and (frames.hits<=20).all()
    assert len(frames)==132*4*2*3*(4*3+1)
    assert (frames.hits==frames.recovered.map(lambda s:len(s.split()))).all()
    hard=frames[(frames.condition=='hard') & (frames.arm=='separate')]
    obs=hard.pivot(index=['path','group','draw','passes','seed','den'],columns='mode',values='hits').reset_index()
    obs['difference']=100*(obs.paired-obs.ordinary)/obs.den
    grouped=obs.groupby(['group','path']).difference.mean()
    assert grouped.size==132 and len(obs)==132*4*3*3
    data={g:s.values for g,s in grouped.groupby(level=0)}
    rng=np.random.default_rng(20261119)
    boot=[]
    groups=sorted(data)
    for _ in range(5000):
        chosen=rng.choice(groups,len(groups),replace=True)
        values=np.concatenate([data[g] for g in chosen])
        boot.append(values.mean())
    estimate,lo,hi=grouped.mean(),*np.quantile(boot,[.025,.975])
    ref=pd.read_csv(ROOT/'contrasts.csv').query("condition=='hard' and passes=='mean' and left=='separate_paired' and right=='separate_ordinary'").iloc[0]
    np.testing.assert_allclose([estimate,lo,hi],ref[['estimate','low','high']].astype(float).to_numpy(),atol=1e-10)
    ref_audit=pd.read_csv(ROOT/'reference_audit.csv.gz')
    assert len(ref_audit)==3168
    six=pd.read_csv(ROOT/'six_view'/'ordinary_predictions.csv.gz',keep_default_na=False)
    omission=pd.read_csv(ROOT/'omission'/'predictions.csv.gz',keep_default_na=False)
    assert len(six)==3168 and len(omission)==1584
    assert (omission.omitted_hits<=omission.deliberately_omitted).all()
    checks=dict(pathways=132,overlap_groups=88,primary_ordinary_query_model_records=len(frames),
                six_view_ordinary_records=len(six),omission_records=len(omission),bootstrap_draws=5000,
                independent_primary_points=estimate,independent_lower=lo,independent_upper=hi,
                primary_recomputed_within=1e-10)
    (ROOT/'checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps(checks,indent=2))


if __name__=='__main__':
    main()
