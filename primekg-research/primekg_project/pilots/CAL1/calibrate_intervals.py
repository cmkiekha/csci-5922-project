"""CAL1: estimated coverage of the project's paired group-bootstrap interval, by double bootstrap. See PLAN.md.

Reads committed per-query tables only. Usage: python calibrate_intervals.py PILOTS_DIR
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

pilots, out = Path(sys.argv[1]), Path(__file__).resolve().parent / "results"
OUTER, INNER, SEED = 4000, 1000, 20261122
KEYS = ["path", "group"]


def per_pathway(rows: pd.DataFrame) -> pd.Series:
    return rows.groupby(KEYS).recall.mean()


strict = pd.read_csv(pilots / "P26" / "results_strict" / "scores.csv.gz")
p27a = pd.read_csv(pilots / "P27a" / "results" / "scores.csv.gz")
p31 = pd.read_csv(pilots / "P31" / "results" / "query_scores.csv.gz")
ev = lambda kind: per_pathway(p27a[(p27a.arm == "evidence_by_clue") & (p27a.input == kind)])  # noqa: E731
sys31 = lambda s, kind: per_pathway(p31[(p31.system == s) & (p31.input == kind)])  # noqa: E731
CONTRASTS = {
    "1 network over learned rules (P26 strict)": per_pathway(strict[strict.arm == "motif_rules"]) - per_pathway(strict[strict.arm == "rules_only"]),
    "2 path evidence (P27a)": ev("hard") - per_pathway(p27a[(p27a.arm == "baseline") & (p27a.input == "hard")]),
    "3 wider list, hard (P31 B-A)": sys31("B", "hard") - ev("hard"),
    "4 wider list, clean (P31 B-A)": sys31("B", "clean") - ev("clean"),
    "5 refitted scorer (P31 C-B)": sys31("C", "hard") - sys31("B", "hard"),
}


def estimate(sums: np.ndarray, counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pathway mean and its group-linearised standard error, for arrays [..., groups]."""
    total, n, g = sums.sum(-1), counts.sum(-1), sums.shape[-1]
    theta = total / n
    resid = sums - theta[..., None] * counts
    return theta, np.sqrt(g / (g - 1) * (resid ** 2).sum(-1)) / n


rng, rows, wider = np.random.default_rng(SEED), [], []
LEVELS = (0.95, 0.96, 0.97, 0.98)  # the plan's fallback: percentile intervals at wider nominal levels
for name, v in CONTRASTS.items():
    assert len(v) == 746 and v.notna().all()
    g = v.index.get_level_values("group").to_numpy()
    ids, inv = np.unique(g, return_inverse=True)
    sums, counts, G = np.bincount(inv, weights=v.to_numpy()), np.bincount(inv).astype(float), len(ids)
    truth = sums.sum() / counts.sum()
    tq = stats.t.ppf(0.975, G - 1)
    hit = {m: np.zeros((OUTER, 2), bool) for m in ("percentile", "t with group SE", "basic", "bootstrap-t")}  # [covers, lower end above truth]
    rank = np.zeros(OUTER)  # where the truth falls in each pretend study's resampled means
    for b in range(OUTER):
        pick = rng.integers(0, G, G)
        s, c = sums[pick], counts[pick]
        theta, se = estimate(s, c)
        inner = rng.integers(0, G, (INNER, G))
        theta_i, se_i = estimate(s[inner], c[inner])
        lo, hi = np.quantile(theta_i, [0.025, 0.975])
        rank[b] = (theta_i <= truth).mean()
        t_lo, t_hi = np.quantile((theta_i - theta) / se_i, [0.025, 0.975])
        for m, (a, z) in {"percentile": (lo, hi), "t with group SE": (theta - tq * se, theta + tq * se), "basic": (2 * theta - hi, 2 * theta - lo),
                          "bootstrap-t": (theta - t_hi * se, theta - t_lo * se)}.items():
            hit[m][b] = (a <= truth <= z, a > truth)
    for m, h in hit.items():
        rows.append(dict(contrast=name, estimate_points=100 * truth, groups=G, method=m, coverage=100 * h[:, 0].mean(), lower_end_above_truth=100 * h[:, 1].mean(),
                         upper_end_below_truth=100 * (1 - h[:, 0].mean() - h[:, 1].mean())))
    wider += [dict(contrast=name, nominal=100 * level, coverage=100 * ((rank >= (1 - level) / 2) & (rank <= (1 + level) / 2)).mean(), lower_end_above_truth=100 * (rank < (1 - level) / 2).mean()) for level in LEVELS]
    print(name, "done", flush=True)
t = pd.DataFrame(rows)
t.to_csv(out / "calibration.csv", index=False)
order = ["percentile", "t with group SE", "basic", "bootstrap-t"]
worst = t.groupby("method").agg(lowest_coverage=("coverage", "min"), highest_lower_end_error=("lower_end_above_truth", "max")).loc[order]
ok = worst[(worst.lowest_coverage >= 94.0) & (worst.highest_lower_end_error <= 3.5)]
decision = dict(rule="simplest method with coverage >= 94.0% and lower-end error <= 3.5% on all five contrasts", worst_case_by_method=worst.round(2).to_dict("index"),
                method_kept=ok.index[0] if len(ok) else None, monte_carlo_error_points=round(100 * (0.95 * 0.05 / OUTER) ** 0.5, 2), outer=OUTER, inner=INNER, seed=SEED)
w = pd.DataFrame(wider)
w.to_csv(out / "wider_levels.csv", index=False)
floor = w.groupby("nominal").coverage.min()
decision["fallback_percentile_worst_case_coverage_by_nominal_level"] = floor.round(2).to_dict()
decision["fallback_smallest_nominal_level_with_95_coverage_on_all_contrasts"] = float(floor[floor >= 95.0].index.min()) if (floor >= 95.0).any() else None
(out / "decision.json").write_text(json.dumps(decision, indent=2))
print(w.round(2).to_string(index=False))
print(t.round(2).to_string(index=False))
print(json.dumps(decision, indent=2))
