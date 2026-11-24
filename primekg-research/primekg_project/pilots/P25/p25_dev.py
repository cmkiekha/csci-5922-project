"""P25 development evaluation: the frozen score fusion against MOTIF alone. Runs ONCE.

See DEV_EVALUATION_PLAN.md and protocol_dev.json. Commands (in this order, or `all`):
  selftest  training pathways only: the feature and fitting code here reproduce Stage A exactly
  evaluate  fit on all training pathways (out-of-fold features), score the 134 development pathways once
  analyze   declared primary contrast and decision, declared secondary contrasts

Usage: python p25_dev.py --base /path/to/motif_stage3 COMMAND
The 125 reserved pathways are never read.
"""
from pathlib import Path
import argparse
import json
import sys
import time

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["selftest", "evaluate", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p25.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P))
import p25  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import lightgbm as lgb  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

p24, p23, c, pk = p25.p24, p25.p23, p25.c, p25.pk
SEEDS, OUT, WORK = p25.SEEDS, p25.OUT, p25.WORK
DRAWS = (110, 111, 112)
CONDITIONS = ("hard", "clean")
COLUMNS = dict(p25.FEATURE_SETS, motif_rules=[0, 1, 2, 3, 4, 5])
# arm name -> (method, feature set). The first is the frozen choice of Stage A and the only one that bears on the decision.
ARMS = {"fusion": ("mlp_pairwise", "full"),
        "fusion_no_encoders": ("mlp_pairwise", "no_encoders"),
        "fusion_shuffled_encoders": ("mlp_pairwise", "shuffled_encoders"),
        "fusion_motif_rules": ("mlp_pairwise", "motif_rules"),
        "linear_pointwise": ("linear_pointwise", "full"),
        "linear_pairwise": ("linear_pairwise", "full"),
        "gbdt_pointwise": ("gbdt_pointwise", "full"),
        "gbdt_lambdarank": ("gbdt_lambdarank", "full")}


# ----------------------------------------------------------------------------
# Features and fitting: same definitions as Stage A, proven equal by `selftest`
# ----------------------------------------------------------------------------
def query_features(motif, vote, walk, latent, supervised, cand, shuffle_key):
    """13 features for the visible candidates of one query, and the same table with encoder columns shuffled."""
    tie = pk.tie[cand]
    cols = [p25.zscore(motif), p25.rank_fraction(motif, tie)]
    for source in (vote, walk, latent, supervised):
        cols += [p25.zscore(source), p25.rank_fraction(source, tie)]
    cols += [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(cand), float(len(cand)))]
    x = np.column_stack(cols)
    xs = x.copy()
    xs[:, p25.ENCODER_COLUMNS] = x[np.random.default_rng(shuffle_key).permutation(len(cand))][:, p25.ENCODER_COLUMNS]
    return x, xs


