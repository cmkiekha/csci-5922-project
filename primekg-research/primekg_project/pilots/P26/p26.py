"""P26: what does the graph network add?  Training pathways only, nested group folds.

See EXPERIMENT_PLAN.md and protocol.json. Commands (in this order, or `all`):
  selftest  training-only software checks: ULTRA loads, matches the released forward pass, trains the same parameters
  views     frozen ULTRA computations for the 2,984 training queries (the MOTIF ones are cached from P24)
  fit       fine-tune each backbone with one fold held out (outer) and with two folds held out (inner)
  score     score every query with the models that never saw its fold
  combine   fit the combiner arms on inner held-out scores, evaluate on the outer fold
  analyze   declared primary contrast and decision, declared secondary contrasts

Usage: python p26.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["selftest", "views", "fit", "score", "combine", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p25.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P25"))
import p25  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from motif import models, tasks  # noqa: E402

p24, p23, n, c, pk, interval = p25.p24, p25.p23, p25.n, p25.c, p25.pk, p25.interval
WORK, OUT = BASE / "p26_cache", P / "results"
SEEDS, FOLD, TRAIN, QUERIES, DRAWS = p24.SEEDS, p24.FOLD, p24.TRAIN, p24.QUERIES, p24.DRAWS
BACKBONES = ("motif", "ultra")
HELD = [(f,) for f in range(5)] + list(combinations(range(5), 2))
ULTRA_SHA = "fdedc01b0045fc089d2ad5da08569466b7b221691fe978a18e91082bbb133c18"
# arm -> (score sources, add degree / annotation-count / list-size descriptors, fitting method)
ARMS = {"rules_only": (("vote", "walk"), False, "mlp"),
        "motif_only": (("motif",), False, "mlp"),
        "motif_rules": (("motif", "vote", "walk"), False, "mlp"),
        "ultra_only": (("ultra",), False, "mlp"),
        "ultra_rules": (("ultra", "vote", "walk"), False, "mlp"),
        "rules_only_desc": (("vote", "walk"), True, "mlp"),
        "motif_rules_desc": (("motif", "vote", "walk"), True, "mlp"),
        "ultra_rules_desc": (("ultra", "vote", "walk"), True, "mlp"),
        "loss_pairwise": (("motif", "vote", "walk"), False, "linear_pairwise"),
        "loss_pointwise": (("motif", "vote", "walk"), False, "linear_pointwise")}


# ----------------------------------------------------------------------------
# ULTRA in the project's harness
# ----------------------------------------------------------------------------
def load_ultra():
    """The released ULTRA checkpoint that ships with the MOTIF code, loaded strictly."""
    conf = dict(input_dim=64, hidden_dims=[64] * 6, message_func="distmult", aggregate_func="sum", short_cut=True, layer_norm=True)
    model = models.Ultra(dict(conf), dict(conf))
    path = BASE / "upstream" / "ckpts" / "ultra_3g.pth"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == ULTRA_SHA
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True)["model"], strict=True)
    for layer in [*model.relation_model.layers, *model.entity_model.layers]:
        layer.use_triton = False
    return model.eval()


@torch.no_grad()
def ultra_prefix(model, graph):
    """Same split as motif_core.prefix: relation representations and the first four (frozen) entity layers."""
    rel = model.relation_model(graph.relation_graph, torch.zeros(1, dtype=torch.long))
    boundary = torch.zeros(graph.num_nodes, 64)
    boundary[0] = rel[0, 0]
    adj = c.relational_adjacencies(graph)
    h = boundary
    for layer in model.entity_model.layers[:4]:
        h = c.step(layer, h, boundary, rel, adj)
    return dict(h=h, rel=rel, boundary=boundary, adj=adj)


def query_graph(q):
    m, _ = c.masked_membership(q["u"], "train")
    graph = p24.local_graph(np.r_[q["context"], q["pool_hard"]], list(range(5)), m)
    return tasks.build_relation_graph(graph)


class UltraRanker(nn.Module):
    """Same recipe as the project's MOTIF ranker: last two entity layers and the scoring head are trainable."""
    def __init__(self, seed):
        super().__init__()
        torch.manual_seed(seed)
        self.model = load_ultra()
        for p in self.model.parameters():
            p.requires_grad_(False)
        for module in [self.model.entity_model.mlp, *self.model.entity_model.layers[4:]]:
            for p in module.parameters():
                p.requires_grad_(True)

    def forward(self, row):
        return self.model.entity_model.mlp(c.suffix(self.model, row["views"][0], len(row["pool"]))).squeeze(-1)


