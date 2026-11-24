"""One preselected development pathway; never choose the example by outcome."""
from pathlib import Path
import json
import numpy as np,pandas as pd,torch
import next_stage as n
R=Path(__file__).resolve().parent
labels=pd.read_csv(R/'node_labels.csv').set_index('primekg_index')
u=int(n.pk.valid[0]);model=n.c.load_model();row,_,_,_=n.prepare_row(model,'dev',u,110,'hard')
records=[];summ=[]
with torch.no_grad():
 for arm in n.ARMS:
  f=n.OUT/f'{arm}_11.pt'
  if not f.exists():continue
  net=n.NextRanker(arm,11);net.load_state_dict(torch.load(f,weights_only=True)['state_dict'])
  scores=net(row).numpy();eligible=np.flatnonzero(row['visible'])
  order=eligible[np.lexsort((n.pk.tie[row['pool'][eligible]],-scores[eligible]))][:20]
  hits,recall=n.c.evaluate_scores(row,scores)
  summ.append(dict(arm=arm,hits=hits,hidden=row['den'],recall=recall))
  for k,j in enumerate(order,1):
   idx=int(n.pk.cand[row['pool'][j]])
   records.append(dict(arm=arm,rank=k,protein=labels.loc[idx,'name'],primekg_index=idx,score=float(scores[j]),recorded_hidden_member=bool(row['target'][j])))
pd.DataFrame(records).to_csv(n.OUT/'demo_top20.csv',index=False)
meta=dict(selection='First development pathway in the fixed split; first seed11; draw110. Chosen by position, not performance.',path=int(n.pk.ids[u]),pathway=labels.loc[n.pk.ids[u],'name'],clues=[labels.loc[n.pk.cand[x],'name'] for x in row['clues']],retrieved_pool=len(row['pool']),hidden=row['den'],results=summ)
(n.OUT/'demo.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta,indent=2))