def fit_pairwise(xtr, ytr, spans, hidden, lr, seed):
    """Project pairwise loss; identical to p25.fit_pairwise but returns the fitted parts so they can be saved."""
    torch.manual_seed(seed)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    x = torch.tensor((xtr - mu) / sd, dtype=torch.float32)
    y = torch.tensor(ytr, dtype=torch.bool)
    d = x.shape[1]
    model = nn.Linear(d, 1) if not hidden else nn.Sequential(nn.Linear(d, hidden), nn.ReLU(), nn.Linear(hidden, 1))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    usable = [(a, b) for a, b in spans if y[a:b].any() and (~y[a:b]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(15):
        order = rng.permutation(len(usable))
        for i in range(0, len(order), 64):
            loss = 0.0
            batch = order[i:i + 64]
            for j in batch:
                a, b = usable[j]
                s = model(x[a:b]).squeeze(-1)
                loss = loss + F.softplus(s[~y[a:b]][None, :] - s[y[a:b]][:, None]).mean()
            opt.zero_grad()
            (loss / len(batch)).backward()
            opt.step()
    predict = lambda xte: model(torch.tensor((xte - mu) / sd, dtype=torch.float32)).squeeze(-1).detach().numpy()  # noqa: E731
    return predict, dict(state={k: v.clone() for k, v in model.state_dict().items()}, mu=mu, sd=sd, hidden=hidden)


def fit_method(method, xtr, ytr, sizes, seed):
    """Fixed settings of Stage A. Returns (predict function, saved parts or None)."""
    spans, a = [], 0
    for s in sizes:
        spans.append((a, a + s))
        a += s
    if method == "linear_pointwise":
        scaler = StandardScaler().fit(xtr)
        model = LogisticRegression(C=1.0, max_iter=2000).fit(scaler.transform(xtr), ytr)
        return (lambda xte: model.decision_function(scaler.transform(xte))), None
    if method == "gbdt_pointwise":
        model = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=50, colsample_bytree=0.8, random_state=seed, n_jobs=1, verbose=-1).fit(xtr, ytr)
        return (lambda xte: model.predict_proba(xte)[:, 1]), None
    if method == "gbdt_lambdarank":
        model = lgb.LGBMRanker(objective="lambdarank", n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=50, colsample_bytree=0.8, random_state=seed, n_jobs=1, verbose=-1,
                               lambdarank_truncation_level=20).fit(xtr, ytr.astype(int), group=sizes)
        return (lambda xte: model.predict(xte)), None
    if method == "linear_pairwise":
        return fit_pairwise(xtr, ytr, spans, 0, 0.01, seed)
    if method == "mlp_pairwise":
        return fit_pairwise(xtr, ytr, spans, 16, 0.003, seed)
    raise ValueError(method)


def training_rows(tab, k, feature_set, keep):
    meta = [m for m in tab["meta"] if keep(m)]
    rows = np.concatenate([np.arange(m["start"], m["stop"]) for m in meta])
    x = (tab["xs"] if feature_set == "shuffled_encoders" else tab["x"])[k][:, COLUMNS[feature_set]]
    return x[rows], tab["y"][rows], [m["stop"] - m["start"] for m in meta]


# ----------------------------------------------------------------------------
# selftest: training pathways only
# ----------------------------------------------------------------------------
def selftest():
    torch.set_num_threads(1)
    tab = p25.build_tables()
    feats = torch.load(WORK / "features.pt", weights_only=False)
    enc = torch.load(WORK / "encoder_scores.pt", weights_only=False)
    worst = 0.0
    for m, f in zip(tab["meta"], feats):
        vis = np.flatnonzero(f["visible"])
        key = (f["u"], f["draw"])
        x, xs = query_features(f["motif"][0][vis], f["vote"][vis], f["walk"][vis], enc["latent"][key][vis], enc["supervised"][key][vis], f["pool"][vis], [2525, f["path"], f["draw"]])
        worst = max(worst, float(np.abs(x - tab["x"][0][m["start"]:m["stop"]]).max()), float(np.abs(xs - tab["xs"][0][m["start"]:m["stop"]]).max()))
    assert worst == 0.0, worst
    # rule scores stored in the cached rows are the ones Stage A used
    for f in feats:
        row = p23.load_row("train", f["u"], f["draw"], "hard")
        assert np.array_equal(row["pool"], f["pool"]) and np.array_equal(row["vote"].astype(np.float32), f["vote"]) and np.array_equal(row["walk"].astype(np.float32), f["walk"])
    saved = pd.read_csv(OUT / "fusion_scores.csv.gz")
    result = dict(feature_tables_equal_stage_a=True, queries=len(feats), refit_hit_mismatches={})
    for arm, (method, feature_set) in ARMS.items():
        if feature_set == "motif_rules":
            continue  # Stage A kept no per-row record for this exploratory subset
        xtr, ytr, sizes = training_rows(tab, 0, feature_set, lambda m: m["fold"] != 0)
        predict, _ = fit_method(method, xtr, ytr, sizes, SEEDS[0])
        x = (tab["xs"] if feature_set == "shuffled_encoders" else tab["x"])[0][:, COLUMNS[feature_set]]
        ref = saved[(saved.method == method) & (saved.feature_set == feature_set) & (saved.seed == SEEDS[0]) & (saved.fold == 0)].set_index(["path", "draw"]).hits
        bad = 0
        for m in tab["meta"]:
            if m["fold"] == 0:
                bad += p25.recall20(predict(x[m["start"]:m["stop"]]), m["tie"], tab["y"][m["start"]:m["stop"]], m["den"])[0] != ref[(m["path"], m["draw"])]
        result["refit_hit_mismatches"][arm] = int(bad)
        print("selftest", arm, "mismatches", bad, flush=True)
    result["passed"] = all(v == 0 for v in result["refit_hit_mismatches"].values())
    (OUT / "dev_selftest.json").write_text(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit("Self-test FAILED. The development evaluation does not start.")


# ----------------------------------------------------------------------------
# evaluate: the single development scoring
# ----------------------------------------------------------------------------
def encoder_snapshot(arm):
    saved = torch.load(p23.WORK / f"p23_{arm}_11.pt", map_location="cpu", weights_only=False)
    predictor = p23.make_predictor()
    predictor.load_state_dict(saved["pred"])
    return dict(zc=saved["zc"], zs=saved["zs"], pred=predictor.eval())


def evaluate():
    assert json.loads((OUT / "dev_selftest.json").read_text())["passed"]
    assert not (OUT / "dev_predictions.csv").exists(), "Development pathways are scored once. dev_predictions.csv already exists."
    torch.set_num_threads(1)
    start = time.monotonic()
    tab = p25.build_tables()
    dev_ids, reserved_ids, train_ids = set(int(i) for i in pk.ids[pk.valid]), set(int(i) for i in pk.ids[pk.test]), set(int(i) for i in pk.ids[pk.train])
    assert {m["path"] for m in tab["meta"]} <= train_ids and len(tab["meta"]) == 2984

    # 1. fit every arm on all training pathways, before any development row is opened
    predictors, kept = {}, {}
    for arm, (method, feature_set) in ARMS.items():
        for k, seed in enumerate(SEEDS):
            xtr, ytr, sizes = training_rows(tab, k, feature_set, lambda m: True)
            predictors[(arm, k)], parts = fit_method(method, xtr, ytr, sizes, seed)
            if arm == "fusion":
                kept[seed] = parts
        print("fitted", arm, round(time.monotonic() - start), "s", flush=True)
    torch.save(dict(method=ARMS["fusion"][0], feature_set=ARMS["fusion"][1], features=p25.FEATURES, seeds=kept), WORK / "frozen_fusion.pt")

    # 2. development rows
    motif = torch.load(p23.WORK / "motif_dev_scores.pt", weights_only=False)
    snaps = {arm: encoder_snapshot(arm) for arm in ("latent", "supervised")}
    records, fused_scores = [], {}
    for ci, cond in enumerate(CONDITIONS):
        for d in DRAWS:
            for u in pk.valid:
                row = p23.load_row("dev", u, d, cond)
                assert row["path"] in dev_ids and row["path"] not in reserved_ids
                vis = np.flatnonzero(row["visible"])
                cand, y, tie = row["pool"][vis], row["target"][vis], pk.tie[row["pool"][vis]]
                lat, sup = p23.latent_scores(snaps["latent"], row)[vis], p23.latent_scores(snaps["supervised"], row)[vis]
                for k, seed in enumerate(SEEDS):
                    m = motif[(seed, row["path"], d, cond)]
                    hits, recall = p25.recall20(m[vis], tie, y, row["den"])
                    assert hits == c.evaluate_scores(row, m)[0]
                    base = dict(seed=seed, path=row["path"], group=row["group"], draw=d, condition=cond, hidden=row["den"])
                    records.append(dict(arm="motif_alone", hits=hits, recall=recall, **base))
                    x, xs = query_features(m[vis], row["vote"].astype(np.float32)[vis], row["walk"].astype(np.float32)[vis], lat, sup, cand, [2525, row["path"], d, ci])
                    for arm, (method, feature_set) in ARMS.items():
                        score = predictors[(arm, k)]((xs if feature_set == "shuffled_encoders" else x)[:, COLUMNS[feature_set]])
                        hits, recall = p25.recall20(score, tie, y, row["den"])
                        records.append(dict(arm=arm, hits=hits, recall=recall, **base))
                        if arm == "fusion":
                            fused_scores[(seed, row["path"], d, cond)] = dict(candidates=cand, score=np.asarray(score, dtype=np.float32))
    df = pd.DataFrame(records)
    # 3. gate: MOTIF alone must equal the saved P18 results on every row
    saved = pd.read_csv(BASE / "results" / "partial_predictions.csv")
    check = df[df.arm == "motif_alone"].merge(saved, on=["seed", "path", "group", "draw", "condition"], suffixes=("_new", "_old"), validate="one_to_one")
    gate = dict(motif_alone_rows=len(check), motif_alone_rows_matching_saved_partial=int((check.hits_new == check.hits_old).sum()),
                development_pathways=int(df.path.nunique()), reserved_predictions=0, prediction_rows=len(df))
    (OUT / "dev_checks.json").write_text(json.dumps(gate, indent=2))
    if gate["motif_alone_rows"] != 134 * 6 * 3 or gate["motif_alone_rows_matching_saved_partial"] != gate["motif_alone_rows"]:
        raise SystemExit("Gate FAILED: MOTIF alone does not reproduce the saved results. Nothing is reported.")
    df.to_csv(OUT / "dev_predictions.csv", index=False)
    torch.save(fused_scores, WORK / "dev_fusion_scores.pt")
    print("evaluate complete:", len(df), "rows", round(time.monotonic() - start), "s", flush=True)


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def analyze():
    d = pd.read_csv(OUT / "dev_predictions.csv")
    assert d.path.nunique() == 134 and not d.duplicated(["arm", "seed", "path", "draw", "condition"]).any()
    assert not set(d.path) & (set(int(i) for i in pk.ids[pk.test]) | set(int(i) for i in pk.ids[pk.train]))
    estimate, contrast = p24.estimate, p24.contrast
    pick = lambda arm, cond: d[(d.arm == arm) & (d.condition == cond)]  # noqa: E731
    rows = []
    for cond in CONDITIONS:
        for arm in ["motif_alone"] + list(ARMS):
            g = pick(arm, cond)
            ch = contrast(g, pick("motif_alone", cond)) if arm != "motif_alone" else dict(difference=0.0, low=0.0, high=0.0)
            rows.append(dict(condition=cond, arm=arm, recall=estimate(g)["difference"], hits=int(g.hits.sum()), gain_over_motif=ch["difference"], low=ch["low"], high=ch["high"]))
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "dev_summary.csv", index=False)

    p23_pred = pd.read_csv(P.parent / "P23" / "results" / "predictions.csv")
    old = lambda arm: p23_pred[(p23_pred.arm == arm) & (p23_pred.condition == "hard")]  # noqa: E731
    pairs = [("linear_pairwise", "linear_pointwise", "loss, linear model"), ("gbdt_lambdarank", "gbdt_pointwise", "loss, trees"),
             ("fusion", "fusion_no_encoders", "encoder features"), ("fusion", "fusion_shuffled_encoders", "encoder features against shuffled"),
             ("fusion_shuffled_encoders", "fusion_no_encoders", "guardrail: shuffled encoder features must not help"),
             ("fusion_motif_rules", "motif_alone", "the two fixed rules only"), ("fusion", "fusion_motif_rules", "everything beyond the two fixed rules")]
    sec = [dict(left=a, right=b, question=q, **contrast(pick(a, "hard"), pick(b, "hard"))) for a, b, q in pairs]
    for arm in ("motif_plus_latent", "motif_plus_rules"):
        sec.append(dict(left="fusion", right=f"P23 {arm}", question="against the P23 single-weight combination", **contrast(pick("fusion", "hard"), old(arm))))
    pd.DataFrame(sec).to_csv(OUT / "dev_secondary_contrasts.csv", index=False)

    prim = summary[(summary.condition == "hard") & (summary.arm == "fusion")].iloc[0]
    by_seed = {int(s): float(pick("fusion", "hard")[pick("fusion", "hard").seed == s].groupby("path").recall.mean().mean()
                             - pick("motif_alone", "hard")[pick("motif_alone", "hard").seed == s].groupby("path").recall.mean().mean()) for s in SEEDS}
    wide = d[d.condition == "hard"].pivot_table(index=["seed", "path", "draw"], columns="arm", values="hits")
    decision = dict(
        primary=dict(condition="hard", motif_alone=float(summary[(summary.condition == "hard") & (summary.arm == "motif_alone")].recall.iloc[0]), fusion=float(prim.recall),
                     difference=float(prim.gain_over_motif), low=float(prim.low), high=float(prim.high), by_seed=by_seed,
                     query_seed_rows=int(len(wide)), rows_fusion_better=int((wide.fusion > wide.motif_alone).sum()), rows_fusion_worse=int((wide.fusion < wide.motif_alone).sum()),
                     net_members_recovered=int((wide.fusion - wide.motif_alone).sum())),
        rule="Fusion adds value if it beats MOTIF alone by at least 1.0 point on hard input with its interval above zero.",
        adds_value=bool(prim.gain_over_motif >= 0.01 and prim.low > 0),
        clean_input=dict(**{k: float(v) for k, v in summary[(summary.condition == "clean") & (summary.arm == "fusion")][["recall", "gain_over_motif", "low", "high"]].iloc[0].items()}),
        note="Either way the frozen fusion is the comparator for the integration experiment. Reserved pathways were not read.")
    (OUT / "dev_decision.json").write_text(json.dumps(decision, indent=2))
    pct = lambda t, cols: t.assign(**{c_: t[c_] * 100 for c_ in cols}).round(2)  # noqa: E731
    print(pct(summary, ["recall", "gain_over_motif", "low", "high"]).to_string(index=False))
    print(pct(pd.DataFrame(sec), ["difference", "low", "high"]).to_string(index=False))
    print(json.dumps(decision, indent=2))


if __name__ == "__main__":
    steps = {"selftest": selftest, "evaluate": evaluate, "analyze": analyze}
    for name in (["selftest", "evaluate", "analyze"] if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
