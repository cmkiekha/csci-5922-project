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
  4. Estimate the mean gain and a percentile bootstrap interval over groups (the project's interval); apply each
     rule. A true gain of delta is imposed by shifting every pathway effect by a constant.
  Revised 20 November 2026 after review: the reserved design now matches the reserved group sizes (125 pathways
  in 94 groups; the first version drew 94 training groups and so simulated about 161 pathways), the interval is
  the percentile group bootstrap instead of a normal approximation, and the false-positive rate is reported.
  Revised 21 November 2026 after a second review: each probability now carries its Monte Carlo standard error, and
  the false-positive rate of the rule in use is set beside its nominal value. The rule is "the lower end of a
  two-sided 95% interval is above zero", whose nominal false-positive rate is 2.5% (not 5%). A simulated
  probability of 1.000 means every simulated study met the rule, not that detection is certain.
  Revised again on 21 November 2026 after a third review: pathway effects are centred over training pathways, but the
  reserved design samples training groups by size, which weights pathways differently. The expected simulated
  gain under "no improvement" was therefore not exactly zero. It is now computed for each design and removed,
  so that the false-positive rate describes the interval and not a shifted null. Both values are reported.

Limits: the noise models are existing contrasts (P25 fusion against MOTIF; one model against another; a small
increment), not the P27 contrast, which does not exist yet. Residuals are resampled from four draws per pathway.
Reserved pathways enter only through their number of pathways and overlap groups; no reserved label is read.

Usage: python power.py --base /path/to/motif_stage3 [--sims 4000]
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--base", type=Path, required=True); ap.add_argument("--sims", type=int, default=2000); ap.add_argument("--boots", type=int, default=1000)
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


def simulate(effect, resid, groups, design, n_draws, rng, sims, boots):
    """design=None: resample the training overlap groups as they are.
    design=array of group sizes: one simulated group per reserved group, of the same size, drawn from a training
    group at least that large, so the simulated study has 125 pathways in 94 groups like the reserved set.
    Interval: percentile bootstrap over groups, as the project's analysis does."""
    ids = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in ids]
    sizes = np.array([len(m) for m in members])
    est, low, high, npath = np.empty(sims), np.empty(sims), np.empty(sims), np.empty(sims)
    for s in range(sims):
        if design is None:
            chosen = [members[i] for i in rng.integers(0, len(ids), len(ids))]
        else:
            chosen = []
            for k in design:
                pool = np.flatnonzero(sizes >= k)
                chosen.append(rng.choice(members[pool[rng.integers(len(pool))]], k, replace=False))
        sums, counts = np.empty(len(chosen)), np.empty(len(chosen))
        for j, idx in enumerate(chosen):
            noise = resid[idx][np.arange(len(idx))[:, None], rng.integers(0, resid.shape[1], (len(idx), n_draws))].mean(1)
            sums[j], counts[j] = (effect[idx] + noise).sum(), len(idx)
        est[s], npath[s] = sums.sum() / counts.sum(), counts.sum()
        pick = rng.integers(0, len(chosen), (boots, len(chosen)))
        low[s], high[s] = np.quantile(sums[pick].sum(1) / counts[pick].sum(1), [0.025, 0.975])
    return est, low, high, float(npath.mean())


def design_mean(effect, groups, design):
    """Expected simulated gain when every pathway effect is left as centred over training pathways.
    Training design: zero up to the small bias of a ratio estimator. Reserved design: a group of size k is drawn
    uniformly from the training groups with at least k pathways, and k of its pathways are taken."""
    if design is None:
        return 0.0
    ids = np.unique(groups)
    sizes = np.array([(groups == g).sum() for g in ids])
    means = np.array([effect[groups == g].mean() for g in ids])
    return float(sum(k * means[sizes >= k].mean() for k in design) / sum(design))