def make_net(backbone, seed):
    return n.NextRanker("partial", seed) if backbone == "motif" else UltraRanker(seed)


def view_file(path, draw):
    return WORK / "ultra_views" / f"{path}_{draw}.pt"


def load_row(backbone, u, draw):
    row = p24.load_condition_row("four_plus_x", u, draw)
    if backbone == "ultra":
        v = torch.load(view_file(row["path"], draw), map_location="cpu", weights_only=True)
        boundary = torch.zeros_like(v["h"])
        boundary[0] = v["rel"][0, 0]
        row = dict(row, views=[dict(h=v["h"], rel=v["rel"], boundary=boundary, adj=row["views"][0]["adj"])])
    return row


def model_file(backbone, held, seed):
    if backbone == "motif" and len(held) == 1:
        return p24.model_file("standard", held[0], seed)  # fitted in P24 with the identical recipe
    return WORK / "models" / f"{backbone}_held{'-'.join(map(str, held))}_seed{seed}.pt"


# ----------------------------------------------------------------------------
# selftest: training-only software checks
# ----------------------------------------------------------------------------
def selftest():
    torch.set_num_threads(1)
    rules = p24.load_rules()
    ultra, motif = load_ultra(), c.load_model()
    out = dict(ultra_sha256=ULTRA_SHA, strict_load=True, total_parameters=dict(ultra=sum(p.numel() for p in ultra.parameters()), motif=sum(p.numel() for p in motif.parameters())))
    net = UltraRanker(11)
    out["trainable_parameters"] = dict(ultra=sum(p.numel() for p in net.parameters() if p.requires_grad), motif=sum(p.numel() for p in n.NextRanker("partial", 11).parameters() if p.requires_grad))
    picks = np.random.default_rng(0).choice(len(rules), 40, replace=False)
    worst, same_hits, rows = dict(motif=0.0, ultra=0.0), dict(motif=0, ultra=0), 0
    for i in picks:
        q = rules[int(i)]
        row = p23.load_row("train", q["u"], q["draw"], "hard")
        graph = query_graph(q)
        npool = len(q["pool_hard"])
        batch = torch.stack([torch.zeros(npool, dtype=torch.long), torch.arange(6, 6 + npool), torch.zeros(npool, dtype=torch.long)], -1).unsqueeze(0)
        with torch.no_grad():
            for name, model, view in (("motif", motif, c.prefix(motif, graph)), ("ultra", ultra, ultra_prefix(ultra, graph))):
                ours = model.entity_model.mlp(c.suffix(model, view, npool)).squeeze(-1)
                released = model(graph, batch).squeeze(0)
                worst[name] = max(worst[name], float((ours - released).abs().max()))
                same_hits[name] += int(c.evaluate_scores(row, ours.numpy())[0] == c.evaluate_scores(row, released.numpy())[0])
            if rows == 0:
                assert torch.equal(c.prefix(motif, graph)["h"], row["views"][0]["h"])  # graph builder equals the cached rows
        rows += 1
    out["against_released_forward_pass"] = dict(queries=rows, max_abs_score_difference=worst, queries_with_identical_hit_count=same_hits)
    # gradients reach only the declared parameters; repeat runs are identical
    q = rules[int(picks[0])]
    row = dict(p23.load_row("train", q["u"], q["draw"], "hard"), views=[ultra_prefix(net.model, query_graph(q))])
    loss = c.loss_fn(net(row), row)
    loss.backward()
    out["gradients"] = dict(parameters_with_gradient=sum(1 for p in net.parameters() if p.requires_grad and p.grad is not None),
                            frozen_parameters_with_gradient=sum(1 for p in net.parameters() if not p.requires_grad and p.grad is not None))
    with torch.no_grad():
        out["repeat_identical"] = bool(torch.equal(net(row), net(row)))
    out["passed"] = bool(same_hits["ultra"] == rows and same_hits["motif"] == rows and out["trainable_parameters"]["ultra"] == out["trainable_parameters"]["motif"]
                         and out["gradients"]["frozen_parameters_with_gradient"] == 0 and out["repeat_identical"])
    OUT.mkdir(exist_ok=True)
    (OUT / "selftest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("Self-test FAILED. Per protocol, P26 runs without the ULTRA arms and says so.")


# ----------------------------------------------------------------------------
# views: frozen ULTRA computations
# ----------------------------------------------------------------------------
_CTX = {}


def _views_init():
    torch.set_num_threads(1)
    _CTX.update(rules=p24.load_rules(), ultra=load_ultra())


def _views_one(index):
    q = _CTX["rules"][index]
    file = view_file(q["path"], q["draw"])
    if not file.exists():
        cached = p24.load_condition_row("four_plus_x", q["u"], q["draw"])
        graph = query_graph(q)
        view = ultra_prefix(_CTX["ultra"], graph)
        assert view["h"].shape == cached["views"][0]["h"].shape and np.array_equal(cached["pool"], q["pool_hard"])
        assert all(torch.equal(a.indices(), b.indices()) for a, b in zip(view["adj"], cached["views"][0]["adj"]))
        torch.save(dict(h=view["h"], rel=view["rel"]), file)
    return index


def views():
    (WORK / "ultra_views").mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2, initializer=_views_init) as ex:
        for i in ex.map(_views_one, range(len(QUERIES)), chunksize=16):
            if (i + 1) % 1000 == 0:
                print("views", i + 1, round(time.monotonic() - start), "s", flush=True)
    print("views complete", round(time.monotonic() - start), "s", flush=True)


