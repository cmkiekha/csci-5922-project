"""P25 Stage A: score-fusion baseline and input weighting on TRAINING pathways.

See EXPERIMENT_PLAN.md and protocol.json. Commands (in this order, or `all`):
  features  out-of-fold MOTIF scores, rule scores, leave-one-input-out scores, plausibility ranks
  encoders  cross-fitted P23 encoders: scores for each query's candidate list
  fusion    Test A: five fusion methods, three feature sets, cross-fitted
  analyze   Test A selection, Test B rules and decision, checks against P24

Usage: python p25.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, default=P.parents[2] / "motif_stage3")
_parser.add_argument("command", choices=["features", "encoders", "fusion", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()

# Reuse the P24 code unchanged (folds, rule ranks, graph builder). It reads its own command line on import.
_argv, sys.argv = sys.argv, ["p24.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P24"))
import p24  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import lightgbm as lgb  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

p23, n, c, pk, interval = p24.p23, p24.n, p24.c, p24.pk, p24.interval
WORK = BASE / "p25_cache"
OUT = P / "results"
SEEDS = p24.SEEDS
CLEAN_DRAWS = (20, 21)
FEATURES = ["motif_z", "motif_rank", "vote_z", "vote_rank", "walk_z", "walk_rank", "latent_z", "latent_rank",
            "supervised_z", "supervised_rank", "log_degree", "log_functions", "list_size"]
ENCODER_COLUMNS = [6, 7, 8, 9]
FEATURE_SETS = {"full": list(range(13)), "no_encoders": [0, 1, 2, 3, 4, 5, 10, 11, 12], "shuffled_encoders": list(range(13))}
METHODS = ["linear_pointwise", "linear_pairwise", "mlp_pairwise", "gbdt_pointwise", "gbdt_lambdarank"]
RULES = ["five_input", "equal_average", "minimum", "drop_least_plausible", "plausibility_weighted", "learned_weights", "gated_drop", "shuffled_weights", "oracle"]


# ----------------------------------------------------------------------------
# features: everything Test A and Test B need, scored out of fold
# ----------------------------------------------------------------------------
_MODELS, _RULES_DATA = {}, []


def fold_models(fold):
    if fold not in _MODELS:
        nets = []
        for seed in SEEDS:
            net = n.NextRanker("partial", seed)
            net.load_state_dict(torch.load(p24.model_file("standard", fold, seed), map_location="cpu", weights_only=True), strict=True)
            nets.append(net.eval())
        _MODELS[fold] = nets
    return _MODELS[fold]


def scores_of(row, nets):
    return np.stack([net(row).numpy() for net in nets]).astype(np.float32)


def plausibility_rank(inputs, position, m):
    """Rank of one supplied protein under the fused rule computed from the other four (0 is best)."""
    a, b, _, _, allowed = p24.rule_ranks(np.delete(inputs, position), m)
    return int(np.flatnonzero(c.rank(p24.rrf_of(a, b), allowed) == inputs[position])[0])


def subset_scores(q, inputs, pool, nets):
    """Five graphs on the same list, each with one input given no edges and not attached to the query."""
    out = []
    for i in range(5):
        row = p24.build_row(n._MODEL, q, "subset", inputs, [j for j in range(5) if j != i], [i], pool)
        out.append(scores_of(row, nets))
    return np.stack(out)


def _features_one(index):
    q = _RULES_DATA[index]
    torch.set_num_threads(1)
    u, draw = q["u"], q["draw"]
    nets = fold_models(p24.FOLD[u])
    m, _ = c.masked_membership(u, "train")
    with torch.no_grad():
        row = p24.load_condition_row("four_plus_x", u, draw)
        assert np.array_equal(row["pool"], q["pool_hard"])
        base = n.old.fixed_scores(q["context"], m, "hard")
        plausibility = q["plausibility"].copy()
        for position in range(5):
            if np.isnan(plausibility[position]):
                plausibility[position] = plausibility_rank(q["context"], position, m)
        out = dict(u=u, draw=draw, path=q["path"], group=q["group"], fold=p24.FOLD[u], replaced=q["replaced"],
                   pool=row["pool"], visible=row["visible"], target=row["target"], den=row["den"], motif=scores_of(row, nets),
                   vote=base["vote"][row["pool"]].astype(np.float32), walk=base["walk"][row["pool"]].astype(np.float32),
                   subsets=subset_scores(q, q["context"], row["pool"], nets), plausibility=plausibility.astype(np.int32), clean=None)
        if draw in CLEAN_DRAWS:
            row5 = p24.load_condition_row("five_fixed", u, draw)
            assert np.array_equal(row5["pool"], q["pool_five_fixed"])
            out["clean"] = dict(pool=row5["pool"], visible=row5["visible"], target=row5["target"], den=row5["den"], five=scores_of(row5, nets),
                                subsets=subset_scores(q, q["clean"], row5["pool"], nets),
                                plausibility=np.array([plausibility_rank(q["clean"], k, m) for k in range(5)], dtype=np.int32))
    return out


def features():
    WORK.mkdir(parents=True, exist_ok=True)
    _RULES_DATA.extend(p24.load_rules())
    start, out = time.monotonic(), []
    with ProcessPoolExecutor(max_workers=2, initializer=n.init_worker) as ex:
        for i, r in enumerate(ex.map(_features_one, range(len(_RULES_DATA)), chunksize=8)):
            out.append(r)
            if (i + 1) % 500 == 0:
                print("features", i + 1, "of", len(_RULES_DATA), round(time.monotonic() - start), "s", flush=True)
    torch.save(out, WORK / "features.pt")
    print("features complete", len(out), round(time.monotonic() - start), "s", flush=True)


# ----------------------------------------------------------------------------
# encoders: cross-fitted P23 encoders, scores for each query's list
# ----------------------------------------------------------------------------
_CTX = {}


def _encoder_one(job):
    arm, fold = job
    torch.set_num_threads(1)
    spec = _CTX["frozen"]["arms"][arm]
    train_paths = np.array([int(u) for u in p24.TRAIN if p24.FOLD[int(u)] != fold])
    held = [q for q in _CTX["rules"] if p24.FOLD[q["u"]] == fold]
    out = {}

    def snap_fn(passes, snap):
        if passes != spec["passes"]:
            return
        for q in held:
            p = snap["pred"](snap["zc"][torch.as_tensor(q["context"], dtype=torch.long)].mean(0, keepdim=True))
            out[(q["u"], q["draw"])] = F.cosine_similarity(p, snap["zs"][torch.as_tensor(q["pool_hard"], dtype=torch.long)], dim=-1).numpy().astype(np.float32)
    p23.train_encoder(arm, spec["config"], 11, train_paths, _CTX["bank"], _CTX["graphs"], snap_fn, stop_at=spec["passes"])
    return arm, fold, out


def encoders():
    WORK.mkdir(parents=True, exist_ok=True)
    _CTX.update(frozen=json.loads((P.parent / "P23" / "results" / "frozen_configuration.json").read_text()), rules=p24.load_rules(),
                bank=torch.load(p23.WORK / "bank.pt", weights_only=False), graphs=p23.graph_tensors())
    scores, start = {"latent": {}, "supervised": {}}, time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for arm, fold, out in ex.map(_encoder_one, [(a, f) for a in ("latent", "supervised") for f in range(5)]):
            scores[arm].update(out)
            print("encoder", arm, "fold", fold, round(time.monotonic() - start), "s", flush=True)
    torch.save(scores, WORK / "encoder_scores.pt")


# ----------------------------------------------------------------------------
# Shared scoring helpers
# ----------------------------------------------------------------------------
def zscore(x):
    x = np.asarray(x, dtype=np.float64)
    sd = x.std()
    return (x - x.mean()) / sd if sd > 0 else np.zeros_like(x)


def rank_fraction(x, tie):
    """0 for the best candidate on the list, approaching 1 for the worst. Ties broken as in the project."""
    order = np.lexsort((tie, -np.asarray(x, dtype=np.float64)))
    r = np.empty(len(order))
    r[order] = np.arange(len(order))
    return r / len(order)


def recall20(score, tie, y, den):
    order = np.lexsort((tie, -np.asarray(score, dtype=np.float64)))[:20]
    return int(y[order].sum()), float(y[order].sum() / den)


# ----------------------------------------------------------------------------
# fusion (Test A)
# ----------------------------------------------------------------------------
_TAB = {}


def build_tables():
    feats = torch.load(WORK / "features.pt", weights_only=False)
    enc = torch.load(WORK / "encoder_scores.pt", weights_only=False)
    meta, blocks, labels = [], {k: [] for k in range(len(SEEDS))}, []
    shuffled = {k: [] for k in range(len(SEEDS))}
    offset = 0
    for qi, f in enumerate(feats):
        vis = np.flatnonzero(f["visible"])
        cand = f["pool"][vis]
        tie = pk.tie[cand]
        key = (f["u"], f["draw"])
        common = []
        for source in (f["vote"], f["walk"], enc["latent"][key], enc["supervised"][key]):
            common += [zscore(source[vis]), rank_fraction(source[vis], tie)]
        desc = [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(vis), float(len(vis)))]
        perm = np.random.default_rng([2525, f["path"], f["draw"]]).permutation(len(vis))
        for k in range(len(SEEDS)):
            x = np.column_stack([zscore(f["motif"][k][vis]), rank_fraction(f["motif"][k][vis], tie)] + common + desc)
            blocks[k].append(x)
            xs = x.copy()
            xs[:, ENCODER_COLUMNS] = x[perm][:, ENCODER_COLUMNS]
            shuffled[k].append(xs)
        labels.append(f["target"][vis])
        meta.append(dict(query=qi, path=f["path"], group=f["group"], draw=f["draw"], fold=f["fold"], den=f["den"], start=offset, stop=offset + len(vis), tie=tie))
        offset += len(vis)
    return dict(meta=meta, y=np.concatenate(labels), x={k: np.vstack(v) for k, v in blocks.items()}, xs={k: np.vstack(v) for k, v in shuffled.items()})


def fit_pairwise(xtr, ytr, spans, hidden, lr, seed):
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
    weights = model.weight.detach().numpy().ravel() if not hidden else None
    return (lambda xte: model(torch.tensor((xte - mu) / sd, dtype=torch.float32)).squeeze(-1).detach().numpy()), weights


def _fusion_one(job):
    method, feature_set, k, fold = job
    torch.set_num_threads(1)
    meta, y = _TAB["meta"], _TAB["y"]
    x = (_TAB["xs"] if feature_set == "shuffled_encoders" else _TAB["x"])[k][:, FEATURE_SETS[feature_set]]
    train_q = [m for m in meta if m["fold"] != fold]
    test_q = [m for m in meta if m["fold"] == fold]
    rows = np.concatenate([np.arange(m["start"], m["stop"]) for m in train_q])
    xtr, ytr = x[rows], y[rows]
    sizes = [m["stop"] - m["start"] for m in train_q]
    spans, a = [], 0
    for s in sizes:
        spans.append((a, a + s))
        a += s
    seed = SEEDS[k]
    weights = None
    if method == "linear_pointwise":
        scaler = StandardScaler().fit(xtr)
        model = LogisticRegression(C=1.0, max_iter=2000).fit(scaler.transform(xtr), ytr)
        predict, weights = (lambda xte: model.decision_function(scaler.transform(xte))), model.coef_.ravel()
    elif method == "gbdt_pointwise":
        model = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=50, colsample_bytree=0.8, random_state=seed, n_jobs=1, verbose=-1).fit(xtr, ytr)
        predict, weights = (lambda xte: model.predict_proba(xte)[:, 1]), model.booster_.feature_importance("gain")
    elif method == "gbdt_lambdarank":
        model = lgb.LGBMRanker(objective="lambdarank", n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=50, colsample_bytree=0.8, random_state=seed, n_jobs=1, verbose=-1,
                               lambdarank_truncation_level=20).fit(xtr, ytr.astype(int), group=sizes)
        predict, weights = (lambda xte: model.predict(xte)), model.booster_.feature_importance("gain")
    elif method == "linear_pairwise":
        predict, weights = fit_pairwise(xtr, ytr, spans, 0, 0.01, seed)
    elif method == "mlp_pairwise":
        predict, weights = fit_pairwise(xtr, ytr, spans, 16, 0.003, seed)
    out = []
    for m in test_q:
        hits, recall = recall20(predict(x[m["start"]:m["stop"]]), m["tie"], y[m["start"]:m["stop"]], m["den"])
        out.append(dict(method=method, feature_set=feature_set, seed=seed, fold=fold, path=m["path"], group=m["group"], draw=m["draw"], hits=hits, hidden=m["den"], recall=recall))
    names = [FEATURES[i] for i in FEATURE_SETS[feature_set]]
    wrow = [dict(method=method, feature_set=feature_set, seed=seed, fold=fold, feature=f, value=float(v)) for f, v in zip(names, weights)] if weights is not None else []
    return out, wrow


def fusion():
    OUT.mkdir(exist_ok=True)
    _TAB.update(build_tables())
    print("rows", len(_TAB["y"]), "positives", int(_TAB["y"].sum()), "queries", len(_TAB["meta"]), flush=True)
    records, weights, start = [], [], time.monotonic()
    # MOTIF alone, from the same table and the same top-20 code.
    for k, seed in enumerate(SEEDS):
        for m in _TAB["meta"]:
            hits, recall = recall20(_TAB["x"][k][m["start"]:m["stop"], 0], m["tie"], _TAB["y"][m["start"]:m["stop"]], m["den"])
            records.append(dict(method="motif_alone", feature_set="none", seed=seed, fold=m["fold"], path=m["path"], group=m["group"], draw=m["draw"], hits=hits, hidden=m["den"], recall=recall))
    jobs = [(method, fs, k, fold) for method in METHODS for fs in FEATURE_SETS for k in range(len(SEEDS)) for fold in range(5)]
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, (out, wrow) in enumerate(ex.map(_fusion_one, jobs)):
            records += out
            weights += wrow
            if (i + 1) % 25 == 0:
                print("fusion fits", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(records).to_csv(OUT / "fusion_scores.csv.gz", index=False)
    pd.DataFrame(weights).to_csv(OUT / "fusion_weights.csv", index=False)


# ----------------------------------------------------------------------------
# analyze: Test A selection, Test B rules, checks
# ----------------------------------------------------------------------------
def input_features(rank1):
    """Per input: log plausibility rank, and its margin over the worst of the other four."""
    lr = np.log(rank1.astype(np.float64))
    margin = np.array([lr[i] - np.max(np.delete(lr, i)) for i in range(5)])
    return np.column_stack([lr, margin])


def apply_rules(z, z_all, rank1, p, replaced):
    """z: five z-scored subset scores (5 x candidates). Returns rule -> score vector."""
    w = rank1 / rank1.sum()
    out = {"five_input": z_all, "equal_average": z.mean(0), "minimum": z.min(0), "drop_least_plausible": z[int(np.argmax(rank1))],
           "plausibility_weighted": (w[:, None] * z).sum(0), "learned_weights": (p[:, None] * z).sum(0),
           "gated_drop": z[int(np.argmax(p))] if p.max() >= 0.5 else z_all, "shuffled_weights": (np.roll(w, 1)[:, None] * z).sum(0)}
    if replaced is not None:
        out["oracle"] = z[replaced]
    return out


def analyze():
    feats = torch.load(WORK / "features.pt", weights_only=False)
    fs = pd.read_csv(OUT / "fusion_scores.csv.gz")
    p24_scores = pd.read_csv(P.parent / "P24" / "results" / "scores.csv")
    assert len(feats) == 2984 and fs.path.nunique() == 746 and not set(fs.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))
    result = {}
    macro, estimate, contrast = p24.macro, p24.estimate, p24.contrast

    # ---- check: MOTIF alone here equals P24's standard models on the same queries
    ref = p24_scores[(p24_scores.model == "standard") & (p24_scores.condition == "four_plus_x")]
    joined = fs[fs.method == "motif_alone"].merge(ref, on=["seed", "path", "draw"], suffixes=("", "_p24"), validate="one_to_one")
    result["check_motif_alone_equals_p24"] = dict(rows=len(joined), hit_mismatches=int((joined.hits != joined.hits_p24).sum()))

    # ---- Test A
    motif = fs[fs.method == "motif_alone"]
    table, pair_rows = [], []
    for (method, feature_set), g in fs[fs.method != "motif_alone"].groupby(["method", "feature_set"]):
        level, gain = estimate(g), contrast(g, motif)
        table.append(dict(method=method, feature_set=feature_set, recall=level["difference"], gain_over_motif=gain["difference"], gain_low=gain["low"], gain_high=gain["high"]))
    for method in METHODS:
        pick = lambda s: fs[(fs.method == method) & (fs.feature_set == s)]  # noqa: E731
        for left, right in (("full", "no_encoders"), ("full", "shuffled_encoders"), ("shuffled_encoders", "no_encoders")):
            pair_rows.append(dict(method=method, left=left, right=right, **contrast(pick(left), pick(right))))
    tab = pd.DataFrame(table)
    tab.to_csv(OUT / "fusion_summary.csv", index=False)
    pd.DataFrame(pair_rows).to_csv(OUT / "fusion_feature_set_contrasts.csv", index=False)
    full = tab[tab.feature_set == "full"].set_index("method").recall
    best = full.idxmax()
    selected = "linear_pointwise" if full[best] - full["linear_pointwise"] < 0.001 else best
    sel = tab[(tab.method == selected) & (tab.feature_set == "full")].iloc[0]
    by_seed = fs[(fs.method == selected) & (fs.feature_set == "full")].groupby(["seed", "path"]).recall.mean().groupby("seed").mean()
    motif_by_seed = motif.groupby(["seed", "path"]).recall.mean().groupby("seed").mean()
    result["test_a"] = dict(motif_alone=estimate(motif)["difference"], best_method_on_cross_fitting=best, selected_method=selected,
                            selected_recall=float(sel.recall), selected_gain_over_motif=dict(difference=float(sel.gain_over_motif), low=float(sel.gain_low), high=float(sel.gain_high)),
                            gain_by_seed={int(s): float(by_seed[s] - motif_by_seed[s]) for s in by_seed.index},
                            recall_full_by_method={m: float(v) for m, v in full.items()})
    w = pd.read_csv(OUT / "fusion_weights.csv")
    result["test_a"]["linear_pointwise_weights"] = {f: float(v) for f, v in w[(w.method == "linear_pointwise") & (w.feature_set == "full")].groupby("feature").value.mean().reindex(FEATURES).items()}

    # ---- Test B
    # Learned probability that an input is the substituted one, fitted without the query's fold.
    models = {}
    for fold in range(5):
        xs = np.vstack([input_features(f["plausibility"] + 1) for f in feats if f["fold"] != fold])
        ys = np.concatenate([np.arange(5) == f["replaced"] for f in feats if f["fold"] != fold])
        models[fold] = LogisticRegression(C=1.0, max_iter=1000).fit(xs, ys)
    records, detect = [], []
    for f in feats:
        vis = np.flatnonzero(f["visible"])
        tie, y = pk.tie[f["pool"][vis]], f["target"][vis]
        rank1 = (f["plausibility"] + 1).astype(np.float64)
        p = models[f["fold"]].predict_proba(input_features(f["plausibility"] + 1))[:, 1]
        p_norm = p / p.sum()
        detect.append(dict(path=f["path"], group=f["group"], draw=f["draw"], condition="hard", least_plausible_is_x=float(np.argmax(rank1) == f["replaced"]),
                           learned_top_is_x=float(np.argmax(p) == f["replaced"]), gate_fires=float(p_norm.max() >= 0.5), gate_fires_on_x=float(p_norm.max() >= 0.5 and np.argmax(p) == f["replaced"])))
        for k, seed in enumerate(SEEDS):
            z = np.stack([zscore(f["subsets"][i][k][vis]) for i in range(5)])
            for rule, score in apply_rules(z, zscore(f["motif"][k][vis]), rank1, p_norm, f["replaced"]).items():
                hits, recall = recall20(score, tie, y, f["den"])
                records.append(dict(rule=rule, condition="hard", seed=seed, path=f["path"], group=f["group"], draw=f["draw"], hits=hits, recall=recall))
        cl = f["clean"]
        if cl is None:
            continue
        vis = np.flatnonzero(cl["visible"])
        tie, y = pk.tie[cl["pool"][vis]], cl["target"][vis]
        rank1 = (cl["plausibility"] + 1).astype(np.float64)
        p = models[f["fold"]].predict_proba(input_features(cl["plausibility"] + 1))[:, 1]
        p_norm = p / p.sum()
        detect.append(dict(path=f["path"], group=f["group"], draw=f["draw"], condition="all_genuine", least_plausible_is_x=np.nan, learned_top_is_x=np.nan, gate_fires=float(p_norm.max() >= 0.5), gate_fires_on_x=np.nan))
        for k, seed in enumerate(SEEDS):
            z = np.stack([zscore(cl["subsets"][i][k][vis]) for i in range(5)])
            for rule, score in apply_rules(z, zscore(cl["five"][k][vis]), rank1, p_norm, None).items():
                hits, recall = recall20(score, tie, y, cl["den"])
                records.append(dict(rule=rule, condition="all_genuine", seed=seed, path=f["path"], group=f["group"], draw=f["draw"], hits=hits, recall=recall))
    rec = pd.DataFrame(records)
    rec.to_csv(OUT / "input_rule_scores.csv.gz", index=False)
    rows = []
    for condition in ("hard", "all_genuine"):
        ref = rec[(rec.condition == condition) & (rec.rule == "five_input")]
        for rule in RULES:
            g = rec[(rec.condition == condition) & (rec.rule == rule)]
            if not len(g):
                continue
            ch = contrast(g, ref)
            rows.append(dict(rule=rule, condition=condition, recall=estimate(g)["difference"], change=ch["difference"], low=ch["low"], high=ch["high"]))
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "input_rule_summary.csv", index=False)
    det = pd.DataFrame(detect)
    result["test_b_detection"] = {c_: {k: float(v) for k, v in det[det.condition == c_][["least_plausible_is_x", "learned_top_is_x", "gate_fires", "gate_fires_on_x"]].mean().dropna().items()} for c_ in ("hard", "all_genuine")}
    hard = summary[summary.condition == "hard"].set_index("rule")
    clean = summary[summary.condition == "all_genuine"].set_index("rule")
    candidates = [r for r in RULES if r not in ("five_input", "oracle", "shuffled_weights") and clean.loc[r, "change"] >= -0.005]
    chosen = max(candidates, key=lambda r: hard.loc[r, "change"]) if candidates else None
    passes = bool(chosen and hard.loc[chosen, "change"] >= 0.01 and hard.loc[chosen, "low"] > 0)
    oracle_ref = p24_scores[(p24_scores.model == "standard")]
    result["test_b"] = dict(eligible_rules=candidates, selected_rule=chosen, passes=passes,
                            selected_hard_gain=None if not chosen else dict(difference=float(hard.loc[chosen, "change"]), low=float(hard.loc[chosen, "low"]), high=float(hard.loc[chosen, "high"])),
                            selected_all_genuine_change=None if not chosen else dict(difference=float(clean.loc[chosen, "change"]), low=float(clean.loc[chosen, "low"]), high=float(clean.loc[chosen, "high"])),
                            oracle_gain=float(hard.loc["oracle", "change"]),
                            p24_oracle_reference=contrast(oracle_ref[oracle_ref.condition == "four_fixed"], oracle_ref[oracle_ref.condition == "four_plus_x"])["difference"],
                            share_of_oracle_recovered=None if not chosen else float(hard.loc[chosen, "change"] / hard.loc["oracle", "change"]))
    result["note"] = "Stage A. Training pathways only, scored out of fold. No development or reserved pathway was read."
    (OUT / "decision.json").write_text(json.dumps(result, indent=2, default=float))
    show = tab.assign(recall=tab.recall * 100, gain=tab.gain_over_motif * 100, low=tab.gain_low * 100, high=tab.gain_high * 100)[["method", "feature_set", "recall", "gain", "low", "high"]]
    print(show.round(2).to_string(index=False))
    print(pd.DataFrame(pair_rows).assign(difference=lambda d: d.difference * 100, low=lambda d: d.low * 100, high=lambda d: d.high * 100).round(2).to_string(index=False))
    print(summary.assign(recall=summary.recall * 100, change=summary.change * 100, low=summary.low * 100, high=summary.high * 100).round(2).to_string(index=False))
    print(json.dumps(result, indent=2, default=float))


if __name__ == "__main__":
    steps = {"features": features, "encoders": encoders, "fusion": fusion, "analyze": analyze}
    for name in (["features", "encoders", "fusion", "analyze"] if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
