from pathlib import Path
import json
import numpy as np,pandas as pd,torch
import next_stage as n
R=Path(__file__).resolve().parent
m=pd.read_csv(R/'results/manifest.csv');old=pd.read_csv(R/'prior_results/predictions.csv');records=[]
models={'frozen_motif':n.NextRanker('partial',11)}
for s in [11,17,31]:
 net=n.NextRanker('partial',s);net.load_state_dict(torch.load(R/f'prior_results/merged_{s}.pt',weights_only=True)['state_dict']);models[f'merged_{s}']=net
with torch.no_grad():
 for f in m[m.split=='dev'].file:
  row=torch.load(n.CACHE/f,weights_only=False)
  for key,net in models.items():
   seed=0 if key=='frozen_motif' else int(key.split('_')[-1]);mode='frozen_motif' if seed==0 else 'merged'
   hits,recall=n.c.evaluate_scores(row,net(row).numpy())
   records.append(dict(path=row['path'],group=row['group'],condition=row['condition'],draw=row['draw'],mode=mode,seed=seed,hits=hits,recall=recall))
a=pd.DataFrame(records);b=a.merge(old,on=['path','group','condition','draw','mode','seed'],suffixes=('_replay','_saved'),validate='one_to_one')
print(b.groupby(['mode','condition']).apply(lambda g:pd.Series({'mismatch':int((g.hits_replay!=g.hits_saved).sum()),'new_mean':g.recall_replay.mean(),'old_mean':g.recall_saved.mean()}),include_groups=False).to_string())
b.to_csv(R/'results/saved_checkpoint_replay.csv',index=False)
c=pd.read_csv(R/'prior_results/query_characteristics.csv');g=m[m.split=='dev'].merge(c,on=['path','group','draw','condition'])
print('node mismatches',int((g.nodes!=g.graph_nodes).sum()),'edge mismatches',int((g.edges!=g.graph_edges).sum()))
# Compare source training ordering exactly.
t=pd.read_csv(R/'prior_results/manifest.csv');t=t[t.split=='train']
nw=m[m.split=='train'];print('manifest order same',np.array_equal(t[['path','draw']].values,nw[['path','draw']].values))
