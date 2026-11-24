"""Independent recheck of P26 amendment 1. Written separately from p26_strict.py.

(1) Recomputes the headline figures from the saved per-row file with its own averaging and its own bootstrap
    (different seed, 20,000 resamples), including the change in the primary contrast between the two policies.
(2) Recomputes the networks' own hits from the saved scores with a separately written top-20, and refits the two
    primary combiner arms for one outer fold and seed with a separately written training loop.
(3) Audits the evidence policy with separately written masking code: for every saved record the number of deleted
    pathway records is what the policy requires, and for a random sample the saved candidate list and rule scores
    are exactly those computed from the reduced records (and differ from the lenient ones where expected).
(4) Checks which folds each saved file holds, so that no query was scored by a model that saw its fold.

Usage: python recheck_strict.py --base /path/to/motif_stage3
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy import sparse
from torch import nn
import torch.nn.functional as F

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
HERE = Path(__file__).resolve().parent
_argv, sys.argv = sys.argv, ["p24.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(HERE.parent / "P24"))
import p24  # noqa: E402  (used only for the shared rule code and the saved clue draws)
sys.argv = _argv
pk, rule_scores = p24.pk, p24.n.old.fixed_scores

RES, CACHE = HERE / "results_strict", BASE / "p26_cache" / "strict"
d = pd.read_csv(RES / "scores.csv.gz")
old = pd.read_csv(HERE / "results" / "scores.csv.gz")
out = {}
train, dev, reserved = (set(int(i) for i in pk.ids[s]) for s in (pk.train, pk.valid, pk.test))
out["pathways"] = dict(n=int(d.path.nunique()), all_training=set(d.path) <= train, any_development_or_reserved=bool(set(d.path) & (dev | reserved)), rows_per_arm=sorted(set(int(v) for v in d.groupby("arm").size())))


# ---------------------------------------------------------------- (1) headline figures
def per_path(frame, arm):
    g = frame[frame.arm == arm]
    return g.groupby("path").recall.mean(), g.groupby("path").group.first()


def boot(diff, groups, n=20000, seed=5151):
    diff, g = np.asarray(diff, float), np.asarray(groups)
    ids = np.unique(g)
    sums = np.array([diff[g == i].sum() for i in ids])
    counts = np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return dict(difference=round(100 * float(diff.mean()), 3), low=round(100 * float(np.quantile(means, 0.025)), 3), high=round(100 * float(np.quantile(means, 0.975)), 3))


def contrast(frame, a, b):
    (x, groups), (y, _) = per_path(frame, a), per_path(frame, b)
    return boot((x - y).values, groups.values)


out["recall_strict"] = {a: round(100 * float(per_path(d, a)[0].mean()), 3) for a in sorted(d.arm.unique())}
pairs = [("motif_rules", "rules_only"), ("motif_rules", "motif_alone"), ("ultra_rules", "rules_only"), ("ultra_rules", "ultra_alone"), ("motif_alone", "ultra_alone"), ("motif_rules", "ultra_rules"), ("loss_pairwise", "loss_pointwise")]
saved = pd.read_csv(RES / "contrasts.csv").set_index(["left", "right"])
agree = {}
for a, b in pairs:
    mine = contrast(d, a, b)
    theirs = [round(100 * float(saved.loc[(a, b), k]), 3) for k in ("difference", "low", "high")]
    agree[f"{a} minus {b}"] = dict(recheck=[mine["difference"], mine["low"], mine["high"]], analysis=theirs, estimate_matches=abs(mine["difference"] - theirs[0]) < 0.002,
                                   interval_within_a_tenth=bool(abs(mine["low"] - theirs[1]) < 0.1 and abs(mine["high"] - theirs[2]) < 0.1))
out["contrasts"] = agree
(x, groups), (y, _) = per_path(d, "motif_rules"), per_path(d, "rules_only")
(x0, _), (y0, _) = per_path(old, "motif_rules"), per_path(old, "rules_only")
change = boot(((x - y) - (x0 - y0)).values, groups.values)
policy = pd.read_csv(RES / "policy_comparison.csv").set_index("quantity")
out["change_in_primary_strict_minus_lenient"] = dict(recheck=change, analysis=[round(100 * float(policy.loc["motif_rules minus rules_only", k]), 3) for k in ("difference", "low", "high")])
arm_change = {}
for a in ("motif_alone", "ultra_alone", "rules_only", "motif_rules", "ultra_rules"):
    (s, g), (l, _) = per_path(d, a), per_path(old, a)
    arm_change[a] = dict(recheck=boot((s - l).values, g.values), analysis=round(100 * float(policy.loc[a, "difference"]), 3))
out["arm_change_strict_minus_lenient"] = arm_change

# ---------------------------------------------------------------- saved records
folds_of_group = {}
order = sorted(np.unique(pk.groups[pk.train]), key=lambda g: hashlib.sha256(f"P24-fold:{int(g)}".encode()).hexdigest())
for position, g in enumerate(order):
    folds_of_group[int(g)] = position % 5
fold_of = {int(u): folds_of_group[int(pk.groups[u])] for u in pk.train}
files = sorted(CACHE.glob("records_strict-v1_held*.pt"))
records, layout = {}, []
for f in files:
    held = tuple(int(v) for v in f.stem.split("held")[1].split("-"))
    saved_file = torch.load(f, weights_only=False)
    records[held] = saved_file["records"]
    present = sorted({r["fold"] for r in records[held]})
    layout.append(dict(held=list(held), queries=len(records[held]), folds_present=present, expected=4 * sum(1 for u in pk.train if fold_of[int(u)] in held),
                       fold_labels_match_independent_assignment=all(fold_of[int(r["u"])] == r["fold"] for r in records[held])))
out["saved_files"] = dict(files=len(files), every_file_holds_exactly_its_held_out_folds=all(tuple(x["folds_present"]) == tuple(x["held"]) and x["queries"] == x["expected"] and x["fold_labels_match_independent_assignment"] for x in layout),
                          single_fold_files=sum(len(x["held"]) == 1 for x in layout), two_fold_files=sum(len(x["held"]) == 2 for x in layout), total_records=sum(x["queries"] for x in layout))


# ---------------------------------------------------------------- (2) hits recomputed, combiner refitted
def top20_hits(score, rec):
    vis = [i for i in range(len(rec["pool"])) if rec["visible"][i]]
    best = sorted(vis, key=lambda i: (-float(score[i]), float(pk.tie[rec["pool"][i]])))[:20]
    return int(sum(bool(rec["target"][i]) for i in best))


mismatch = dict(motif_alone=0, ultra_alone=0)
rows_checked = 0
for arm, key in (("motif_alone", "motif"), ("ultra_alone", "ultra")):
    ref = d[d.arm == arm].set_index(["seed", "path", "draw"]).hits
    for o in range(5):
        for rec in records[(o,)]:
            for k, seed in enumerate((11, 17, 31)):
                rows_checked += 1
                mismatch[arm] += int(top20_hits(rec[key][k], rec) != int(ref[(seed, rec["path"], rec["draw"])]))
out["network_hits_recomputed"] = dict(rows=rows_checked, mismatches=mismatch)


def z(v):
    v = np.asarray(v, float); s = v.std()
    return (v - v.mean()) / s if s > 0 else v * 0


def rankfrac(v, tie):
    ordering = sorted(range(len(v)), key=lambda i: (-float(v[i]), float(tie[i])))
    r = np.empty(len(v)); r[ordering] = np.arange(len(v)); return r / len(v)


def table(rec, with_motif):
    vis = np.flatnonzero(rec["visible"]); tie = pk.tie[rec["pool"][vis]]
    cols = []
    for s in ([rec["motif"][0]] if with_motif else []) + [rec["vote"], rec["walk"]]:
        cols += [z(s[vis]), rankfrac(s[vis], tie)]
    return np.column_stack(cols), rec["target"][vis], tie


def fit_and_score(with_motif, o=0, seed=11):
    xs, ys, spans, a = [], [], [], 0
    for j in range(5):
        if j == o:
            continue
        for rec in records[tuple(sorted((j, o)))]:  # fold j, scored with folds j and o both held out and deleted
            if rec["fold"] == j:
                x, y, _ = table(rec, with_motif); xs.append(x); ys.append(y); spans.append((a, a + len(y))); a += len(y)
    xtr, ytr = np.vstack(xs), np.concatenate(ys)
    torch.manual_seed(seed)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    X, Y = torch.tensor((xtr - mu) / sd, dtype=torch.float32), torch.tensor(ytr, dtype=torch.bool)
    net = nn.Sequential(nn.Linear(X.shape[1], 16), nn.ReLU(), nn.Linear(16, 1))
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=1e-4)
    usable = [(i, j) for i, j in spans if Y[i:j].any() and (~Y[i:j]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(15):
        ordering = rng.permutation(len(usable))
        for start in range(0, len(ordering), 64):
            chunk = ordering[start:start + 64]
            total = 0.0
            for q in chunk:
                i, j = usable[q]
                s = net(X[i:j]).squeeze(-1)
                total = total + F.softplus(s[~Y[i:j]][None, :] - s[Y[i:j]][:, None]).mean()
            opt.zero_grad(); (total / len(chunk)).backward(); opt.step()
    hits = {}
    for rec in records[(o,)]:
        x, y, tie = table(rec, with_motif)
        s = net(torch.tensor((x - mu) / sd, dtype=torch.float32)).squeeze(-1).detach().numpy()
        best = sorted(range(len(s)), key=lambda i: (-float(s[i]), float(tie[i])))[:20]
        hits[(rec["path"], rec["draw"])] = int(sum(bool(y[i]) for i in best))
    return hits


refit = {}
for arm, with_motif in (("rules_only", False), ("motif_rules", True)):
    mine = fit_and_score(with_motif)
    ref = d[(d.arm == arm) & (d.fold == 0) & (d.seed == 11)].set_index(["path", "draw"]).hits
    refit[arm] = dict(queries=len(mine), hit_mismatches=int(sum(mine[k] != int(ref[k]) for k in mine)))
out["independent_refit_outer_fold_0_seed_11"] = refit

# ---------------------------------------------------------------- (3) evidence policy audit
train_folds = np.array([fold_of[int(u)] for u in pk.train])
train_groups = pk.groups[pk.train]


def reduced(u, held):
    """Separately written: zero the membership rows of the query's group and of every pathway in a held-out fold."""
    drop = (train_groups == pk.groups[u]) | np.isin(train_folds, held)
    return (sparse.diags((~drop).astype(float)) @ pk.mem_train).tocsr(), int(drop.sum())


