"""End-to-end pipeline (and a single-query demo).

Strict rule (config.STRICT, the default): crossfit -> extend -> evaluate, on training pathways.
Version 1.0 replay (STRICT = False): prepare -> fit -> crossfit -> score -> evaluate, which adds the
development evaluation with models fitted on all training pathways. Reserved pathways are never read.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import shutil
import time

import numpy as np
import pandas as pd
import torch

from . import backbone as B, config as C, data, evidence, fusion, retrieval
from .evaluate import recall_at_k, summarize

ROWS, MODELS, FITTED = C.CACHE / "rows", C.CACHE / "models", C.CACHE / "crossfit"
SINGLE = [(f,) for f in range(C.FOLDS)]
PAIRS = list(combinations(range(C.FOLDS), 2))
RULE = "_strict" if C.STRICT else ""  # keeps strict models, scores and results apart from the version 1.0 replay
_STATE = {}  # per worker process


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def parallel(fn, jobs, workers, init=None):
    with ProcessPoolExecutor(max_workers=workers, initializer=init) as ex:
        yield from ex.map(fn, jobs)


# ---------------------------------------------------------------------------
# prepare: query, candidate list, query graph and frozen backbone layers, cached per query
# ---------------------------------------------------------------------------
def tag(held):
    return "-".join(map(str, held))


def row_file(condition, path, draw, held=()):
    """Under the strict rule a training row depends on the held-out folds and is cached per held-out set."""
    folder = ROWS / f"held{tag(held)}" if C.STRICT and held else ROWS
    return folder / f"{condition}_{path}_{draw}.pt"


def build_row(kg, models, u, draw, condition, held=(), wide=False):
    family = condition if condition.startswith("no_") else "full"
    q = data.make_query(kg, u, draw, "clean" if condition == "clean" else "hard")
    m = kg.masked_membership(u, held)
    r = retrieval.retrieve(kg, q.clues, m, family)
    pool = retrieval.wide_pool(kg, r, q.excluded) if wide else r["pool"]
    graph = B.query_graph(kg, np.r_[q.clues, pool], m, evidence=family)
    adj = B.adjacencies(graph)
    visible = ~np.isin(pool, q.excluded)
    return dict(path=int(kg.ids[u]), group=int(kg.groups[u]), draw=draw, condition=condition, clues=q.clues, pool=pool,
                visible=visible, target=np.isin(pool, q.truth) & visible, den=q.hidden,
                vote=r["vote"][pool], walk=r["walk"][pool], rrf=r["rrf"][pool], adj=adj,
                views={name: B.frozen_view(model, graph, adj, name) for name, model in models.items()})


def _init_prepare():
    _STATE.update(kg=data.load(), models={name: B.load_backbone(name) for name in C.CHECKPOINTS})


def _prepare_one(job):
    split, u, draw, condition, held = job
    kg, models = _STATE["kg"], _STATE["models"]
    dest = row_file(condition if split == "dev" else "train", int(kg.ids[u]), draw, held)
    if not dest.exists():
        use = models if split == "train" else {"motif": models["motif"]}
        torch.save(build_row(kg, use, u, draw, condition, held), dest)


def prepare(workers=2):
    kg = data.load()
    ROWS.mkdir(parents=True, exist_ok=True)
    jobs = [("train", u, d, "hard", ()) for u, d in data.training_queries(kg)]
    jobs += [("dev", int(u), d, cond, ()) for cond in C.DEV_CONDITIONS for d in C.DEV_DRAWS for u in kg.dev]
    for i, _ in enumerate(parallel(_prepare_one, jobs, workers, _init_prepare)):
        if (i + 1) % 1000 == 0:
            log("prepared", i + 1, "of", len(jobs))


def load_row(path, draw, condition="train", held=()):
    return torch.load(row_file(condition, path, draw, held), map_location="cpu", weights_only=False)


# ---------------------------------------------------------------------------
# fit: fine-tune MOTIF on all training pathways, for the development evaluation
# ---------------------------------------------------------------------------
def model_file(backbone, scope, held, seed):
    name = "all" if held is None else tag(held) + RULE
    return MODELS / f"{backbone}_{scope}_held{name}_seed{seed}.pt"


def fit_jobs():
    return [("motif", scope, None, seed) for scope in ("partial", "head") for seed in C.SEEDS]


def _fit_one(job):
    backbone, scope, held, seed = job
    kg = data.load()
    paths = [int(kg.ids[u]) for u in sorted(kg.train) if held is None or kg.folds[int(u)] not in held]
    net, losses = B.fine_tune(backbone, seed, lambda draw: [load_row(p, draw, held=held or ()) for p in paths], scope)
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
# crossfit: one held-out set at a time, fit both backbones without its folds, then score those folds
# ---------------------------------------------------------------------------
def _record(row):
    vis = np.flatnonzero(row["visible"])
    return dict(path=row["path"], group=row["group"], draw=row["draw"], condition=row["condition"], den=row["den"],
                tie=data.load().tie[row["pool"][vis]], target=row["target"][vis], pool=row["pool"], clues=row["clues"],
                vote=row["vote"].astype(np.float32)[vis], walk=row["walk"].astype(np.float32)[vis],
                rrf=row["rrf"][vis], vis=vis, scores={})


@torch.no_grad()
def _score_held(held):
    """Queries of the held-out folds, scored by the models that never saw those folds."""
    kg = data.load()
    nets = {(b, s): load_net(b, "partial", held, s) for b in ("motif", "ultra") for s in C.SEEDS}
    out = []
    for u, draw in data.training_queries(kg):
        if kg.folds[u] in held:
            row = load_row(int(kg.ids[u]), draw, held=held)
            rec = dict(_record(row), u=u, fold=kg.folds[u])
            for (b, s), net in nets.items():
                rec["scores"][(b, s)] = net(row, b).numpy()[rec["vis"]]
            out.append(rec)
    return out


def crossfit(workers=2):
    """Under the strict rule the training rows are first rebuilt with every membership record of the held-out
    folds deleted, and discarded afterwards: they are large, and later steps need only the scores."""
    kg = data.load()
    for folder in (MODELS, FITTED, C.RESULTS):
        folder.mkdir(parents=True, exist_ok=True)
    for held in SINGLE + PAIRS:
        dest = FITTED / f"held{tag(held)}{RULE}.pt"
        if dest.exists():
            continue
        rows = row_file("train", 0, 0, held).parent
        if C.STRICT:
            rows.mkdir(parents=True, exist_ok=True)
            list(parallel(_prepare_one, [("train", u, d, "hard", held) for u, d in data.training_queries(kg)], workers, _init_prepare))
        jobs = [(b, "partial", held, seed) for b in ("motif", "ultra") for seed in C.SEEDS]
        logs = list(parallel(_fit_one, [j for j in jobs if not model_file(*j).exists()], workers))
        if logs:
            pd.DataFrame(logs).to_csv(C.RESULTS / "training_log.csv", mode="a", index=False, header=not (C.RESULTS / "training_log.csv").exists())
        torch.save(_score_held(held), dest)
        if C.STRICT:
            shutil.rmtree(rows)
        log("cross-fitted held-out set", tag(held))


# ---------------------------------------------------------------------------
# extend (strict rule): path evidence for every scored query; clean input and the wide list for single folds
# ---------------------------------------------------------------------------
@torch.no_grad()
def _extend_one(held):
    kg, motif = _STATE["kg"], _STATE["models"]["motif"]
    dest = FITTED / f"extended{tag(held)}.pt"
    if dest.exists():
        return held
    count = lambda r: evidence.counts(kg, r["clues"], r["pool"][r["vis"]], kg.masked_membership(r["u"], held))  # noqa: E731
    out = dict(hard=torch.load(FITTED / f"held{tag(held)}{RULE}.pt", weights_only=False))
    for r in out["hard"]:
        r["evidence"] = count(r)
    if len(held) == 1:
        nets = {s: load_net("motif", "partial", held, s) for s in C.SEEDS}
        for name, condition, wide in (("clean", "clean", False), ("hard_wide", "hard", True), ("clean_wide", "clean", True)):
            out[name] = []
            for r in out["hard"]:
                row = build_row(kg, {"motif": motif}, r["u"], r["draw"], condition, held, wide)
                rec = dict(_record(row), u=r["u"], fold=r["fold"])
                rec["scores"] = {("motif", s): net(row).numpy()[rec["vis"]] for s, net in nets.items()}
                rec["evidence"] = count(rec)
                out[name].append(rec)
    torch.save(out, dest)
    return held


def extend(workers=2):
    for held in parallel(_extend_one, SINGLE + PAIRS, workers, _init_prepare):
        log("extended held-out set", tag(held))


# ---------------------------------------------------------------------------
# score: development queries, by models fitted on all training pathways
# ---------------------------------------------------------------------------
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
    torch.save(_score_dev(), C.CACHE / "scores_dev.pt")
    log("scored development queries")


# ---------------------------------------------------------------------------
# evaluate: nested cross-fitting on training pathways, then the development evaluation
# ---------------------------------------------------------------------------
# arm -> (score sources, combiner hidden units, loss); hidden None means the backbone score alone, no combiner,
# and "evidence" means the path-evidence scorer in place of the combiner (strict rule only)
CROSSVAL_ARMS = {
    "motif_alone": (("motif",), None, None),
    "ultra_alone": (("ultra",), None, None),
    "rules_only": (("vote", "walk"), 16, "pairwise"),
    "motif_rules": (("motif", "vote", "walk"), 16, "pairwise"),
    "ultra_rules": (("ultra", "vote", "walk"), 16, "pairwise"),
    "motif_rules_linear_pairwise": (("motif", "vote", "walk"), 0, "pairwise"),
    "motif_rules_linear_pointwise": (("motif", "vote", "walk"), 0, "pointwise"),
    "motif_rules_evidence": (("motif", "vote", "walk"), "evidence", "pairwise"),  # also scored on the wide list, as ..._256
}
CROSSVAL_PAIRS = [("motif_rules", "rules_only"), ("ultra_rules", "rules_only"), ("motif_rules", "motif_alone"),
                  ("ultra_rules", "ultra_alone"), ("motif_alone", "ultra_alone"), ("motif_rules", "ultra_rules"),
                  ("motif_rules_linear_pairwise", "motif_rules_linear_pointwise"),
                  ("motif_rules_evidence", "motif_rules"), ("motif_rules_evidence_256", "motif_rules_evidence")]
DEV_PAIRS = [("motif_rules", "motif_alone"), ("motif_alone", "motif_head_only"), ("motif_alone", "rules_rrf")]


def _load_crossfit():
    """held-out set -> {input and list -> records of its scored queries}."""
    if C.STRICT:
        return {held: torch.load(FITTED / f"extended{tag(held)}.pt", weights_only=False) for held in SINGLE + PAIRS}
    return {held: dict(hard=torch.load(FITTED / f"held{tag(held)}.pt", weights_only=False)) for held in SINGLE + PAIRS}


def _table(r, sources, seed):
    """Combiner features of one query, from the scores of the models that held out its fold(s)."""
    scores = {s: r[s] if s in ("vote", "walk") else r["scores"][(s, seed)] for s in sources}
    return fusion.features(scores, sources, r["tie"])


def _hits(arm, seed, r, score, **extra):
    hits, recall = recall_at_k(score, r["tie"], r["target"], r["den"])
    return dict(arm=arm, seed=seed, **extra, path=r["path"], group=r["group"], draw=r["draw"], hits=hits, recall=recall)


def _crossval_one(job):
    arm, outer, k = job
    sources, hidden, loss = CROSSVAL_ARMS[arm]
    seed, recs = C.SEEDS[k], _STATE["train"]
    tests = recs[(outer,)]
    if hidden is None:
        return [_hits(arm, seed, r, r["scores"][(sources[0], seed)], fold=outer, condition="hard") for r in tests["hard"]]
    # The combiner learns from inner scores: models that held out both the query's fold and the outer fold.
    inner = [r for j in range(C.FOLDS) if j != outer for r in recs[tuple(sorted((j, outer)))]["hard"] if r["fold"] == j]
    if hidden == "evidence":
        scorer = evidence.fit([_table(r, sources, seed) for r in inner], [evidence.scale(r["evidence"]) for r in inner], [r["target"] for r in inner], seed)
        return [_hits(arm + ("_256" if name.endswith("wide") else ""), seed, r, scorer(_table(r, sources, seed), evidence.scale(r["evidence"])),
                      fold=outer, condition=name.split("_")[0]) for name, test in tests.items() for r in test]
    combiner = fusion.fit([(_table(r, sources, seed), r["target"]) for r in inner], seed, hidden, loss)
    names = ("hard", "clean") if arm == "motif_rules" and "clean" in tests else ("hard",)
    return [_hits(arm, seed, r, combiner(_table(r, sources, seed)), fold=outer, condition=name) for name in names for r in tests[name]]


def crossval(workers=2):
    """Training pathways; the outer fold is unseen by both the backbone and the combiner."""
    _STATE["train"] = _load_crossfit()
    arms = [a for a in CROSSVAL_ARMS if C.STRICT or CROSSVAL_ARMS[a][1] != "evidence"]
    jobs = [(arm, o, k) for arm in arms for o in range(C.FOLDS) for k in range(len(C.SEEDS))]
    rows = []
    for i, part in enumerate(parallel(_crossval_one, jobs, workers)):
        rows += part
        if (i + 1) % 15 == 0:
            log("cross-fitted", i + 1, "of", len(jobs))
    return pd.DataFrame(rows)


def development():
    """Final system on development pathways: combiner fitted on out-of-fold training scores, backbone on all training."""
    train = sorted((r for f in SINGLE for r in _STATE["train"][f]["hard"]), key=lambda r: (r["u"], r["draw"]))
    dev = torch.load(C.CACHE / "scores_dev.pt", weights_only=False)
    sources = ("motif", "vote", "walk")
    rows = []
    for seed in C.SEEDS:
        combiner = fusion.fit([(_table(r, sources, seed), r["target"]) for r in train], seed)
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
    # The development evaluation belongs to version 1.0; the strict system has not been scored on development pathways.
    runs = [("crossval_strict", crossval(workers), CROSSVAL_PAIRS, ("condition",))] if C.STRICT else \
           [("crossval", crossval(workers), CROSSVAL_PAIRS, ()), ("development", development(), DEV_PAIRS, ("condition",))]
    for name, frame, pairs, by in runs:
        frame.to_csv(C.RESULTS / f"{name}_rows.csv.gz", index=False)
        levels, contrasts = summarize(frame, pairs, by)
        levels.to_csv(C.RESULTS / f"{name}_summary.csv", index=False)
        contrasts.to_csv(C.RESULTS / f"{name}_contrasts.csv", index=False)
        check = compare(name, frame)
        check.to_csv(C.RESULTS / f"{name}_vs_recorded.csv", index=False)
        log(name, "\n", levels.to_string(index=False), "\n", contrasts.to_string(index=False), "\n", check.to_string(index=False))