# ----------------------------------------------------------------------------
# fit: the P18 recipe, one fold or two folds held out
# ----------------------------------------------------------------------------
def _fit_one(job):
    backbone, held, seed = job
    torch.set_num_threads(1)
    train_paths = [int(u) for u in TRAIN if FOLD[int(u)] not in held]
    assert not {int(pk.groups[u]) for u in train_paths} & {int(pk.groups[u]) for u in TRAIN if FOLD[int(u)] in held}
    net = make_net(backbone, seed)
    params = [p for p in net.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=1e-4, weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    start, last = time.monotonic(), None
    for draw in DRAWS:
        rows_ = [load_row(backbone, u, draw) for u in train_paths]
        losses = []
        for i in rng.permutation(len(rows_)):
            row = rows_[i]
            if not row["target"].any():
                continue
            opt.zero_grad()
            loss = c.loss_fn(net(row), row)
            if loss is None:
                continue
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            losses.append(float(loss.detach()))
        last = float(np.mean(losses))
        del rows_
    torch.save(net.state_dict(), model_file(backbone, held, seed))
    return dict(backbone=backbone, held="-".join(map(str, held)), seed=seed, final_loss=last, training_pathways=len(train_paths), seconds=time.monotonic() - start)


def fit():
    (WORK / "models").mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    jobs = [(b, h, s) for b in BACKBONES for h in HELD for s in SEEDS if not model_file(b, h, s).exists()]
    logs, start = [], time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, log in enumerate(ex.map(_fit_one, jobs)):
            logs.append(log)
            if i < 2 or (i + 1) % 15 == 0:
                print("fitted", i + 1, "of", len(jobs), log["backbone"], log["held"], "loss", round(log["final_loss"], 4), "one fit", round(log["seconds"]), "s; elapsed", round(time.monotonic() - start), "s", flush=True)
    if logs:
        log_file = OUT / "backbone_training.csv"
        old = [pd.read_csv(log_file)] if log_file.exists() else []
        pd.concat(old + [pd.DataFrame(logs)]).to_csv(log_file, index=False)


# ----------------------------------------------------------------------------
# score: each query by the models that never saw its fold
# ----------------------------------------------------------------------------
def _score_fold(fold):
    torch.set_num_threads(1)
    records = {}
    for backbone in BACKBONES:
        nets = {}
        for held in [h for h in HELD if fold in h]:
            for seed in SEEDS:
                net = make_net(backbone, seed)
                net.load_state_dict(torch.load(model_file(backbone, held, seed), map_location="cpu", weights_only=True), strict=True)
                nets[(held, seed)] = net.eval()
        with torch.no_grad():
            for u, draw in QUERIES:
                if FOLD[u] != fold:
                    continue
                row = load_row(backbone, u, draw)
                rec = records.setdefault((u, draw), dict(u=u, draw=draw, path=row["path"], group=row["group"], fold=fold, pool=row["pool"], visible=row["visible"], target=row["target"],
                                                         den=row["den"], vote=row["vote"].astype(np.float32), walk=row["walk"].astype(np.float32)))
                rec[backbone + "_outer"] = np.stack([nets[((fold,), s)](row).numpy() for s in SEEDS]).astype(np.float32)
                rec[backbone + "_inner"] = {g: np.stack([nets[(tuple(sorted((fold, g))), s)](row).numpy() for s in SEEDS]).astype(np.float32) for g in range(5) if g != fold}
    return list(records.values())


def score():
    start, out = time.monotonic(), []
    with ProcessPoolExecutor(max_workers=2) as ex:
        for part in ex.map(_score_fold, range(5)):
            out += part
            print("scored", len(out), "queries", round(time.monotonic() - start), "s", flush=True)
    torch.save(out, WORK / "scores.pt")


# ----------------------------------------------------------------------------
# combine: nested, the outer fold is unseen by both the network and the combiner
# ----------------------------------------------------------------------------
_REC = []


def features(rec, sources, desc, k, outer):
    """outer=None: the query is in the outer fold, use models that held out its fold only.
    outer=o: the query trains the combiner for outer fold o, use models that held out its fold and o."""
    vis = np.flatnonzero(rec["visible"])
    cand = rec["pool"][vis]
    tie = pk.tie[cand]
    cols = []
    for s in sources:
        v = rec[s] if s in ("vote", "walk") else (rec[s + "_outer"][k] if outer is None else rec[s + "_inner"][outer][k])
        cols += [p25.zscore(v[vis]), p25.rank_fraction(v[vis], tie)]
    if desc:
        cols += [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(vis), float(len(vis)))]
    return np.column_stack(cols), rec["target"][vis], tie


