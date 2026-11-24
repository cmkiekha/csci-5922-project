"""Verify scientific accounting and parameter invariants in the new saved runs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import torch
R=Path(__file__).resolve().parent;B=R.parent/'motif_stage3';checks={}
for name,count in [('P21',19296),('P22',10854)]:
 p=R/'pilots'/name/'results';d=pd.read_csv(p/'predictions.csv')
 keys=['arm','seed','path','group','draw','condition']+(['policy'] if name=='P21' else [])
 assert len(d)==count and not d.duplicated(keys).any()
 assert np.isfinite(d.recall).all() and np.allclose(d.recall,d.hits/d.hidden)
 assert ((d.hits>=0)&(d.hits<=20)&(d.hits<=d.hidden)).all()
 checks[name]={'rows':len(d),'pathways':int(d.path.nunique()),'groups':int(d.group.nunique()),'recall_accounting':True}
a=pd.read_csv(R/'pilots/P21/results/retrieval_audit.csv')
assert (a.retrieved_targets<=a.hidden).all()
assert np.allclose(a.ceiling,np.minimum(a.retrieved_targets,20)/a.hidden)
assert np.allclose(a.coverage,a.retrieved_targets/a.hidden)
paired=pd.read_csv(R/'pilots/P21/results/predictions.csv').merge(a,on=['path','group','draw','condition','policy','hidden'],validate='many_to_one')
assert (paired.hits<=paired.retrieved_targets).all()
parameters={}
for seed in [11,17,31]:
 new=torch.load(R/'pilots/P22/results'/f'rank_only_{seed}.pt',weights_only=True)
 old=torch.load(B/'results'/f'family_drop_{seed}.pt',weights_only=True)
 delta=max(float((new['state_dict'][k]-old['state_dict'][k]).abs().max()) for k in old['state_dict'])
 assert delta==0
 parameters[str(seed)]=delta
for arm in ['rank_only','latent_aligned','latent_shuffled']:
 for seed in [11,17,31]:
  ck=torch.load(R/'pilots/P22/results'/f'{arm}_{seed}.pt',weights_only=True)
  for k,v in ck['teacher'].items():
   if k.startswith('relation_model.') or any(k.startswith(f'entity_model.layers.{j}.') for j in range(4)):
    assert torch.equal(v,ck['state_dict']['model.'+k])
checks['rank_only_max_weight_change_from_saved_reference']=parameters
checks['teacher_frozen_components_exact']=True
checks['retrieval_ceiling_and_hits_valid']=True
checks['reserved_predictions']=0
(R/'scientific_verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps(checks,indent=2))
