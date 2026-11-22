"""Small trainable P29 encoder and capacity-matched summary control. CPU/GPU PyTorch."""
from __future__ import annotations
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

def pack(graphs):
    """Disjoint union of candidate evidence graphs; no cross-candidate messages."""
    xs=[]; src=[]; dst=[]; role=[]; clues=[]; target=[]; facts=[]; fg=[]; offset=0
    for i,g in enumerate(graphs):
        xs.append(g['x']); src.append(g['src']+offset); dst.append(g['dst']+offset)
        role.append(g['role']); clues.append(g['clues']+offset); target.append(g['target']+offset)
        facts.append(g['facts']+offset); fg.append(np.full(len(g['facts']),i,dtype=np.int64))
        offset += len(g['x'])
    return dict(x=torch.tensor(np.concatenate(xs),dtype=torch.float32),
                src=torch.tensor(np.concatenate(src),dtype=torch.long), dst=torch.tensor(np.concatenate(dst),dtype=torch.long),
                role=torch.tensor(np.concatenate(role),dtype=torch.long), clues=torch.tensor(np.stack(clues),dtype=torch.long),
                target=torch.tensor(target,dtype=torch.long), facts=torch.tensor(np.concatenate(facts),dtype=torch.long),
                fact_group=torch.tensor(np.concatenate(fg),dtype=torch.long), n=len(graphs))

class EvidenceGNN(nn.Module):
    """Six recurrent message steps on explicit fact/entity incidences.

    No fixed protein-ID vocabulary; the full added encoder is trainable.
    Residual score initializes to zero, preserving the reference rankings.
    """
    def __init__(self,width=16,steps=6,n_features=36):
        super().__init__(); self.width=width; self.steps=steps
        self.input=nn.Linear(9,width); self.roles=nn.Embedding(10,width)
        self.message=nn.Linear(width,width,bias=False); self.self_update=nn.Linear(width,width)
        self.norm=nn.LayerNorm(width)
        self.head=nn.Sequential(nn.Linear(5*width+n_features,32),nn.SiLU(),nn.Linear(32,1))
        nn.init.zeros_(self.head[-1].weight); nn.init.zeros_(self.head[-1].bias)

    def step(self,h,b,reference=False):
        messages=self.message(F.silu(h[b['src']]+self.roles(b['role'])))
        if reference:
            rows=[[] for _ in range(len(h))]
            for j,d in enumerate(b['dst'].tolist()): rows[d].append(messages[j])
            agg=torch.stack([torch.stack(r).mean(0) if r else torch.zeros_like(h[0]) for r in rows])
        else:
            agg=torch.zeros_like(h).index_add(0,b['dst'],messages)
            degree=torch.bincount(b['dst'],minlength=len(h)).clamp_min(1).to(h.dtype)
            agg=agg/degree[:,None]
        return self.norm(h+F.silu(self.self_update(h)+agg))

    def encode(self,b,reference=False):
        h=F.silu(self.input(b['x'].to(self.input.weight.dtype)))
        for _ in range(self.steps): h=self.step(h,b,reference)
        clue=h[b['clues']]; f=h[b['facts']]; group=b['fact_group']; n=b['n']
        mean=h.new_zeros((n,self.width)).index_add(0,group,f)
        count=torch.bincount(group,minlength=n).clamp_min(1).to(h.dtype)
        mean=mean/count[:,None]
        maximum=h.new_full((n,self.width),-torch.inf)
        if len(f): maximum=maximum.scatter_reduce(0,group[:,None].expand_as(f),f,reduce='amax',include_self=True)
        maximum=torch.where(torch.isfinite(maximum),maximum,torch.zeros_like(maximum))
        return torch.cat([h[b['target']],clue.mean(1),clue.max(1).values,mean,maximum],1)

    def forward(self,b,features,reference=False):
        return self.head(torch.cat([self.encode(b,reference),features],1)).squeeze(1)

class SummaryMLP(nn.Module):
    def __init__(self,width,n_features=36):
        super().__init__()
        self.head=nn.Sequential(nn.Linear(n_features,width),nn.SiLU(),nn.Linear(width,width),nn.SiLU(),nn.Linear(width,1))
        nn.init.zeros_(self.head[-1].weight); nn.init.zeros_(self.head[-1].bias)
    def forward(self,b,features): return self.head(features).squeeze(1)

def n_parameters(model): return sum(p.numel() for p in model.parameters() if p.requires_grad)

def matched_summary_width():
    target=n_parameters(EvidenceGNN())
    return min(range(4,257),key=lambda w: abs(n_parameters(SummaryMLP(w))-target))

def make_model(arm,seed):
    torch.manual_seed(seed)
    if arm=='summary': return SummaryMLP(matched_summary_width())
    if arm in ('shared','unrolled','scrambled'): return EvidenceGNN()
    raise ValueError(arm)
