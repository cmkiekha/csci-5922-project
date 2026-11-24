"""Independent recheck of the P25 development evaluation.

Written separately from p25_dev.py. It (1) recomputes every headline figure from the saved per-row file with its own
averaging and its own bootstrap (different seed, 20,000 resamples), and (2) reloads the saved frozen fusion, rebuilds the
development features with its own code, rescores, and compares hit counts row by row. It produces no new evaluation:
the same queries, the same frozen models.

Usage: python recheck_dev.py --base /path/to/motif_stage3
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
P25 = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

d = pd.read_csv(P25 / "results" / "dev_predictions.csv")
out = {}
dev, reserved, train = (set(int(i) for i in pk.ids[s]) for s in (pk.valid, pk.test, pk.train))
out["pathways"] = dict(n=int(d.path.nunique()), all_development=set(d.path) <= dev, any_reserved=bool(set(d.path) & reserved), any_training=bool(set(d.path) & train),
                       rows_per_arm=sorted(set(d.groupby("arm").size())))


def per_path(arm, cond):
    g = d[(d.arm == arm) & (d.condition == cond)]
    return g.groupby("path").recall.mean(), g.groupby("path").group.first()


def boot(diff, groups, n=20000, seed=777):
    rng = np.random.default_rng(seed)
    ids = np.unique(groups.values)
    sums = np.array([diff.values[groups.values == g].sum() for g in ids])
    counts = np.array([(groups.values == g).sum() for g in ids])
    pick = rng.integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return dict(difference=round(100 * float(diff.mean()), 3), low=round(100 * float(np.quantile(means, 0.025)), 3), high=round(100 * float(np.quantile(means, 0.975)), 3))


res = {}
for cond in ("hard", "clean"):
    base, groups = per_path("motif_alone", cond)
    res[f"{cond}: motif_alone recall"] = round(100 * float(base.mean()), 3)
    for arm in ("fusion", "fusion_motif_rules", "fusion_no_encoders", "linear_pointwise", "linear_pairwise"):
        a, _ = per_path(arm, cond)
        res[f"{cond}: {arm} minus motif_alone"] = boot(a - base, groups)
a, groups = per_path("linear_pairwise", "hard"); b, _ = per_path("linear_pointwise", "hard")
res["hard: linear_pairwise minus linear_pointwise"] = boot(a - b, groups)
out["recomputed"] = res
saved = pd.read_csv(P25 / "results" / "dev_summary.csv")
out["agreement_with_analysis_points"] = {
    f"{c}: {arm}": dict(recheck=res[f"{c}: {arm} minus motif_alone"]["difference"], analysis=round(100 * float(saved[(saved.condition == c) & (saved.arm == arm)].gain_over_motif.iloc[0]), 3))
    for c in ("hard", "clean") for arm in ("fusion", "fusion_motif_rules", "fusion_no_encoders", "linear_pointwise", "linear_pairwise")}

# sign test on pathways for the primary contrast (a different kind of check from the bootstrap)
a, groups = per_path("fusion", "hard"); base, _ = per_path("motif_alone", "hard")
diff = a - base
out["primary_by_pathway"] = dict(better=int((diff > 0).sum()), worse=int((diff < 0).sum()), equal=int((diff == 0).sum()))
by_group = diff.groupby(groups).mean()
out["primary_by_overlap_group"] = dict(groups=int(len(by_group)), better=int((by_group > 0).sum()), worse=int((by_group < 0).sum()), equal=int((by_group == 0).sum()))
from scipy.stats import binomtest  # noqa: E402
out["primary_by_overlap_group"]["two_sided_sign_test_p"] = float(binomtest(int((by_group > 0).sum()), int((by_group != 0).sum()), 0.5).pvalue)

# (2) rescore from the saved frozen fusion with independently written feature code
frozen = torch.load(BASE / "p25_cache" / "frozen_fusion.pt", weights_only=False)
motif = torch.load(BASE / "p23_cache" / "motif_dev_scores.pt", weights_only=False)


def z(x):
    x = np.asarray(x, float); s = x.std()
    return (x - x.mean()) / s if s > 0 else x * 0


def rankfrac(x, tie):
    order = sorted(range(len(x)), key=lambda i: (-float(x[i]), float(tie[i])))
    r = np.empty(len(x)); r[order] = np.arange(len(x)); return r / len(x)


def encoder(arm):
    s = torch.load(BASE / "p23_cache" / f"p23_{arm}_11.pt", map_location="cpu", weights_only=False)
    w = s["pred"]
    keys = list(w)
    def score(row):
        h = s["zc"][torch.as_tensor(np.asarray(row["clues"]), dtype=torch.long)].mean(0, keepdim=True)
        # the predictor is a small feed-forward network; apply its saved layers in order
        layers = sorted({k.rsplit(".", 1)[0] for k in keys}, key=lambda t: int(t.split(".")[0]) if t.split(".")[0].isdigit() else 0)
        for i, name in enumerate(layers):
            h = h @ w[name + ".weight"].T + w[name + ".bias"]
            if i < len(layers) - 1:
                h = torch.relu(h)
        t = s["zs"][torch.as_tensor(np.asarray(row["pool"]), dtype=torch.long)]
        return torch.nn.functional.cosine_similarity(h, t, dim=-1).numpy()
    return score, keys


enc, enc_keys = {}, {}
for arm in ("latent", "supervised"):
    enc[arm], enc_keys[arm] = encoder(arm)
out["predictor_layers"] = enc_keys["latent"]
ref = d[d.arm == "fusion"].set_index(["seed", "path", "draw", "condition"]).hits
mismatch = rows = 0
for cond in ("hard", "clean"):
    for draw in (110, 111, 112):
        for u in pk.valid:
            row = torch.load(BASE / "next_cache" / f"dev_{int(pk.ids[u])}_{draw}_{cond}.pt", map_location="cpu", weights_only=False)
            vis = np.flatnonzero(row["visible"]); cand = row["pool"][vis]; tie = pk.tie[cand]; y = row["target"][vis]
            lat, sup = enc["latent"](row)[vis], enc["supervised"](row)[vis]
            for seed in (11, 17, 31):
                m = motif[(seed, row["path"], draw, cond)][vis]
                cols = []
                for src in (m, row["vote"].astype(np.float32)[vis], row["walk"].astype(np.float32)[vis], lat, sup):
                    cols += [z(src), rankfrac(src, tie)]
                cols += [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(vis), float(len(vis)))]
                x = np.column_stack(cols)
                part = frozen["seeds"][seed]
                xt = torch.tensor((x - part["mu"]) / part["sd"], dtype=torch.float32)
                st = part["state"]
                s = (torch.relu(xt @ st["0.weight"].T + st["0.bias"]) @ st["2.weight"].T + st["2.bias"]).squeeze(-1).numpy()
                top = sorted(range(len(s)), key=lambda i: (-float(s[i]), float(tie[i])))[:20]
                rows += 1
                mismatch += int(sum(bool(y[i]) for i in top)) != int(ref[(seed, row["path"], draw, cond)])
out["rescored_from_saved_frozen_fusion"] = dict(rows=rows, hit_mismatches=int(mismatch))
(P25 / "results" / "dev_independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
print(json.dumps(out, indent=2, default=str))
