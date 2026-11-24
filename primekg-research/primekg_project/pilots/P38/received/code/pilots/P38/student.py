"""Paired student fits with a common five-clue observation and matched updates."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from support_fit import INNER,ROOT,MODELS,save


class Student(nn.Module):
    def __init__(self):
        super().__init__()
        self.clue=nn.Sequential(nn.Linear(8,12),nn.ReLU())
        self.head=nn.Sequential(nn.Linear(30,24),nn.ReLU(),nn.Linear(24,1))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)

    def forward(self,x,ev):
        h=self.clue(ev)
        pooled=torch.cat((x,h.mean(-2),h.max(-2).values),-1)
        return x[...,0]+2*torch.tanh(self.head(pooled).squeeze(-1))


def read_rows(blocks):
    return [row for block in blocks for chunk in range(5)
            for row in torch.load(ROOT/'queries'/f'{block}_{chunk}.pt',weights_only=False)]


def fit_student(seed,arm):
    dest=MODELS/f'student_{arm}_{seed}.pt'
    if dest.exists():
        return
    training=read_rows(INNER)
    rows=[r for r in training if r['valid']]
    width=max(len(r['ids']) for r in rows)
    n=len(rows)
    x=torch.zeros(n,width,6)
    e=torch.zeros(n,width,5,8)
    lp=torch.tensor(np.stack([r['label_pairs'] for r in rows]),dtype=torch.long)
    tp=torch.tensor(np.stack([r['pairs'] for r in rows]),dtype=torch.long)
    targets=None if arm=='labels' else torch.tensor(np.stack([r['teacher'][arm] for r in rows]))
    for k,r in enumerate(rows):
        z=len(r['ids'])
        x[k,:z]=torch.from_numpy(r['x'])
        e[k,:z]=torch.from_numpy(r['ev'])
    del training,rows
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    model=Student()
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.0001)
    trace=[]
    for epoch in range(15):
        order=rng.permutation(n)
        total=0.
        for j in range(0,n,24):
            ix=order[j:j+24]
            s=model(x[ix],e[ix])
            idx=torch.arange(len(ix))[:,None]
            loss=F.softplus(s[idx,lp[ix,1]]-s[idx,lp[ix,0]]).mean()
            if arm!='labels':
                margin=s[idx,tp[ix,0]]-s[idx,tp[ix,1]]
                loss=loss+.5*F.binary_cross_entropy_with_logits(margin,targets[ix])
            opt.zero_grad()
            loss.backward()
            opt.step()
            total+=loss.item()*len(ix)
        trace.append(total/n)
    assert np.isfinite(trace).all()
    save(dict(state=model.state_dict(),arm=arm,seed=seed,loss=trace,training_queries=n),dest)
