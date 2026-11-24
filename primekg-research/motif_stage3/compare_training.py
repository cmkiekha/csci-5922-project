import torch,numpy as np,pandas as pd
import next_stage as n
import motif_core as c
rows=pd.read_csv(n.OUT/'manifest.csv');files=list(rows[(rows.split=='train')&(rows.draw==20)].file)
a=c.Ranker('merged',11);b=n.NextRanker('partial',11)
oa=torch.optim.AdamW([p for p in a.parameters() if p.requires_grad],lr=1e-4,weight_decay=1e-4)
ob=torch.optim.AdamW([p for p in b.parameters() if p.requires_grad],lr=1e-4,weight_decay=1e-4)
errs=[]
for i in np.random.default_rng(11).permutation(len(files))[:40]:
 r=torch.load(n.CACHE/files[i],weights_only=False)
 if not r['target'].any():continue
 sa=a(r);sb=b(r);errs.append(float((sa-sb).abs().max().detach()))
 for net,opt,score in [(a,oa,sa),(b,ob,sb)]:
  opt.zero_grad();loss=c.loss_fn(score,r);loss.backward();torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad],1);opt.step()
print('max_training_score_difference',max(errs))
# Check a handful of fresh complete stage2 row computations against stored merged views.
model=c.load_model()
for i in [0,7,50,123,300]:
 row=torch.load(n.CACHE/files[i],weights_only=False);u=int(np.flatnonzero(c.pk.ids==row['path'])[0]);fresh=n.old.prepare_one(model,'train',u,20,'hard')
 print(row['path'],'pool_equal',np.array_equal(row['pool'],fresh['pool']),'prefix_max_error',float((row['views'][0]['h']-fresh['views'][0]['h']).abs().max()),'rel_error',float((row['views'][0]['rel']-fresh['views'][0]['rel']).abs().max()))
