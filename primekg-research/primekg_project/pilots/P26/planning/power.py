"""P26 Stage 0: versioned power and clue-draw calculation. Planning only; it scores nothing new.

Question: with the analysis the project actually uses (pathway-average Recall@20, paired differences,
overlap groups as the independent units), how often would each decision rule be met for a true gain of a given size?

Method (semi-parametric, training pathways only):
  1. Take a saved training-fold contrast as the noise model: per pathway and clue draw, the paired difference
     in recall averaged over seeds.
  2. Split each pathway's differences into a pathway effect and clue-draw residuals. Shrink the pathway
     effects so their variance equals the estimated between-pathway variance (the raw means also contain draw noise).
  3. Simulate a study: resample whole overlap groups with replacement up to the target number of groups; for each
     pathway draw D residuals (with replacement, inflated for the degrees of freedom lost) and average them.
  4. Estimate the mean gain and a group-clustered standard error; apply each rule. A true gain of delta is
     imposed by shifting every pathway effect by a constant.

Limits: the noise models are existing contrasts (P25 fusion against MOTIF; one model against another; a small
increment), not the P27 contrast, which does not exist yet. Residuals are resampled from four draws per pathway.
The interval is a normal approximation with clustered standard error, not the project's percentile bootstrap.
Reserved pathways enter only through their number of pathways and overlap groups; no reserved label is read.

Usage: python power.py --base /path/to/motif_stage3 [--sims 4000]
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--base", type=Path, required=True); ap.add_argument("--sims", type=int, default=4000)
A = ap.parse_args(); BASE = A.base.resolve(); HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "data"), str(BASE / "data" / "pilot"), str(BASE / "legacy")]
import common as pk  # noqa: E402

P25 = HERE.parents[1] / "P25" / "results"
tr = pd.read_csv(P25 / "fusion_scores.csv.gz")
pick = lambda m, f: tr[(tr.method == m) & (tr.feature_set == f)]  # noqa: E731
NOISE = {"fusion minus MOTIF alone": (pick("mlp_pairwise", "full"), tr[tr.method == "motif_alone"]),
         "one model minus another (small network minus linear pairwise)": (pick("mlp_pairwise", "full"), pick("linear_pairwise", "full")),
         "a small increment (fusion with minus without encoder features)": (pick("mlp_pairwise", "full"), pick("mlp_pairwise", "no_encoders"))}
res_groups = pk.groups[pk.test]
N_RES, G_RES = int(len(res_groups)), int(len(np.unique(res_groups)))
G_TRAIN = int(len(np.unique(pk.groups[pk.train])))
SETTINGS = [("training folds", G_TRAIN, 4), ("reserved", G_RES, 3), ("reserved", G_RES, 10), ("reserved", G_RES, 20)]
DELTAS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5]


def components(a, b):
    key = ["seed", "path", "group", "draw"]
    d = (a.set_index(key).recall - b.set_index(key).recall).groupby(["path", "group", "draw"]).mean().unstack("draw") * 100
    means, s2 = d.mean(axis=1), d.var(axis=1, ddof=1)
    between = max(means.var(ddof=1) - s2.mean() / d.shape[1], 0.0)
    shrink = np.sqrt(between / means.var(ddof=1)) if means.var(ddof=1) > 0 else 0.0
    effect = (means - means.mean()) * shrink                       # centred pathway effects, variance = between
    resid = d.sub(means, axis=0).to_numpy() * np.sqrt(d.shape[1] / (d.shape[1] - 1))
    groups = d.index.get_level_values("group").to_numpy()
    return effect.to_numpy(), resid, groups, dict(between_sd=float(np.sqrt(between)), draw_sd=float(np.sqrt(s2.mean())), share_between=float(between / (between + s2.mean())), observed_gain=float(means.mean()))


def simulate(effect, resid, groups, n_groups, n_draws, rng, sims):
    ids = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in ids]
    est, se = np.empty(sims), np.empty(sims)
    for s in range(sims):
        chosen = rng.integers(0, len(ids), n_groups)
        sums, counts = np.empty(n_groups), np.empty(n_groups)
        for j, gi in enumerate(chosen):
            idx = members[gi]
            noise = resid[idx][np.arange(len(idx))[:, None], rng.integers(0, resid.shape[1], (len(idx), n_draws))].mean(1)
            y = effect[idx] + noise
            sums[j], counts[j] = y.sum(), len(idx)
        m = sums.sum() / counts.sum()
        est[s] = m
        se[s] = np.sqrt(n_groups / (n_groups - 1) * ((sums - m * counts) ** 2).sum()) / counts.sum()
    return est, se


rng = np.random.default_rng(20261120)
rows, comps = [], {}
for name, (a, b) in NOISE.items():
    effect, resid, groups, info = components(a, b)
    comps[name] = info
    for setting, n_groups, n_draws in SETTINGS:
        est0, se = simulate(effect, resid, groups, n_groups, n_draws, rng, A.sims)
        for delta in DELTAS:
            est = est0 + delta
            sig = est - 1.96 * se > 0
            rows.append(dict(noise_model=name, setting=setting, groups=n_groups, draws_per_pathway=n_draws, true_gain=delta, mean_se=float(se.mean()),
                             p_interval_above_zero=float(sig.mean()), p_estimate_at_least_half_and_interval_above_zero=float((sig & (est >= 0.5)).mean()),
                             p_estimate_at_least_one_and_interval_above_zero=float((sig & (est >= 1.0)).mean()),
                             p_equivalence_within_half_point=float(((est - 1.96 * se > -0.5) & (est + 1.96 * se < 0.5)).mean())))
out = pd.DataFrame(rows)
out.to_csv(HERE / "power_table.csv", index=False)
(HERE / "power_inputs.json").write_text(json.dumps(dict(reserved_pathways=N_RES, reserved_overlap_groups=G_RES, training_overlap_groups=G_TRAIN, simulations_per_cell=A.sims, seed=20261120, noise_models=comps), indent=2))
print(json.dumps(dict(reserved_pathways=N_RES, reserved_overlap_groups=G_RES, training_overlap_groups=G_TRAIN), indent=0))
print(pd.DataFrame(comps).T.round(3).to_string())
show = out[out.true_gain.isin([0.0, 0.5, 1.0, 1.5])].copy()
show["noise"] = show.noise_model.str.slice(0, 22)
cols = ["noise", "setting", "draws_per_pathway", "true_gain", "mean_se", "p_interval_above_zero", "p_estimate_at_least_half_and_interval_above_zero", "p_estimate_at_least_one_and_interval_above_zero", "p_equivalence_within_half_point"]
print(show[cols].rename(columns={"p_interval_above_zero": "P(sig)", "p_estimate_at_least_half_and_interval_above_zero": "P(sig&>=0.5)", "p_estimate_at_least_one_and_interval_above_zero": "P(sig&>=1.0)", "p_equivalence_within_half_point": "P(equiv)", "draws_per_pathway": "draws"}).round(2).to_string(index=False))
