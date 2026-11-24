"""Independent recheck of P25 Stage A headline numbers.

Written separately from p25.py's analysis: different top-20 code, different macro-averaging code,
own re-implementation of the rules. Reads only saved outputs.

Usage: python recheck.py --base /path/to/motif_stage3
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd, torch

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
P25 = Path(__file__).resolve().parent
P24 = P25.parent / "P24"
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

feats = torch.load(BASE / "p25_cache" / "features.pt", weights_only=False)
enc = torch.load(BASE / "p25_cache" / "encoder_scores.pt", weights_only=False)
SEEDS = [11, 17, 31]


def top20_hits(score, tie, y):
    # sort by (-score, tie) using a structured sort rather than lexsort
    idx = sorted(range(len(score)), key=lambda i: (-float(score[i]), float(tie[i])))[:20]
    return int(sum(bool(y[i]) for i in idx))


def macro(df, col="recall"):
    # mean over draws within pathway and seed, mean over pathways within seed, mean over seeds
    return df.groupby(["seed", "path"])[col].mean().groupby(level="seed").mean().mean()


def z(x):
    x = np.asarray(x, float); s = x.std()
    return (x - x.mean()) / s if s > 0 else x * 0


out = {}
train_ids = set(int(i) for i in pk.ids[pk.train]); held = set(int(i) for i in pk.ids[pk.valid]) | set(int(i) for i in pk.ids[pk.test])
paths = {f["path"] for f in feats}
out["pathways"] = dict(n=len(paths), all_training=paths <= train_ids, any_dev_or_reserved=bool(paths & held), queries=len(feats))

# 1. MOTIF alone and oracle against P24's saved per-row hit counts
ref = pd.read_csv(P24 / "results" / "scores.csv")
ref = ref[ref.model == "standard"].set_index(["condition", "seed", "path", "draw"]).hits
rows, mism_motif, mism_oracle, mism_five = [], 0, 0, 0
for f in feats:
    vis = np.flatnonzero(f["visible"]); tie = pk.tie[f["pool"][vis]]; y = f["target"][vis]
    rank1 = f["plausibility"].astype(float) + 1
    w = rank1 / rank1.sum()
    for k, seed in enumerate(SEEDS):
        zs = np.stack([z(f["subsets"][i][k][vis]) for i in range(5)])
        h_motif = top20_hits(f["motif"][k][vis], tie, y)
        h_oracle = top20_hits(f["subsets"][f["replaced"]][k][vis], tie, y)
        mism_motif += h_motif != ref[("four_plus_x", seed, f["path"], f["draw"])]
        mism_oracle += h_oracle != ref[("four_fixed", seed, f["path"], f["draw"])]
        rows.append(dict(condition="hard", seed=seed, path=f["path"], draw=f["draw"], den=f["den"], five_input=h_motif, oracle=h_oracle,
                         drop_least_plausible=top20_hits(zs[int(np.argmax(rank1))], tie, y), minimum=top20_hits(zs.min(0), tie, y),
                         equal_average=top20_hits(zs.mean(0), tie, y), plausibility_weighted=top20_hits((w[:, None] * zs).sum(0), tie, y),
                         latent=top20_hits(enc["latent"][(f["u"], f["draw"])][vis], tie, y), supervised=top20_hits(enc["supervised"][(f["u"], f["draw"])][vis], tie, y)))
    cl = f["clean"]
    if cl is None:
        continue
    vis = np.flatnonzero(cl["visible"]); tie = pk.tie[cl["pool"][vis]]; y = cl["target"][vis]
    rank1 = cl["plausibility"].astype(float) + 1
    w = rank1 / rank1.sum()
    for k, seed in enumerate(SEEDS):
        zs = np.stack([z(cl["subsets"][i][k][vis]) for i in range(5)])
        h5 = top20_hits(cl["five"][k][vis], tie, y)
        mism_five += h5 != ref[("five_fixed", seed, f["path"], f["draw"])]
        rows.append(dict(condition="all_genuine", seed=seed, path=f["path"], draw=f["draw"], den=cl["den"], five_input=h5,
                         drop_least_plausible=top20_hits(zs[int(np.argmax(rank1))], tie, y), minimum=top20_hits(zs.min(0), tie, y),
                         equal_average=top20_hits(zs.mean(0), tie, y), plausibility_weighted=top20_hits((w[:, None] * zs).sum(0), tie, y)))
d = pd.DataFrame(rows)
out["hit_mismatches_vs_p24"] = dict(motif_four_plus_x=int(mism_motif), oracle_vs_four_fixed=int(mism_oracle), five_fixed=int(mism_five), rows_checked=int((d.condition == "hard").sum()))
for cond in ("hard", "all_genuine"):
    g = d[d.condition == cond]
    res = {}
    for col in ("five_input", "oracle", "drop_least_plausible", "minimum", "equal_average", "plausibility_weighted", "latent", "supervised"):
        if col in g and g[col].notna().any():
            res[col] = round(100 * macro(g.assign(recall=g[col] / g.den)), 3)
    out[f"recall_{cond}"] = res

# 2. compare with the analysis outputs
s = pd.read_csv(P25 / "results" / "input_rule_summary.csv")
cmp = {}
for cond in ("hard", "all_genuine"):
    for rule, mine in out[f"recall_{cond}"].items():
        hit = s[(s.condition == cond) & (s.rule == rule)]
        if len(hit):
            cmp[f"{cond}:{rule}"] = dict(recheck=mine, analysis=round(100 * float(hit.recall.iloc[0]), 3))
out["rule_recall_agreement"] = cmp
out["max_abs_disagreement_points"] = max(abs(v["recheck"] - v["analysis"]) for v in cmp.values())

# 3. fusion: recompute macro recall from the saved per-row file with separate averaging code
fs = pd.read_csv(P25 / "results" / "fusion_scores.csv.gz")
summ = pd.read_csv(P25 / "results" / "fusion_summary.csv")
fus = {}
for (m, s_), g in fs.groupby(["method", "feature_set"]):
    mine = round(100 * macro(g), 3)
    hit = summ[(summ.method == m) & (summ.feature_set == s_)]
    fus[f"{m}:{s_}"] = dict(recheck=mine, analysis=None if not len(hit) else round(100 * float(hit.recall.iloc[0]), 3))
out["fusion_recall"] = fus
out["fusion_rows_per_cell"] = sorted(set(fs.groupby(["method", "feature_set"]).size()))

# 4. one independent refit: plain logistic regression on features rebuilt here, seed 11, fold 0
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def rankfrac(x, tie):
    order = sorted(range(len(x)), key=lambda i: (-float(x[i]), float(tie[i])))
    r = np.empty(len(x)); r[order] = np.arange(len(x)); return r / len(x)


def table(f, k=0):
    vis = np.flatnonzero(f["visible"]); cand = f["pool"][vis]; tie = pk.tie[cand]; key = (f["u"], f["draw"])
    cols = []
    for src in (f["motif"][k], f["vote"], f["walk"], enc["latent"][key], enc["supervised"][key]):
        cols += [z(src[vis]), rankfrac(src[vis], tie)]
    cols += [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(vis), float(len(vis)))]
    return np.column_stack(cols), f["target"][vis], tie


tr = [table(f) for f in feats if f["fold"] != 0]
sc = StandardScaler().fit(np.vstack([t[0] for t in tr]))
lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(np.vstack([t[0] for t in tr])), np.concatenate([t[1] for t in tr]))
got = []
for f in feats:
    if f["fold"] != 0:
        continue
    x, y, tie = table(f)
    got.append(dict(path=f["path"], draw=f["draw"], hits=top20_hits(lr.decision_function(sc.transform(x)), tie, y)))
got = pd.DataFrame(got).merge(fs[(fs.method == "linear_pointwise") & (fs.feature_set == "full") & (fs.seed == 11) & (fs.fold == 0)], on=["path", "draw"], suffixes=("", "_saved"))
out["independent_refit_linear_pointwise_seed11_fold0"] = dict(queries=len(got), hit_mismatches=int((got.hits != got.hits_saved).sum()))
print(json.dumps(out, indent=2, default=str))
(P25 / "results" / "independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
