"""Learn a clue-graph representation by predicting a graph of disjoint hidden members."""
import copy
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from context40 import ROOT, INNER, ARMS, SEEDS, ref
from views40 import attach, batch_views, donor_indices, features
from joint39 import JointRanker, collate
from run_p39 import stage

class ViewEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.project=nn.Linear(66,32)
        self.message=nn.Linear(4*32,32)
        self.pool=nn.Linear(64,24)

    def forward(self,view):
        x,adj,mask=view
        nodes=torch.tanh(self.project(x))
        neighbors=adj @ nodes[:,None]
        mixed=torch.cat((nodes,neighbors.transpose(1,2).flatten(2)),dim=-1)
        h=torch.tanh(self.message(mixed)+nodes)
        mean=(h*mask[:,:,None]).sum(1)/mask.sum(1,keepdim=True)
        maximum=h.masked_fill(~mask[:,:,None],-torch.inf).amax(1)
        return self.pool(torch.cat((mean,maximum),dim=-1))

class Ranker(nn.Module):
    def __init__(self,static=False):
        super().__init__()
        self.base=JointRanker()
        self.static=static
        if not static:
            self.encoder=ViewEncoder()
            self.candidate=nn.Linear(66,24,bias=False)
            nn.init.zeros_(self.candidate.weight)

    def forward(self,batch,view=None,candidates=None):
        score=self.base(batch,'disabled')
        if self.static:
            return score
        z=self.encoder(view)
        compatibility=(self.candidate(candidates)*z[:,None]).sum(-1)/np.sqrt(24.)
        return score+1.5*torch.tanh(compatibility)

class PredictHidden(nn.Module):
    def __init__(self,encoder):
        super().__init__()
        self.predictor=nn.Sequential(nn.Linear(24,48),nn.GELU(),nn.Linear(48,24))
        self.target=copy.deepcopy(encoder).requires_grad_(False)
    def forward(self,z,hidden):
        with torch.no_grad():
            target=self.target(hidden)
        cosine=1.-F.cosine_similarity(self.predictor(z),target,dim=-1).mean()
        floor=F.relu(.5-torch.sqrt(z.var(dim=0,unbiased=False)+1e-4)).mean()
        return cosine+.5*floor
    @torch.no_grad()
    def average(self,online):
        for dst,src in zip(self.target.parameters(),online.parameters()):
            dst.lerp_(src,.01)

def obs_batch(rows):
    return (batch_views([r['context'] for r in rows]),
            features()[torch.tensor(np.stack([r['pool'] for r in rows]),dtype=torch.long)])

def rank_loss(model,rows):
    batch=collate(rows)
    s=model(batch,*obs_batch(rows)) if not model.static else model(batch)
    pairs=torch.tensor(np.stack([r['pairs'] for r in rows]),dtype=torch.long)
    return F.softplus(s.gather(1,pairs[:,1])-s.gather(1,pairs[:,0])).mean()

def snapshot(arm,seed,phase):
    return ROOT/'models'/f'p40_{arm}_{seed}_{phase}.pt'

def fit(seed,arm):
    if snapshot(arm,seed,'final').is_file():
        return
    torch.set_num_threads(1);torch.manual_seed(seed)
    model=Ranker(static=arm=='static21')
    latent=arm in ('genuine','shuffled')
    objective=PredictHidden(model.encoder) if latent else None
    trace=[]; tic=time.monotonic()
    for phase,passes in [('warm',0 if arm=='ordinary15' else 6),('final',15)]:
        selfsup=latent and phase=='warm'
        params=list(model.encoder.parameters())+list(objective.predictor.parameters()) if selfsup else model.parameters()
        opt=torch.optim.AdamW(params,lr=.002,weight_decay=.0001)
        rng=np.random.default_rng([seed,4001 if phase=='warm' else 4002])
        for epoch in range(passes):
            loss_sum=0.; order=rng.permutation(len(TRAIN))
            for start in range(0,len(order),16):
                ix=order[start:start+16]
                rows=[TRAIN[i] for i in ix]
                if selfsup:
                    z=model.encoder(batch_views([r['context'] for r in rows]))
                    jx=DONORS[ix] if arm=='shuffled' else ix
                    loss=objective(z,batch_views([TRAIN[i]['target'] for i in jx]))
                else:
                    loss=rank_loss(model,rows)
                opt.zero_grad(set_to_none=True); loss.backward(); opt.step()
                if selfsup:
                    objective.average(model.encoder)
                loss_sum+=float(loss.detach())*len(ix)
            trace.append(loss_sum/len(order))
        assert np.isfinite(trace).all()
        state=dict(phase=phase,arm=arm,seed=seed,n=len(TRAIN),state=model.state_dict(),loss=trace.copy(),
                   time_seconds=time.monotonic()-tic)
        if selfsup:
            state['latent']=objective.state_dict()
        ref.save(state,snapshot(arm,seed,phase))
        print('checkpoint',arm,seed,phase,trace[-1:] ,flush=True)

def fit_all():
    global TRAIN,DONORS
    TRAIN=[r for r in attach(INNER,targets=True) if r['pairs'] is not None]
    DONORS=donor_indices(TRAIN)
    stage(fit,[(s,a) for s in SEEDS for a in ARMS],5)

def load_model(arm,seed,phase):
    m=Ranker(static=arm=='static21')
    state=torch.load(snapshot(arm,seed,phase),weights_only=True)
    assert (state['arm'],state['seed'],state['phase'])==(arm,seed,phase)
    m.load_state_dict(state['state'])
    return m.eval(),state
