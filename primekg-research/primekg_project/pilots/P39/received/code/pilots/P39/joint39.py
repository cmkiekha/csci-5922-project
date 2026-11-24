"""Candidate-to-candidate message passing with optional recurrent membership feedback."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from context39 import INNER,MODELS,ref
from graphs39 import read_rows


class JointRanker(nn.Module):
    def __init__(self):
        super().__init__()
        self.clue=nn.Sequential(nn.Linear(8,6),nn.ReLU())
        self.local=nn.Sequential(nn.Linear(16,12),nn.Tanh())
        self.unary=nn.Linear(12,1)
        self.content=nn.Linear(12,2)
        self.readout=nn.Sequential(nn.Linear(12+9,16),nn.Tanh(),nn.Linear(16,1))
        nn.init.zeros_(self.unary.weight)
        nn.init.zeros_(self.unary.bias)
        nn.init.zeros_(self.readout[-1].weight)
        nn.init.zeros_(self.readout[-1].bias)

    @staticmethod
    def priorities(scores):
        threshold=scores.topk(20,dim=1).values[:,-1:]
        weights=torch.sigmoid((scores-threshold)/.5)
        return weights/weights.mean(1,keepdim=True).clamp_min(1e-8)

    def forward(self,batch,arm,shuffle=False):
        x,ev,mask=batch['x'],batch['ev'],batch['mask']
        c=self.clue(ev)
        present=mask[:,None,:,None]
        avg=(c*present).sum(2)/present.sum(2)
        maximum=c.masked_fill(~present,-torch.inf).amax(2)
        h=self.local(torch.cat([x,avg,maximum],dim=-1))
        first=x[:,:,0]+torch.tanh(self.unary(h).squeeze(-1))
        payload=torch.cat([torch.ones_like(first[:,:,None]),torch.tanh(self.content(h))],dim=-1)
        batch_size,n=first.shape
        # Each sparse row reads the retained neighbors of one candidate under one relation.
        # Output shape after the multiplication is [batch, candidate, relation, payload channel].
        score=first
        for step in range(2):
            if arm=='disabled':
                weights=torch.ones_like(first)
            else:
                weights=self.priorities(first if arm=='once' else score)
            if shuffle:
                weights=weights.gather(1,batch['shuffle'])
            messages=torch.sparse.mm(batch['adj'],(payload*weights[:,:,None]).reshape(-1,3))
            message=messages.reshape(batch_size,n,9)
            score=first+2*torch.tanh(self.readout(torch.cat([h,message],dim=-1)).squeeze(-1))
        return score


def collate(rows):
    b=len(rows);n=256
    ev=np.zeros((b,n,5,8),dtype='float32')
    mask=np.zeros((b,5),dtype=bool)
    for i,r in enumerate(rows):
        k=r['ev'].shape[1]
        ev[i,:,:k]=r['ev'];mask[i,:k]=True
    ix=np.stack([r['idx'] for r in rows]).astype('int32')
    w=np.stack([r['w'] for r in rows])
    nonzero=w>0
    counts=nonzero.sum(-1).ravel()
    rowptr=np.r_[0,np.cumsum(counts)].astype(np.int32)
    cols=(ix+np.arange(b,dtype=np.int32)[:,None,None,None]*n)[nonzero]
    adj=torch.sparse_csr_tensor(torch.from_numpy(rowptr),torch.from_numpy(cols),
          torch.from_numpy(w[nonzero]),size=(b*n*3,b*n))
    return dict(x=torch.from_numpy(np.stack([r['x'] for r in rows])),ev=torch.from_numpy(ev),
          mask=torch.from_numpy(mask),adj=adj,shuffle=torch.tensor(np.stack([r['shuffle'] for r in rows]),dtype=torch.long))


def fit(seed,arm):
    dest=MODELS/f'joint39_{arm}_{seed}.pt'
    if dest.exists():
        return
    torch.set_num_threads(1)
    rng=np.random.default_rng(seed)
    torch.manual_seed(seed)
    model=JointRanker()
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.0001)
    rows=[r for r in read_rows(INNER) if r['pairs'] is not None]
    loss_trace=[]
    for epoch in range(15):
        order=rng.permutation(len(rows))
        total=0.
        for start in range(0,len(rows),16):
            subset=[rows[j] for j in order[start:start+16]]
            batch=collate(subset)
            pairs=torch.tensor(np.stack([r['pairs'] for r in subset]),dtype=torch.long)
            scores=model(batch,arm)
            ids=torch.arange(len(subset))[:,None]
            loss=F.softplus(scores[ids,pairs[:,1]]-scores[ids,pairs[:,0]]).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            total+=float(loss.detach())*len(subset)
        loss_trace.append(total/len(rows))
        if epoch in (0,4,9,14):
            print('fit',seed,arm,epoch+1,round(loss_trace[-1],5),flush=True)
    if not np.isfinite(loss_trace).all():
        raise ValueError('Nonfinite fit')
    ref.save(dict(state=model.state_dict(),seed=seed,arm=arm,loss=loss_trace,n=len(rows)),dest)