def fit_linear(xtr, ytr, spans, loss_name, seed):
    """Matched loss check: one code path, optimiser, regularisation, batching and query weighting; only the loss differs."""
    torch.manual_seed(seed)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    x = torch.tensor((xtr - mu) / sd, dtype=torch.float32)
    y = torch.tensor(ytr, dtype=torch.bool)
    model = nn.Linear(x.shape[1], 1)
    opt = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=1e-4)
    usable = [(a, b) for a, b in spans if y[a:b].any() and (~y[a:b]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(15):
        order = rng.permutation(len(usable))
        for i in range(0, len(order), 64):
            batch, loss = order[i:i + 64], 0.0
            for j in batch:
                a, b = usable[j]
                s = model(x[a:b]).squeeze(-1)
                if loss_name == "linear_pairwise":
                    loss = loss + F.softplus(s[~y[a:b]][None, :] - s[y[a:b]][:, None]).mean()
                else:
                    loss = loss + F.binary_cross_entropy_with_logits(s, y[a:b].float())
            opt.zero_grad()
            (loss / len(batch)).backward()
            opt.step()
    return lambda xte: model(torch.tensor((xte - mu) / sd, dtype=torch.float32)).squeeze(-1).detach().numpy()


def _combine_one(job):
    arm, o, k = job
    torch.set_num_threads(1)
    sources, desc, method = ARMS[arm]
    xs, ys, spans, a = [], [], [], 0
    for rec in _REC:
        if rec["fold"] != o:
            x, y, _ = features(rec, sources, desc, k, o)
            xs.append(x)
            ys.append(y)
            spans.append((a, a + len(y)))
            a += len(y)
    xtr, ytr = np.vstack(xs), np.concatenate(ys)
    predict = p25.fit_pairwise(xtr, ytr, spans, 16, 0.003, SEEDS[k])[0] if method == "mlp" else fit_linear(xtr, ytr, spans, method, SEEDS[k])
    out = []
    for rec in _REC:
        if rec["fold"] == o:
            x, y, tie = features(rec, sources, desc, k, None)
            hits, recall = p25.recall20(predict(x), tie, y, rec["den"])
            out.append(dict(arm=arm, seed=SEEDS[k], fold=o, path=rec["path"], group=rec["group"], draw=rec["draw"], hits=hits, hidden=rec["den"], recall=recall))
    return out


def combine():
    OUT.mkdir(exist_ok=True)
    _REC.extend(torch.load(WORK / "scores.pt", weights_only=False))
    records, start = [], time.monotonic()
    for rec in _REC:  # the networks alone, no combiner
        vis = np.flatnonzero(rec["visible"])
        tie, y = pk.tie[rec["pool"][vis]], rec["target"][vis]
        for backbone in BACKBONES:
            for k, seed in enumerate(SEEDS):
                hits, recall = p25.recall20(rec[backbone + "_outer"][k][vis], tie, y, rec["den"])
                records.append(dict(arm=backbone + "_alone", seed=seed, fold=rec["fold"], path=rec["path"], group=rec["group"], draw=rec["draw"], hits=hits, hidden=rec["den"], recall=recall))
    jobs = [(arm, o, k) for arm in ARMS for o in range(5) for k in range(len(SEEDS))]
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, out in enumerate(ex.map(_combine_one, jobs)):
            records += out
            if (i + 1) % 30 == 0:
                print("combiner fits", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(records).to_csv(OUT / "scores.csv.gz", index=False)


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def analyze():
    d = pd.read_csv(OUT / "scores.csv.gz")
    assert d.path.nunique() == 746 and not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test])) and not d.duplicated(["arm", "seed", "path", "draw"]).any()
    estimate, contrast = p24.estimate, p24.contrast
    arm = lambda a: d[d.arm == a]  # noqa: E731
    ref = pd.read_csv(P.parent / "P24" / "results" / "scores.csv")
    ref = ref[(ref.model == "standard") & (ref.condition == "four_plus_x")]
    joined = arm("motif_alone").merge(ref, on=["seed", "path", "draw"], suffixes=("", "_p24"), validate="one_to_one")
    result = dict(check_motif_alone_equals_p24=dict(rows=len(joined), hit_mismatches=int((joined.hits != joined.hits_p24).sum())))
    summary = pd.DataFrame([dict(arm=a, recall=estimate(arm(a))["difference"], hits=int(arm(a).hits.sum())) for a in ["motif_alone", "ultra_alone", *ARMS]])
    summary.to_csv(OUT / "summary.csv", index=False)
    pairs = [("motif_rules", "rules_only", "PRIMARY: what MOTIF adds to learned rules"),
             ("motif_rules", "motif_alone", "what the rules add to MOTIF (nested re-estimate of the P25 gain)"),
             ("rules_only", "motif_alone", "learned rules alone against MOTIF alone"),
             ("motif_only", "motif_alone", "reference: rescoring MOTIF's own score"),
             ("ultra_rules", "rules_only", "what ULTRA adds to learned rules"),
             ("ultra_rules", "ultra_alone", "what the rules add to ULTRA"),
             ("motif_alone", "ultra_alone", "MOTIF against ULTRA, networks alone"),
             ("motif_rules", "ultra_rules", "MOTIF against ULTRA, each with rules"),
             ("motif_rules_desc", "rules_only_desc", "with descriptors: what MOTIF adds to learned rules"),
             ("rules_only_desc", "rules_only", "what the descriptors add to learned rules"),
             ("loss_pairwise", "loss_pointwise", "matched loss check: pairwise minus pointwise"),
             ("loss_pairwise", "motif_alone", "matched loss check: pairwise against MOTIF alone"),
             ("loss_pointwise", "motif_alone", "matched loss check: pointwise against MOTIF alone")]
    con = pd.DataFrame([dict(left=a, right=b, question=q_, **contrast(arm(a), arm(b))) for a, b, q_ in pairs])
    con.to_csv(OUT / "contrasts.csv", index=False)
    prim = con.iloc[0]
    by_seed = {int(s): float(arm("motif_rules")[arm("motif_rules").seed == s].groupby("path").recall.mean().mean() - arm("rules_only")[arm("rules_only").seed == s].groupby("path").recall.mean().mean()) for s in SEEDS}
    verdict = "the graph network adds value" if prim.difference >= 0.01 and prim.low > 0 else ("equivalent within half a point" if prim.low > -0.005 and prim.high < 0.005 else "unresolved")
    result["primary"] = dict(contrast="MOTIF plus rules minus learned rules alone", difference=float(prim.difference), low=float(prim.low), high=float(prim.high), by_seed=by_seed,
                             rule="Difference: at least 1.0 point with the 95% interval above zero. Equivalence: the whole interval within 0.5 points. Otherwise unresolved.", verdict=verdict)
    result["note"] = "Training pathways only, nested group folds. No development or reserved pathway was read."
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    pct = lambda t, cols: t.assign(**{c_: t[c_] * 100 for c_ in cols}).round(2)  # noqa: E731
    print(pct(summary, ["recall"]).to_string(index=False))
    print(pct(con, ["difference", "low", "high"])[["left", "right", "difference", "low", "high"]].to_string(index=False))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    steps = {"selftest": selftest, "views": views, "fit": fit, "score": score, "combine": combine, "analyze": analyze}
    for name in (list(steps) if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
