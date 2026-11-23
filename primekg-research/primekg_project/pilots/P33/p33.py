"""P33: learned input reliability. Protocol in EXPERIMENT_PLAN.md (committed before this file).

    python p33.py <package directory> scorers|gates|estimator|run|analyse

Uses the functions, frozen networks and cache of the revised package (primekg-pathway-completion, strict rule).
Nothing in the package is changed. Scratch files go to <package>/cache/p33; results to ./results.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy import sparse
from torch import nn

PACKAGE = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(PACKAGE))
from pathway_completion import backbone as B, config as C, data, evidence, fusion, pipeline as P, retrieval  # noqa: E402
from pathway_completion.evaluate import recall_at_k, summarize  # noqa: E402

assert C.STRICT, "P33 is defined under the strict rule"
HERE = Path(__file__).resolve().parent
OUT, WORK = HERE / "results", PACKAGE / "cache" / "p33"
SOURCES = ("motif", "vote", "walk")
ONES = np.ones(C.N_CLUES)
CHUNK = 60
_S: dict = {}


# ---------------------------------------------------------------------------
# The mechanism: one weight per supplied protein, entering the rules, the query links and the evidence pooling
# ---------------------------------------------------------------------------
def per_input_walks(kg, clues: np.ndarray, m) -> np.ndarray:
    """The package's walk rule before its geometric mean: one column of visit rates per supplied protein."""
    interactions, functions = (kg.P > 0).astype(float), (kg.G > 0).astype(float)
    a = sparse.bmat([[interactions, m.T, functions], [m, None, None], [functions.T, None, None]], format="csr")
    links = np.asarray(a.sum(0)).ravel()
    transition = (a @ sparse.diags(1 / np.maximum(links, 1))).tocsr()
    n = len(kg.cand)
    start = np.zeros((transition.shape[0], len(clues)))
    start[clues, np.arange(len(clues))] = 1.0
    visits = start.copy()
    for _ in range(C.WALK_STEPS):
        visits = C.WALK_RESTART * start + (1.0 - C.WALK_RESTART) * (transition @ visits)
    return visits[:n] / np.maximum(links[:n, None], 1.0)


def rules(kg, clues: np.ndarray, m, w: np.ndarray) -> dict:
    """Vote and walk with weighted inputs. Equal to retrieval.retrieve when every weight is 1."""
    overlap = np.asarray(m[:, clues] @ w).ravel()
    weights = (overlap / np.maximum(1, kg.sizes[kg.train] + w.sum() - overlap)) ** 2
    vote = np.asarray(m.T @ weights).ravel()
    walk = np.exp((np.log(per_input_walks(kg, clues, m) + 1e-12) * w).sum(1) / w.sum())
    allowed = np.setdiff1d(np.arange(len(kg.cand)), clues)  # a supplied protein is never a candidate
    by_vote, by_walk = retrieval.rank(kg, vote, allowed), retrieval.rank(kg, walk, allowed)
    rv = np.full(len(kg.cand), len(kg.cand))
    rw = rv.copy()
    rv[by_vote], rw[by_walk] = np.arange(len(by_vote)), np.arange(len(by_walk))
    return dict(vote=vote, walk=walk, best=np.minimum(rv, rw), by_vote=rv)


def weight_links(adj: list, w: np.ndarray) -> list:
    """Scale the five query links (query node 0, supplied protein i at node 1 + i) in both directions."""
    wt = torch.as_tensor(w, dtype=torch.float32)
    out = list(adj)
    for relation, query_side in ((0, 0), (3, 1)):  # relation 0: row 0 receives; its inverse 3: column 0 sends
        a = adj[relation]
        index, values = a.indices(), a.values().clone()
        link = index[query_side] == 0
        assert int(link.sum()) == C.N_CLUES
        values[link] = wt[index[1 - query_side][link] - 1]
        out[relation] = torch.sparse_coo_tensor(index, values, a.shape).coalesce()
    return out