wrong_counts = 0
for held, recs in records.items():
    expected = {}
    for rec in recs:
        g = int(pk.groups[rec["u"]])
        if g not in expected:
            expected[g] = int(((train_groups == g) | np.isin(train_folds, held)).sum())
        wrong_counts += int(rec["deleted_rows"] != expected[g])
clues = {(int(q["u"]), int(q["draw"])): q for q in p24.load_rules()}
flat = [(held, rec) for held, recs in records.items() for rec in recs]
rng = np.random.default_rng(77)
sample = [flat[i] for i in rng.choice(len(flat), 150, replace=False)]
audit = dict(sampled=len(sample), list_equals_reduced_records=0, rule_scores_equal_reduced_records=0, list_differs_from_lenient=0, held_out_records_in_reduced_matrix=0)
for held, rec in sample:
    q = clues[(int(rec["u"]), int(rec["draw"]))]
    m, _ = reduced(rec["u"], held)
    audit["held_out_records_in_reduced_matrix"] += int(m[np.isin(train_folds, held)].nnz)
    base = rule_scores(q["context"], m, "hard")
    audit["list_equals_reduced_records"] += int(np.array_equal(base["pool"], rec["pool"]))
    audit["rule_scores_equal_reduced_records"] += int(np.array_equal(base["pool"], rec["pool"]) and np.allclose(base["vote"][rec["pool"]], rec["vote"]) and np.allclose(base["walk"][rec["pool"]], rec["walk"]))
    audit["list_differs_from_lenient"] += int(not np.array_equal(rec["pool"], q["pool_hard"]))
out["evidence_policy_audit"] = dict(records_checked_for_deleted_count=len(flat), records_with_wrong_deleted_count=wrong_counts, **audit)

out["passed"] = bool(out["pathways"]["all_training"] and not out["pathways"]["any_development_or_reserved"]
                     and all(v["estimate_matches"] and v["interval_within_a_tenth"] for v in agree.values())
                     and out["saved_files"]["every_file_holds_exactly_its_held_out_folds"] and out["saved_files"]["files"] == 15
                     and sum(mismatch.values()) == 0 and all(v["hit_mismatches"] == 0 for v in refit.values())
                     and wrong_counts == 0 and audit["list_equals_reduced_records"] == audit["sampled"] and audit["rule_scores_equal_reduced_records"] == audit["sampled"]
                     and audit["held_out_records_in_reduced_matrix"] == 0)
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
print(json.dumps(out, indent=2, default=str))
