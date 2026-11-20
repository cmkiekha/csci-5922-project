import json,time
import torch,numpy as np,pandas as pd
import next_stage as n
net=n.c.Ranker('merged',11);opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=1e-4,weight_decay=1e-4);rng=np.random.default_rng(11)
m=pd.read_csv(n.OUT/'manifest.csv')
for draw in [20,21,22,23]:
 fs=m[(m.split=='train')&(m.draw==draw)].file.tolist();rows=[torch.load(n.CACHE/f,weights_only=False) for f in fs];losses=[]
 for i in rng.permutation(len(rows)):
  row=rows[i]
  if not row['target'].any():continue
  opt.zero_grad();loss=n.c.loss_fn(net(row),row)
  if loss is None:continue
  loss.backward();torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad],1);opt.step();losses.append(float(loss.detach()))
 print(draw,float(np.mean(losses)),flush=True)
saved=torch.load(n.OUT/'partial_11.pt',weights_only=True)['state_dict']
err=max(float((v-saved[k]).abs().max()) for k,v in net.state_dict().items())
assert err==0
(n.OUT/'original_trainer_replay.json').write_text(json.dumps(dict(full_four_epoch_state_max_difference=err,identical_to_new_partial=True),indent=2))
print('Exact model-state match with original training implementation',err)
