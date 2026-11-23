"""Rebuild only the original MOTIF networks and final scorer required for outer fold 0."""
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "P34"))
import p34
from p34 import B, C, P, data, evidence, fusion, p33

CACHE = Path(os.environ.get("P35_CACHE_DIR",p33.PACKAGE / "cache" / "p35_fold0_v1")).resolve()
SEEDS = tuple(C.SEEDS)


def save(obj, path):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    torch.save(obj, tmp)
    os.replace(tmp, path)


def nets(held):
    loaded = {}
    for seed in SEEDS:
        model = B.Ranker("motif", seed)
        model.load_state_dict(torch.load(CACHE / f"net_{P.tag(held)}_{seed}.pt", weights_only=True))
        loaded[seed] = model.eval()
    return loaded


def build(block):
    held = (0,) if block == 0 else (0, block)
    paths = [u for u in sorted(data.load().train) if data.load().folds[u] not in held]
    kg = data.load()
    motif = B.load_backbone("motif")
    if not all((CACHE / f"net_{P.tag(held)}_{s}.pt").exists() for s in SEEDS):
        # Match fine_tune's draw/seed order while reusing each draw's frozen features.
        models = {s:B.Ranker("motif",s) for s in SEEDS}
        opt = {s:torch.optim.AdamW([p for p in models[s].parameters() if p.requires_grad],
                                    lr=C.LR, weight_decay=C.WEIGHT_DECAY) for s in SEEDS}
        rng = {s:np.random.default_rng(s) for s in SEEDS}
        for draw in C.TRAIN_DRAWS:
            t=time.monotonic()
            rows=[P.build_row(kg,{"motif":motif},u,draw,"hard",held) for u in paths]
            for s,model in models.items():
                for i in rng[s].permutation(len(rows)):
                    row=rows[i]
                    opt[s].zero_grad()
                    loss=B.pairwise_loss(model(row),row)
                    if loss is not None:
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],C.CLIP)
                        opt[s].step()
            del rows
            print("backbone",held,"draw",draw,round(time.monotonic()-t,1),"seconds",flush=True)
        for s,model in models.items():
            save(model.state_dict(), CACHE / f"net_{P.tag(held)}_{s}.pt")
    if block == 0 or (CACHE / f"scorer_inputs_{block}.pt").exists():
        return
    models=nets(held)
    rows=[]
    with torch.no_grad():
        for u,draw in data.training_queries(kg):
            if kg.folds[u]!=block:
                continue
            row=P.build_row(kg,{"motif":motif},u,draw,"hard",held)
            rec=P._record(row)
            rec["scores"]={("motif",s):model(row).numpy()[rec["vis"]] for s,model in models.items()}
            m=kg.masked_membership(u,held)
            rec["evidence"]=evidence.scale(evidence.counts(kg,rec["clues"],rec["pool"][rec["vis"]],m))
            rows.append(dict(tables={s:P._table(rec,p33.SOURCES,s) for s in SEEDS},ev=rec["evidence"],y=rec["target"]))
    save(rows,CACHE / f"scorer_inputs_{block}.pt")
    print("completed reference input block",block,len(rows),flush=True)


def scorer():
    rows=[r for block in range(1,C.FOLDS) for r in torch.load(CACHE / f"scorer_inputs_{block}.pt",weights_only=False)]
    for s in SEEDS:
        fn=evidence.fit([r["tables"][s] for r in rows],[r["ev"] for r in rows],[r["y"] for r in rows],s)
        save(p33.scorer_parts(fn),CACHE / f"scorer_{s}.pt")


def load_reference():
    parts={}
    for s in SEEDS:
        p=torch.load(CACHE / f"scorer_{s}.pt",weights_only=False)
        model=evidence.Scorer(2*len(p33.SOURCES),len(evidence.KINDS))
        model.load_state_dict(p["state"])
        parts[s]=dict(p,model=model.eval())
    return B.load_backbone("motif"),nets((0,)),parts


if __name__=="__main__":
    if sys.argv[2]=="scorer":
        scorer()
    else:
        build(int(sys.argv[2]))
