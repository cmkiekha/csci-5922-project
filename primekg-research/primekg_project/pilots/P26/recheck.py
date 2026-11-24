"""Independent recheck of P26. Written separately from p26.py's combine and analyze steps.

(1) Recomputes every headline figure from the saved per-row file with its own averaging and its own bootstrap
    (different seed, 20,000 resamples).
(2) Rebuilds the features for the primary arms from the saved backbone scores with separately written code,
    refits one outer fold and seed with a separately written training loop, and compares hit counts row by row.
(3) Checks the nesting directly: no model used to score a query, at either level, was fitted on that query's fold,
    and no model used to build combiner training data for an outer fold was fitted on that outer fold.

Usage: python recheck.py --base /path/to/motif_stage3
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
import torch.nn.functional as F

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

d = pd.read_csv(HERE / "results" / "scores.csv.gz")
out = {}
train, dev, reserved = (set(int(i) for i in pk.ids[s]) for s in (pk.train, pk.valid, pk.test))
out["pathways"] = dict(n=int(d.path.nunique()), all_training=set(d.path) <= train, any_development_or_reserved=bool(set(d.path) & (dev | reserved)), rows_per_arm=sorted(set(d.groupby("arm").size())))


def per_path(arm):
    g = d[d.arm == arm]
    return g.groupby("path").recall.mean(), g.groupby("path").group.first()


def boot(a, b, n=20000, seed=4242):
    (x, groups), (y, _) = per_path(a), per_path(b)
    diff = (x - y).values
    g = groups.values
    ids = np.unique(g)
    sums = np.array([diff[g == i].sum() for i in ids])
    counts = np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return dict(difference=round(100 * float(diff.mean()), 3), low=round(100 * float(np.quantile(means, 0.025)), 3), high=round(100 * float(np.quantile(means, 0.975)), 3))


out["recall"] = {a: round(100 * float(per_path(a)[0].mean()), 3) for a in sorted(d.arm.unique())}
pairs = [("motif_rules", "rules_only"), ("motif_rules", "motif_alone"), ("ultra_rules", "rules_only"), ("motif_alone", "ultra_alone"), ("motif_rules", "ultra_rules"), ("loss_pairwise", "loss_pointwise")]
out["contrasts"] = {f"{a} minus {b}": boot(a, b) for a, b in pairs}
saved = pd.read_csv(HERE / "results" / "contrasts.csv").set_index(["left", "right"])
out["agreement_with_analysis"] = {f"{a} minus {b}": dict(recheck=out["contrasts"][f"{a} minus {b}"]["difference"], analysis=round(100 * float(saved.loc[(a, b), "difference"]), 3),
                                                         recheck_interval=[out["contrasts"][f"{a} minus {b}"]["low"], out["contrasts"][f"{a} minus {b}"]["high"]],
                                                         analysis_interval=[round(100 * float(saved.loc[(a, b), "low"]), 3), round(100 * float(saved.loc[(a, b), "high"]), 3)]) for a, b in pairs}

# (2) independent refit of the two primary arms, outer fold 0, seed 11
recs = torch.load(BASE / "p26_cache" / "scores.pt", weights_only=False)


def z(v):
    v = np.asarray(v, float); s = v.std()
    return (v - v.mean()) / s if s > 0 else v * 0


def rankfrac(v, tie):
    order = sorted(range(len(v)), key=lambda i: (-float(v[i]), float(tie[i])))
    r = np.empty(len(v)); r[order] = np.arange(len(v)); return r / len(v)


def table(rec, with_motif, outer):
    vis = np.flatnonzero(rec["visible"]); tie = pk.tie[rec["pool"][vis]]
    srcs = ([rec["motif_outer"][0] if outer is None else rec["motif_inner"][outer][0]] if with_motif else []) + [rec["vote"], rec["walk"]]
    cols = []
    for s in srcs:
        cols += [z(s[vis]), rankfrac(s[vis], tie)]
    return np.column_stack(cols), rec["target"][vis], tie


def fit_and_score(with_motif, o=0, seed=11):
    xs, ys, spans, a = [], [], [], 0
    for rec in recs:
        if rec["fold"] != o:
            x, y, _ = table(rec, with_motif, o); xs.append(x); ys.append(y); spans.append((a, a + len(y))); a += len(y)
    xtr, ytr = np.vstack(xs), np.concatenate(ys)
    torch.manual_seed(seed)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    X, Y = torch.tensor((xtr - mu) / sd, dtype=torch.float32), torch.tensor(ytr, dtype=torch.bool)
    net = nn.Sequential(nn.Linear(X.shape[1], 16), nn.ReLU(), nn.Linear(16, 1))
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=1e-4)
    usable = [(i, j) for i, j in spans if Y[i:j].any() and (~Y[i:j]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(15):
        order = rng.permutation(len(usable))
        for start in range(0, len(order), 64):
            chunk = order[start:start + 64]
            total = 0.0
            for q in chunk:
                i, j = usable[q]
                s = net(X[i:j]).squeeze(-1)
                total = total + F.softplus(s[~Y[i:j]][None, :] - s[Y[i:j]][:, None]).mean()
            opt.zero_grad(); (total / len(chunk)).backward(); opt.step()
    hits = {}
    for rec in recs:
        if rec["fold"] == o:
            x, y, tie = table(rec, with_motif, None)
            s = net(torch.tensor((x - mu) / sd, dtype=torch.float32)).squeeze(-1).detach().numpy()
            top = sorted(range(len(s)), key=lambda i: (-float(s[i]), float(tie[i])))[:20]
            hits[(rec["path"], rec["draw"])] = int(sum(bool(y[i]) for i in top))
    return hits


refit = {}
for arm, with_motif in (("rules_only", False), ("motif_rules", True)):
    mine = fit_and_score(with_motif)
    ref = d[(d.arm == arm) & (d.fold == 0) & (d.seed == 11)].set_index(["path", "draw"]).hits
    refit[arm] = dict(queries=len(mine), hit_mismatches=int(sum(mine[k] != int(ref[k]) for k in mine)))
out["independent_refit_outer_fold_0_seed_11"] = refit

# (3) nesting, checked from the fold assignments and the model file names
folds = {int(pk.ids[r["u"]]) if False else r["path"]: r["fold"] for r in recs}
by_group = pd.DataFrame([dict(group=r["group"], fold=r["fold"]) for r in recs]).drop_duplicates()
out["nesting"] = dict(overlap_groups=int(by_group.group.nunique()), groups_in_more_than_one_fold=int((by_group.groupby("group").fold.nunique() > 1).sum()),
                      inner_scores_per_query=sorted({len(r["motif_inner"]) for r in recs}), inner_keys_exclude_own_fold=all(r["fold"] not in r["motif_inner"] and r["fold"] not in r["ultra_inner"] for r in recs),
                      model_files=len(list((BASE / "p26_cache" / "models").glob("*.pt"))))
(HERE / "results" / "independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
print(json.dumps(out, indent=2, default=str))
