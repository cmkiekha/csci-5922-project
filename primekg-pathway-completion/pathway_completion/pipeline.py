"""End-to-end pipeline: prepare -> fit -> score -> evaluate (and a single-query demo).

Training pathways are used for fitting and for nested cross-fitted estimates; development
pathways are scored by models fitted on all training pathways. Reserved pathways are never read.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import time

import numpy as np
import pandas as pd
import torch

from . import backbone as B, config as C, data, fusion, retrieval
from .evaluate import recall_at_k, summarize

ROWS, MODELS = C.CACHE / "rows", C.CACHE / "models"
SINGLE = [(f,) for f in range(C.FOLDS)]
PAIRS = list(combinations(range(C.FOLDS), 2))
_STATE = {}  # per worker process


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def parallel(fn, jobs, workers, init=None):
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as ex:
        yield from ex.map(fn, jobs)


# ---------------------------------------------------------------------------
# prepare: query, candidate list, query graph and frozen backbone layers, cached per query
# ---------------------------------------------------------------------------
def row_file(condition, path, draw):
    return ROWS / f"{condition}_{path}_{draw}.pt"


def build_row(kg, models, u, draw, condition):
    evidence = condition if condition.startswith("no_") else "full"
    q = data.make_query(kg, u, draw, "clean" if condition == "clean" else "hard")
    m = kg.masked_membership(u)
    r = retrieval.retrieve(kg, q.clues, m, evidence)
    pool = r["pool"]
    graph = B.query_graph(kg, np.r_[q.clues, pool], m, evidence=evidence)
    adj = B.adjacencies(graph)
    visible = ~np.isin(pool, q.excluded)
    return dict(path=int(kg.ids[u]), group=int(kg.groups[u]), draw=draw, condition=condition, clues=q.clues, pool=pool,
                visible=visible, target=np.isin(pool, q.truth) & visible, den=q.hidden,
                vote=r["vote"][pool], walk=r["walk"][pool], rrf=r["rrf"][pool], adj=adj,
                views={name: B.frozen_view(model, graph, adj, name) for name, model in models.items()})


def _init_prepare():
    _STATE.update(kg=data.load(), models={name: B.load_backbone(name) for name in C.CHECKPOINTS})


def _prepare_one(job):
    split, u, draw, condition = job
    kg, models = _STATE["kg"], _STATE["models"]
    dest = row_file(condition if split == "dev" else "train", int(kg.ids[u]), draw)
    if not dest.exists():
        use = models if split == "train" else {"motif": models["motif"]}
        torch.save(build_row(kg, use, u, draw, condition), dest)


def prepare(workers=2):
    kg = data.load()
    ROWS.mkdir(parents=True, exist_ok=True)
    jobs = [("train", u, d, "hard") for u, d in data.training_queries(kg)]
    jobs += [("dev", int(u), d, cond) for cond in C.DEV_CONDITIONS for d in C.DEV_DRAWS for u in kg.dev]
    for i, _ in enumerate(parallel(_prepare_one, jobs, workers, _init_prepare)):
        if (i + 1) % 1000 == 0:
            log("prepared", i + 1, "of", len(jobs))


def load_row(path, draw, condition="train"):
    return torch.load(row_file(condition, path, draw), map_location="cpu", weights_only=False)


# ---------------------------------------------------------------------------
# fit: fine-tune each backbone with no fold, one fold or two folds held out
# ---------------------------------------------------------------------------
def model_file(backbone, scope, held, seed):
    name = "all" if held is None else "-".join(map(str, held))
    return MODELS / f"{backbone}_{scope}_held{name}_seed{seed}.pt"


def fit_jobs():
    jobs = [("motif", "partial", None), ("motif", "head", None)]
    jobs += [(b, "partial", h) for b in ("motif", "ultra") for h in SINGLE + PAIRS]
    return [(b, s, h, seed) for b, s, h in jobs for seed in C.SEEDS]


def _fit_one(job):
    backbone, scope, held, seed = job
    kg = data.load()
    paths = [int(kg.ids[u]) for u in sorted(kg.train) if held is None or kg.folds[int(u)] not in held]
    net, losses = B.fine_tune(backbone, seed, lambda draw: [load_row(p, draw) for p in paths], scope)
    torch.save(net.state_dict(), model_file(*job))
    return dict(backbone=backbone, scope=scope, held="all" if held is None else "-".join(map(str, held)), seed=seed,
                pathways=len(paths), **{f"loss_epoch{i + 1}": v for i, v in enumerate(losses)})


def fit(workers=2):
    MODELS.mkdir(parents=True, exist_ok=True)
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in fit_jobs() if not model_file(*j).exists()]
    logs = []
    for i, entry in enumerate(parallel(_fit_one, jobs, workers)):
        logs.append(entry)
        log("fitted", i + 1, "of", len(jobs), entry["backbone"], entry["scope"], entry["held"], entry["seed"])
    if logs:
        pd.DataFrame(logs).to_csv(C.RESULTS / "training_log.csv", mode="a", index=False, header=not (C.RESULTS / "training_log.csv").exists())


def load_net(backbone, scope, held, seed):
    net = B.Ranker(backbone, seed, scope)
    net.load_state_dict(torch.load(model_file(backbone, scope, held, seed), map_location="cpu", weights_only=True), strict=True)
    return net.eval()


# ---------------------------------------------------------------------------
# score: every query by models that never saw it
# ---------------------------------------------------------------------------
def _record(row):
    vis = np.flatnonzero(row["visible"])
    return dict(path=row["path"], group=row["group"], draw=row["draw"], condition=row["condition"], den=row["den"],
                tie=data.load().tie[row["pool"][vis]], target=row["target"][vis], pool=row["pool"],
                vote=row["vote"].astype(np.float32)[vis], walk=row["walk"].astype(np.float32)[vis],
                rrf=row["rrf"][vis], vis=vis, scores={})


@torch.no_grad()
def _score_fold(fold):
    """Training queries in `fold`: outer scores (fold held out) and inner scores (fold and one other held out)."""
    kg = data.load()
    nets = {(b, h, s): load_net(b, "partial", h, s) for b in ("motif", "ultra") for h in SINGLE + PAIRS if fold in h for s in C.SEEDS}
    out = []
    for u, draw in data.training_queries(kg):
        if kg.folds[u] != fold:
            continue
        row = load_row(int(kg.ids[u]), draw)
        rec = dict(_record(row), u=u, fold=fold)
        for (b, h, s), net in nets.items():
            rec["scores"][(b, h, s)] = net(row, b).numpy()[rec["vis"]]
        out.append(rec)
    return out


@torch.no_grad()
def _score_dev():
    kg = data.load()
    nets = {(scope, s): load_net("motif", scope, None, s) for scope in ("partial", "head") for s in C.SEEDS}
    out = []
    for cond in C.DEV_CONDITIONS:
        for d in C.DEV_DRAWS:
            for u in kg.dev:
                row = load_row(int(kg.ids[u]), d, cond)
                rec = dict(_record(row), u=int(u))
                for key, net in nets.items():
                    rec["scores"][key] = net(row).numpy()[rec["vis"]]
                out.append(rec)
    return out


def score(workers=2):
    train = []
    for part in parallel(_score_fold, range(C.FOLDS), workers):
        train += part
    train.sort(key=lambda r: (r["u"], r["draw"]))
    torch.save(train, C.CACHE / "scores_train.pt")
    torch.save(_score_dev(), C.CACHE / "scores_dev.pt")
    log("scored", len(train), "training queries")


# ---------------------------------------------------------------------------
# evaluate: nested cross-fitting on training pathways, then the development evaluation
# ---------------------------------------------------------------------------
# arm -> (score sources, combiner hidden units, loss); hidden None means the backbone score alone, no combiner
CROSSVAL_ARMS = {
    "motif_alone": (("motif",), None, None),
    "ultra_alone": (("ultra",), None, None),
    "rules_only": (("vote", "walk"), 16, "pairwise"),
    "motif_rules": (("motif", "vote", "walk"), 16, "pairwise"),
    "ultra_rules": (("ultra", "vote", "walk"), 16, "pairwise"),
    "motif_rules_linear_pairwise": (("motif", "vote", "walk"), 0, "pairwise"),
    "motif_rules_linear_pointwise": (("motif", "vote", "walk"), 0, "pointwise"),
}
CROSSVAL_PAIRS = [("motif_rules", "rules_only"), ("ultra_rules", "rules_only"), ("motif_rules", "motif_alone"),
                  ("ultra_rules", "ultra_alone"), ("motif_alone", "ultra_alone"), ("motif_rules", "ultra_rules"),
                  ("motif_rules_linear_pairwise", "motif_rules_linear_pointwise")]
DEV_PAIRS = [("motif_rules", "motif_alone"), ("motif_alone", "motif_head_only"), ("motif_alone", "rules_rrf")]


def _table(r, sources, held, seed):
    """Combiner features of one query; backbone scores come from the model fitted with `held` folds out."""
    scores = {s: r[s] if s in ("vote", "walk") else r["scores"][(s, held, seed)] for s in sources}
    return fusion.features(scores, sources, r["tie"])


def _hits(arm, seed, r, score, **extra):
    hits, recall = recall_at_k(score, r["tie"], r["target"], r["den"])
    return dict(arm=arm, seed=seed, **extra, path=r["path"], group=r["group"], draw=r["draw"], hits=hits, recall=recall)


def _crossval_one(job):
    arm, outer, k = job
    sources, hidden, loss = CROSSVAL_ARMS[arm]
    seed, recs = C.SEEDS[k], sorted(_STATE["train"], key=lambda r: r["fold"])  # fold-major order, as recorded
    test = [r for r in recs if r["fold"] == outer]
    if hidden is None:
        return [_hits(arm, seed, r, r["scores"][(sources[0], (outer,), seed)], fold=outer) for r in test]
    # The combiner learns from inner scores: models that held out both the query's fold and the outer fold.
    blocks = [(_table(r, sources, tuple(sorted((r["fold"], outer))), seed), r["target"]) for r in recs if r["fold"] != outer]
    combiner = fusion.fit(blocks, seed, hidden, loss)
    return [_hits(arm, seed, r, combiner(_table(r, sources, (outer,), seed)), fold=outer) for r in test]


def crossval(workers=2):
    """Training pathways; the outer fold is unseen by both the backbone and the combiner."""
    _STATE["train"] = torch.load(C.CACHE / "scores_train.pt", weights_only=False)
    jobs = [(arm, o, k) for arm in CROSSVAL_ARMS for o in range(C.FOLDS) for k in range(len(C.SEEDS))]
    rows = []
    for i, part in enumerate(parallel(_crossval_one, jobs, workers)):
        rows += part
        if (i + 1) % 15 == 0:
            log("cross-fitted", i + 1, "of", len(jobs))
    return pd.DataFrame(rows)


def development():
    """Final system on development pathways: combiner fitted on out-of-fold training scores, backbone on all training."""
    train = torch.load(C.CACHE / "scores_train.pt", weights_only=False)
    dev = torch.load(C.CACHE / "scores_dev.pt", weights_only=False)
    sources = ("motif", "vote", "walk")
    rows = []
    for seed in C.SEEDS:
        combiner = fusion.fit([(_table(r, sources, (r["fold"],), seed), r["target"]) for r in train], seed)
        torch.save(combiner, C.CACHE / f"combiner_seed{seed}.pt")
        for r in dev:
            motif = r["scores"][("partial", seed)]
            features = fusion.features(dict(motif=motif, vote=r["vote"], walk=r["walk"]), sources, r["tie"])
            for arm, score in (("motif_alone", motif), ("motif_head_only", r["scores"][("head", seed)]),
                               ("rules_rrf", r["rrf"]), ("motif_rules", combiner(features))):
                rows.append(_hits(arm, seed, r, score, condition=r["condition"]))
    return pd.DataFrame(rows)


def compare(name, frame):
    """Require every archived query once, then compare its hit count."""
    recorded = pd.read_csv(C.RECORDED / f"{name}_rows.csv.gz")
    keys = [k for k in ("arm", "seed", "condition", "path", "draw") if k in recorded]
    missing = set(keys + ["hits"]) - set(frame)
    if missing:
        raise ValueError(f"Missing comparison columns: {sorted(missing)}")
    joined = recorded.merge(frame, on=keys, how="left", suffixes=("_recorded", ""), validate="one_to_one", indicator=True)
    absent = int((joined["_merge"] != "both").sum())
    if absent:
        raise ValueError(f"Reproduction is missing {absent} archived query rows")
    by = [k for k in ("condition", "arm") if k in keys]
    return joined.assign(mismatch=joined.hits != joined.hits_recorded).groupby(by).agg(rows=("hits", "size"), hit_mismatches=("mismatch", "sum")).reset_index()


def evaluate(workers=2):
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    for name, frame, pairs, by in (("crossval", crossval(workers), CROSSVAL_PAIRS, ()),
                                   ("development", development(), DEV_PAIRS, ("condition",))):
        frame.to_csv(C.RESULTS / f"{name}_rows.csv.gz", index=False)
        levels, contrasts = summarize(frame, pairs, by)
        levels.to_csv(C.RESULTS / f"{name}_summary.csv", index=False)
        contrasts.to_csv(C.RESULTS / f"{name}_contrasts.csv", index=False)
        check = compare(name, frame)
        check.to_csv(C.RESULTS / f"{name}_vs_recorded.csv", index=False)
        log(name, "\n", levels.to_string(index=False), "\n", contrasts.to_string(index=False), "\n", check.to_string(index=False))