rng = np.random.default_rng(20261120)
RES_SIZES = np.sort(np.unique(res_groups, return_counts=True)[1])[::-1]
SETTINGS = [("training folds", None, 4), ("reserved", RES_SIZES, 3), ("reserved", RES_SIZES, 10), ("reserved", RES_SIZES, 20)]
rows, comps = [], {}
for name, (a, b) in NOISE.items():
    effect, resid, groups, info = components(a, b)
    comps[name] = info
    for setting, design, n_draws in SETTINGS:
        est0, low0, high0, npath = simulate(effect, resid, groups, design, n_draws, rng, A.sims, A.boots)
        shift, seen = design_mean(effect, groups, design), float(est0.mean())
        uncentred_false_positive = float((low0 > 0).mean())
        est0, low0, high0 = est0 - shift, low0 - shift, high0 - shift
        for delta in DELTAS:
            est, low, high = est0 + delta, low0 + delta, high0 + delta
            sig = low > 0
            rows.append(dict(noise_model=name, setting=setting, groups=G_TRAIN if design is None else len(design), mean_pathways=round(npath, 1), draws_per_pathway=n_draws, true_gain=delta,
                             expected_null_gain_before_centring=shift, simulated_null_gain_before_centring=seen, false_positive_before_centring=uncentred_false_positive,
                             sd_of_estimate=float(est0.std()), mean_interval_half_width=float(((high0 - low0) / 2).mean()),
                             p_interval_above_zero=float(sig.mean()), p_interval_excludes_zero_either_side=float(((low > 0) | (high < 0)).mean()),
                             p_estimate_at_least_half_and_interval_above_zero=float((sig & (est >= 0.5)).mean()),
                             p_estimate_at_least_one_and_interval_above_zero=float((sig & (est >= 1.0)).mean()),
                             p_equivalence_within_half_point=float(((low > -0.5) & (high < 0.5)).mean())))
out = pd.DataFrame(rows)
out["mc_se_p_interval_above_zero"] = np.sqrt(out.p_interval_above_zero * (1 - out.p_interval_above_zero) / A.sims)
out.to_csv(HERE / "power_table.csv", index=False)
null = out[out.true_gain == 0.0]
calibration = dict(rule="lower end of the two-sided 95% percentile group-bootstrap interval is above zero", nominal_false_positive_rate=0.025,
                   nominal_rate_interval_excludes_zero_on_either_side=0.05, monte_carlo_se_at_nominal=float(np.sqrt(0.025 * 0.975 / A.sims)),
                   simulated=[dict(noise_model=r.noise_model, setting=r.setting, draws_per_pathway=int(r.draws_per_pathway), false_positive_rate=float(r.p_interval_above_zero), false_positive_rate_before_centring=float(r.false_positive_before_centring),
                                   expected_null_gain_before_centring=float(r.expected_null_gain_before_centring), simulated_null_gain_before_centring=float(r.simulated_null_gain_before_centring),
                                   monte_carlo_se=float(r.mc_se_p_interval_above_zero), excludes_zero_on_either_side=float(r.p_interval_excludes_zero_either_side)) for r in null.itertuples()],
                   range_of_simulated_false_positive_rates=[float(null.p_interval_above_zero.min()), float(null.p_interval_above_zero.max())])
(HERE / "power_inputs.json").write_text(json.dumps(dict(reserved_pathways=N_RES, reserved_overlap_groups=G_RES, training_overlap_groups=G_TRAIN, simulations_per_cell=A.sims, bootstrap_resamples=A.boots, reserved_group_sizes=[int(v) for v in RES_SIZES], seed=20261120, noise_models=comps, calibration=calibration), indent=2))
print(json.dumps(dict(reserved_pathways=N_RES, reserved_overlap_groups=G_RES, training_overlap_groups=G_TRAIN), indent=0))
print(pd.DataFrame(comps).T.round(3).to_string())
print("false-positive rate of the rule (nominal 2.5%):", [round(v, 4) for v in calibration["range_of_simulated_false_positive_rates"]], "Monte Carlo SE about", round(calibration["monte_carlo_se_at_nominal"], 4))
show = out[out.true_gain.isin([0.0, 0.5, 1.0])].copy()
show["noise"] = show.noise_model.str.slice(0, 16)
cols = ["noise", "setting", "mean_pathways", "draws_per_pathway", "true_gain", "sd_of_estimate", "p_interval_above_zero", "p_interval_excludes_zero_either_side", "p_estimate_at_least_half_and_interval_above_zero", "p_equivalence_within_half_point"]
print(show[cols].rename(columns={"p_interval_above_zero": "P(sig)", "p_interval_excludes_zero_either_side": "P(2-sided)", "p_estimate_at_least_half_and_interval_above_zero": "P(sig&>=0.5)", "p_equivalence_within_half_point": "P(equiv)", "draws_per_pathway": "draws", "mean_pathways": "paths", "sd_of_estimate": "sd"}).round(2).to_string(index=False))