def scale_w(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """evidence.scale with a weighted query mean."""
    if np.all(w == 1):
        return evidence.scale(x)
    x, ww = x.astype(np.float64), np.asarray(w, dtype=np.float64)[None, :, None]
    mean = (x * ww).sum((0, 1)) / (ww.sum() * x.shape[0])
    return np.arcsinh(x / np.where(mean > 0, mean, 1.0)).astype(np.float32)


def scorer_parts(fn) -> dict:
    """The fitted model and its standardisation, read from the function evidence.fit returns."""
    p = dict(zip(fn.__code__.co_freevars, (c.cell_contents for c in fn.__closure__)))
    return dict(state=p["model"].state_dict(), mu=p["mu"], sd=p["sd"], emu=p["emu"], esd=p["esd"])


def load_scorers() -> dict:
    out = {}
    for key, p in torch.load(WORK / "scorers.pt", weights_only=False).items():
        model = evidence.Scorer(2 * len(SOURCES), len(evidence.KINDS))
        model.load_state_dict(p["state"])
        out[key] = dict(p, model=model.eval())
    return out


@torch.no_grad()
def scorer_score(p: dict, table: np.ndarray, ev: np.ndarray, w: np.ndarray) -> np.ndarray:
    """The P27a scorer with weighted pooling over the supplied proteins. Its weights are unchanged."""
    x = torch.tensor((table - p["mu"]) / p["sd"], dtype=torch.float32)
    e = torch.tensor((ev - p["emu"]) / p["esd"], dtype=torch.float32)
    h = p["model"].phi(e)
    wt = torch.as_tensor(w, dtype=torch.float32)[None, :, None]
    pooled = torch.cat([x, (h * wt).sum(1) / wt.sum(), (h * wt).max(1).values], -1)
    return p["model"].rho(pooled).squeeze(-1).numpy()


def assert_masked(kg, m, u: int, held: tuple) -> None:
    hidden = (kg.groups[kg.train] == kg.groups[u]) | np.isin(kg.train_fold, held)
    assert m[np.flatnonzero(hidden)].nnz == 0, "a held-out or own-group membership is visible"


@torch.no_grad()
def answer(kg, q, m, held: tuple, w_rules, w_graph, w_evidence, cache: dict) -> dict:
    """One query through the current system with the given weights. Returns per-seed scores and the candidates."""
    key_r = tuple(np.round(w_rules, 12))
    if key_r not in cache:
        r = rules(kg, q.clues, m, w_rules)
        cache[key_r] = (r, retrieval.wide_pool(kg, r, q.excluded))
    r, pool = cache[key_r]
    key_g = (key_r, tuple(np.round(w_graph, 12)))
    if key_g not in cache:
        graph = B.query_graph(kg, np.r_[q.clues, pool], m)
        adj = weight_links(B.adjacencies(graph), w_graph)
        row = dict(pool=pool, adj=adj, views={"motif": B.frozen_view(_S["motif"], graph, adj, "motif")})
        vis = np.flatnonzero(~np.isin(pool, q.excluded))
        cand = pool[vis]
        cache[key_g] = dict(cand=cand, tie=kg.tie[cand], target=np.isin(cand, q.truth),
                            motif={s: net(row).numpy()[vis] for s, net in _S["nets"][held].items()},
                            evidence=evidence.counts(kg, q.clues, cand, m))
    g = cache[key_g]
    ev = scale_w(g["evidence"], w_evidence)
    final = {}
    for s in C.SEEDS:
        scores = dict(motif=g["motif"][s], vote=r["vote"][g["cand"]].astype(np.float32), walk=r["walk"][g["cand"]].astype(np.float32))
        final[s] = scorer_score(_S["scorers"][(held[0], s)], fusion.features(scores, SOURCES, g["tie"]), ev, w_evidence)
    return dict(g, final=final)


# ---------------------------------------------------------------------------
# The reliability estimator
# ---------------------------------------------------------------------------
def reliability_features(kg, clues: np.ndarray, m) -> np.ndarray:
    """[supplied protein, 18]: path evidence to the other four (mean and maximum of eight kinds); leave-one-out vote."""
    ev = evidence.counts(kg, clues, clues, m).astype(np.float64)  # [as candidate, as supplied, kind]
    off = ~np.eye(len(clues), dtype=bool)
    mean = ev[off].mean(0)
    x = np.arcsinh(ev / np.where(mean > 0, mean, 1.0))
    between = np.stack([np.r_[x[i, off[i]].mean(0), x[i, off[i]].max(0)] for i in range(len(clues))])
    loo = []
    for i in range(len(clues)):
        w = np.ones(len(clues))
        w[i] = 0.0
        overlap = np.asarray(m[:, clues] @ w).ravel()
        vote = np.asarray(m.T @ ((overlap / np.maximum(1, kg.sizes[kg.train] + w.sum() - overlap)) ** 2)).ravel()
        loo.append([float((vote > vote[clues[i]]).mean()), float(vote[clues[i]] > 0)])
    return np.c_[between, np.array(loo)].astype(np.float32)


class Estimator(nn.Module):
    """Reads each supplied protein's numbers beside the mean over the five; shared weights, so order cannot matter."""

    def __init__(self, d: int = 18, hidden: int = 16):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(2 * d, hidden), nn.ReLU(), nn.Linear(hidden, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # [query, supplied protein, d]
        return self.net(torch.cat([x, x.mean(1, keepdim=True).expand_as(x)], -1)).squeeze(-1)


def fit_estimator(x: np.ndarray, y: np.ndarray, seed: int):
    """The combiner's recipe with binary cross-entropy. x: [query, 5, 18]; y: 1 genuine, 0 substituted."""
    torch.manual_seed(seed)
    mu, sd = x.reshape(-1, x.shape[-1]).mean(0), x.reshape(-1, x.shape[-1]).std(0) + 1e-8
    xt, yt = torch.tensor((x - mu) / sd, dtype=torch.float32), torch.tensor(y, dtype=torch.float32)
    model = Estimator(x.shape[-1])
    optimizer = torch.optim.AdamW(model.parameters(), lr=C.COMBINER["lr"], weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    for _ in range(C.COMBINER["epochs"]):
        order = rng.permutation(len(xt))
        for i in range(0, len(order), C.COMBINER["batch"]):
            batch = order[i:i + C.COMBINER["batch"]]
            loss = nn.functional.binary_cross_entropy_with_logits(model(xt[batch]), yt[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    model.eval()
    return lambda z: torch.sigmoid(model(torch.tensor((z - mu) / sd, dtype=torch.float32))).detach().numpy()


def _features_one(fold: int) -> dict:
    """Features of every training query, hard and clean, with fold `fold` deleted from the graph."""
    kg, rows, xs, ys = _S["kg"], [], [], []
    for u, draw in data.training_queries(kg):
        m = kg.masked_membership(u, (fold,))
        assert_masked(kg, m, u, (fold,))
        for kind in ("hard", "clean"):
            q = data.make_query(kg, u, draw, kind)
            y = np.ones(C.N_CLUES, dtype=np.float32)
            if kind == "hard":
                y[q.replaced] = 0.0
            rows.append((u, draw, kind, int(kg.folds[u])))
            xs.append(reliability_features(kg, q.clues, m))
            ys.append(y)
    return dict(fold=fold, rows=rows, x=np.stack(xs), y=np.stack(ys))


def estimator() -> None:
    """Stage B: fit on four folds with the fifth deleted, apply to the fifth; save probabilities and detection."""
    t0, probability = time.time(), {}
    with mp.get_context("fork").Pool(2, _init) as pool:
        for f in pool.imap_unordered(_features_one, range(C.FOLDS)):
            test = np.array([r[3] == f["fold"] for r in f["rows"]])
            fitted = [fit_estimator(f["x"][~test], f["y"][~test], s) for s in C.SEEDS]
            p = np.stack([g(f["x"][test]) for g in fitted])  # [seed, query, supplied protein]
            for j, i in enumerate(np.flatnonzero(test)):
                u, draw, kind, _ = f["rows"][i]
                probability[(u, draw, kind)] = dict(p=p[:, j], y=f["y"][i])
            print(f"fold {f['fold']}: {int((~test).sum())} training and {int(test.sum())} test queries, {time.time() - t0:.0f}s", flush=True)
    torch.save(probability, WORK / "reliability.pt")
    json.dump(detection(probability), open(OUT / "detection.json", "w"), indent=1)
    print(json.dumps(detection(probability), indent=1))


def auc(score: np.ndarray, positive: np.ndarray) -> float:
    order = np.argsort(score, kind="stable")
    rank = np.empty(len(score))
    rank[order] = np.arange(1, len(score) + 1)
    for v in np.unique(score[pd.Series(score).duplicated(keep=False).to_numpy()]):  # midranks for ties
        rank[score == v] = rank[score == v].mean()
    n1, n0 = positive.sum(), (~positive).sum()
    return float((rank[positive].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def detection(probability: dict) -> dict:
    """How well the mean probability over seeds separates substitutes from genuine inputs."""
    hard = [(v["p"].mean(0), v["y"]) for (u, d, kind), v in probability.items() if kind == "hard"]
    clean = [v["p"].mean(0) for (u, d, kind), v in probability.items() if kind == "clean"]
    p, y = np.concatenate([a for a, _ in hard]), np.concatenate([b for _, b in hard]).astype(bool)
    lowest = np.array([b[a.argmin()] == 0 for a, b in hard])
    both_p = np.r_[p, np.concatenate(clean)]
    both_y = np.r_[y, np.ones(5 * len(clean), dtype=bool)]
    return dict(
        queries_hard=len(hard), queries_clean=len(clean),
        auc_hard=round(auc(p, y), 4), auc_hard_and_clean=round(auc(both_p, both_y), 4),
        lowest_is_substitute=round(float(lowest.mean()), 4), chance=0.2,
        mean_probability_substitute=round(float(p[~y].mean()), 4),
        mean_probability_genuine_hard=round(float(p[y].mean()), 4),
        mean_probability_genuine_clean=round(float(np.concatenate(clean).mean()), 4),
        mean_lowest_probability_clean=round(float(np.mean([c.min() for c in clean])), 4),
        clean_queries_with_an_input_below_half=round(float(np.mean([c.min() < 0.5 for c in clean])), 4),
        hard_queries_with_substitute_below_half=round(float(np.mean([a[b == 0][0] < 0.5 for a, b in hard])), 4))


# ---------------------------------------------------------------------------
# Frozen P27a scorers, refitted exactly as the package's evaluation does
# ---------------------------------------------------------------------------
def _scorer_one(job: tuple) -> tuple:
    outer, seed = job
    inner = [r for j in range(C.FOLDS) if j != outer for r in _S["pairs"][tuple(sorted((j, outer)))] if r["fold"] == j]
    fn = evidence.fit([P._table(r, SOURCES, seed) for r in inner], [evidence.scale(r["evidence"]) for r in inner],
                      [r["target"] for r in inner], seed)
    return (outer, seed), scorer_parts(fn)


def scorers() -> None:
    _S["pairs"] = {held: torch.load(P.FITTED / f"extended{P.tag(held)}.pt", weights_only=False)["hard"] for held in P.PAIRS}
    with mp.get_context("fork").Pool(2) as pool:
        out = dict(pool.imap_unordered(_scorer_one, [(o, s) for o in range(C.FOLDS) for s in C.SEEDS]))
    torch.save(out, WORK / "scorers.pt")
    print("fitted", len(out), "scorers")


# ---------------------------------------------------------------------------
# Stages A and C
# ---------------------------------------------------------------------------
def _init() -> None:
    _S.update(kg=data.load(), motif=B.load_backbone("motif"), nets={})
    if (WORK / "scorers.pt").exists():
        _S["scorers"] = load_scorers()
    if (WORK / "reliability.pt").exists():
        _S["reliability"] = torch.load(WORK / "reliability.pt", weights_only=False)


def _nets(held: tuple) -> None:
    if held not in _S["nets"]:
        _S["nets"][held] = {s: P.load_net("motif", "partial", held, s) for s in C.SEEDS}


def arms_for(kg, q, kind: str, u: int, draw: int) -> dict:
    """arm -> (weights for rules, for query links, for evidence pooling)."""
    r = _S["reliability"][(u, draw, kind)]["p"].mean(0).astype(np.float64)
    shift = 1 + int(np.random.default_rng([977, int(kg.ids[u]), draw]).integers(C.N_CLUES - 1))
    drop = ONES.copy()
    if r.min() < 0.5:
        drop[r.argmin()] = 0.0
    arms = dict(base=(ONES, ONES, ONES), learned=(r, r, r), shuffled=(np.roll(r, shift),) * 3, removal=(drop,) * 3)
    if kind == "hard":
        oracle = ONES.copy()
        oracle[q.replaced] = 0.0
        arms.update(oracle_rules=(oracle, ONES, ONES), oracle_graph=(ONES, oracle, ONES),
                    oracle_evidence=(ONES, ONES, oracle), oracle_all=(oracle, oracle, oracle))
    return arms


def _run_one(job: tuple) -> str:
    fold, part, queries = job
    dest = WORK / f"run_{fold}_{part}.pt"
    if dest.exists():
        return dest.name
    kg, held = _S["kg"], (fold,)
    _nets(held)
    rows, tops = [], []
    for u, draw in queries:
        m = kg.masked_membership(u, held)
        assert_masked(kg, m, u, held)
        for kind in ("hard", "clean"):
            q, cache = data.make_query(kg, u, draw, kind), {}
            for arm, (wr, wg, we) in arms_for(kg, q, kind, u, draw).items():
                a = answer(kg, q, m, held, wr, wg, we, cache)
                for s in C.SEEDS:
                    hits, recall = recall_at_k(a["final"][s], a["tie"], a["target"], q.hidden)
                    top = np.lexsort((a["tie"], -a["final"][s].astype(np.float64)))[:C.TOP_K]
                    rows.append(dict(arm=arm, seed=s, fold=fold, condition=kind, path=int(kg.ids[u]), group=int(kg.groups[u]),
                                     draw=draw, hits=hits, recall=recall, on_list=int(a["target"].sum()), den=int(q.hidden)))
                    if arm in ("base", "learned", "oracle_all"):
                        tops.append((arm, s, kind, int(kg.ids[u]), draw, a["cand"][top].astype(np.int32), a["target"][top]))
    torch.save(dict(rows=rows, tops=tops), dest)
    return dest.name


def jobs() -> list:
    kg, out = data.load(), []
    for fold in range(C.FOLDS):
        queries = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == fold]
        out += [(fold, i // CHUNK, queries[i:i + CHUNK]) for i in range(0, len(queries), CHUNK)]
    return out


def run() -> None:
    todo, t0 = jobs(), time.time()
    with mp.get_context("fork").Pool(2, _init) as pool:
        for n, name in enumerate(pool.imap_unordered(_run_one, todo), 1):
            if n % 5 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} parts, {time.time() - t0:.0f}s", flush=True)


# ---------------------------------------------------------------------------
# Gates (EXPERIMENT_PLAN.md): run before the estimator and before any arm is measured
# ---------------------------------------------------------------------------
def gates() -> None:
    _init()
    kg, held, report = _S["kg"], (0,), {}
    _nets(held)
    recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
    recorded = recorded[recorded.arm == "motif_rules_evidence_256"].set_index(["condition", "path", "draw", "seed"]).hits
    queries = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == 0]
    rng = np.random.default_rng(33)
    same = total = 0
    for u, draw in queries:  # gate 1: every weight 1 reproduces the record, fold 0, hard and clean
        m = kg.masked_membership(u, held)
        assert_masked(kg, m, u, held)  # gate 3
        for kind in ("hard", "clean"):
            q = data.make_query(kg, u, draw, kind)
            a = answer(kg, q, m, held, ONES, ONES, ONES, {})
            for s in C.SEEDS:
                hits, _ = recall_at_k(a["final"][s], a["tie"], a["target"], q.hidden)
                same += int(hits == recorded[(kind, int(kg.ids[u]), draw, s)])
                total += 1
    report["gate1_rows_equal_to_record"] = [same, total]
    worst_vote = worst_walk = worst_order = worst_estimator = 0.0
    for u, draw in queries[:40]:
        m, q = kg.masked_membership(u, held), data.make_query(kg, u, draw, "hard")
        oracle = ONES.copy()
        oracle[q.replaced] = 0.0
        mine, theirs = rules(kg, q.clues, m, oracle), retrieval.retrieve(kg, np.delete(q.clues, q.replaced), m)
        worst_vote = max(worst_vote, float(np.abs(mine["vote"] - theirs["vote"]).max()))  # gate 2
        worst_walk = max(worst_walk, float(np.abs(mine["walk"] / theirs["walk"] - 1).max()))
        w, perm = rng.uniform(0.05, 1.0, C.N_CLUES), rng.permutation(C.N_CLUES)  # gate 4: order invariance
        a = answer(kg, q, m, held, w, w, w, {})
        b = answer(kg, replace(q, clues=q.clues[perm]), m, held, w[perm], w[perm], w[perm], {})
        assert np.array_equal(a["cand"], b["cand"])
        worst_order = max(worst_order, max(float(np.abs(a["final"][s] - b["final"][s]).max()) for s in C.SEEDS))
        f = reliability_features(kg, q.clues, m)
        worst_estimator = max(worst_estimator, float(np.abs(reliability_features(kg, q.clues[perm], m) - f[perm]).max()))
    report.update(gate2_largest_vote_difference=worst_vote, gate2_largest_relative_walk_difference=worst_walk,
                  gate4_largest_score_change_under_permutation=worst_order, gate4_largest_feature_change_under_permutation=worst_estimator,
                  gate3_masking="asserted on every query")
    model = Estimator()
    x = torch.randn(7, C.N_CLUES, 18)
    perm = torch.randperm(C.N_CLUES)
    report["gate4_estimator_equivariance"] = float((model(x)[:, perm] - model(x[:, perm])).abs().max())
    report["estimator_weights"] = sum(p.numel() for p in model.parameters())
    report["passed"] = bool(same == total and worst_vote < 1e-9 and worst_walk < 1e-9 and worst_order < 1e-4
                            and worst_estimator < 1e-5 and report["gate4_estimator_equivariance"] < 1e-5)
    json.dump(report, open(OUT / "gates.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    step = sys.argv[2]
    if step == "analyse":
        from analyse import analyse  # noqa: E402
        analyse(WORK, OUT, C)
    else:
        dict(scorers=scorers, gates=gates, estimator=estimator, run=run)[step]()
