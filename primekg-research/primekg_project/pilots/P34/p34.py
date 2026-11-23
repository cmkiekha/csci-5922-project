"""P34: a small trained graph network that keeps the five inputs' signals separate. Protocol in EXPERIMENT_PLAN.md.

    python p34.py <package directory> gates|select|run|detect|analyse

Uses the revised package (strict rule), its cached networks and P33's frozen scorers (cache/p33/scorers.pt).
Nothing in the package is changed. Scratch files go to <package>/cache/p34; results to ./results.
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
import torch.nn.functional as F
from torch import nn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "P33"))
import p33  # noqa: E402
from p33 import B, C, ONES, P, SOURCES, assert_masked, data, evidence, fusion, load_scorers, recall_at_k, retrieval, scorer_score, summarize  # noqa: E402

OUT, WORK = HERE / "results", p33.PACKAGE / "cache" / "p34"
ARMS = ("separate", "merged", "nongraph")
D, LAYERS, RELATIONS, PASSES = 32, 3, 6, (5, 10, 15)
KINDS = ("hard", "clean", "near")
S: dict = {}


# ---------------------------------------------------------------------------
# Inputs: the graph-near substitute, the local graph, the frozen reference score
# ---------------------------------------------------------------------------
def near_query(kg, u: int, draw: int):
    """Hard input with the substitute drawn from the replaced member's interaction partners that are not members."""
    q = data.make_query(kg, u, draw, "hard")
    last = int(q.excluded[C.N_CLUES - 1])
    partners = np.setdiff1d(kg.P[last].nonzero()[1], np.r_[q.truth, last])
    if len(partners) == 0:
        return q, True
    degree_bin = np.floor(np.log2(np.maximum(1.0, kg.degree))).astype(int)
    function_bin = np.floor(np.log2(1 + kg.n_functions)).astype(int)
    delta = np.abs(degree_bin[partners] - degree_bin[last]) + np.abs(function_bin[partners] - function_bin[last])
    substitute = int(np.random.default_rng([582, int(kg.ids[u]), draw]).choice(partners[delta == delta.min()]))
    clues = q.clues.copy()
    clues[q.replaced] = substitute
    return replace(q, clues=clues, excluded=np.r_[q.excluded[:C.N_CLUES], substitute]), False


def operator(graph) -> tuple:
    """Mean aggregation per relation as one sparse matrix [relation * n + receiver, sender], query node removed."""
    ei, et, n = graph.edge_index.numpy(), graph.edge_type.numpy(), int(graph.num_nodes)
    keep = (ei[0] != 0) & (ei[1] != 0)
    row, col = et[keep].astype(np.int64) * n + ei[0][keep], ei[1][keep].astype(np.int64)
    key, count = np.unique(row * n + col, return_counts=True)
    row, col = key // n, key % n
    degree = np.bincount(row, weights=count, minlength=RELATIONS * n)
    return np.stack([row, col]).astype(np.int32), (count / degree[row]).astype(np.float32)


@torch.no_grad()
def prepare(kg, q, m, held: tuple, outer: int, kind: str, u: int, draw: int, fallback: bool = False) -> dict:
    """One query through the frozen current system (P31-B), with the local graph the new network reads."""
    r = retrieval.retrieve(kg, q.clues, m)
    pool = retrieval.wide_pool(kg, r, q.excluded)
    graph = B.query_graph(kg, np.r_[q.clues, pool], m)
    adj = B.adjacencies(graph)
    row = dict(pool=pool, adj=adj, views={"motif": B.frozen_view(S["motif"], graph, adj, "motif")})
    vis = np.flatnonzero(~np.isin(pool, q.excluded))
    cand = pool[vis]
    tie, ev, ref = kg.tie[cand], evidence.scale(evidence.counts(kg, q.clues, cand, m)), {}
    for s, net in S["nets"][held].items():
        scores = dict(motif=net(row).numpy()[vis], vote=r["vote"][cand].astype(np.float32), walk=r["walk"][cand].astype(np.float32))
        ref[s] = scorer_score(S["scorers"][(outer, s)], fusion.features(scores, SOURCES, tie), ev, ONES).astype(np.float32)
    index, value = operator(graph)
    return dict(fold=int(kg.folds[u]), path=int(kg.ids[u]), group=int(kg.groups[u]), draw=draw, kind=kind, tie=tie,
                target=np.isin(cand, q.truth), den=int(q.hidden), ref=ref, ev=ev, n=int(graph.num_nodes), op_idx=index, op_val=value,
                nodes=(1 + C.N_CLUES + vis).astype(np.int64), cand=cand.astype(np.int32), fallback=fallback)


def _init() -> None:
    S.update(kg=data.load(), motif=B.load_backbone("motif"), scorers=load_scorers(), nets={})


def _build(job: tuple) -> list:
    held, outer, queries, kinds = job
    kg = S["kg"]
    if held not in S["nets"]:
        S["nets"] = {held: {s: P.load_net("motif", "partial", held, s) for s in C.SEEDS}}
    out = []
    for u, draw in queries:
        m = kg.masked_membership(u, held)
        assert_masked(kg, m, u, held)
        for kind in kinds:
            q, fallback = near_query(kg, u, draw) if kind == "near" else (data.make_query(kg, u, draw, kind), False)
            out.append(prepare(kg, q, m, held, outer, kind, u, draw, fallback))
    return out


def build(outer: int, test: bool = True) -> tuple:
    """Training queries: the other four folds, each with its own fold and `outer` deleted. Test queries: `outer` deleted."""
    kg, jobs = data.load(), []
    by_fold = {f: [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == f] for f in range(C.FOLDS)}
    for f in range(C.FOLDS):
        if f == outer and not test:
            continue
        held, kinds = ((outer,), KINDS) if f == outer else (tuple(sorted((f, outer))), ("hard",))
        half = len(by_fold[f]) // 2
        jobs += [(held, outer, by_fold[f][:half], kinds), (held, outer, by_fold[f][half:], kinds)]
    jobs.sort(key=lambda j: -len(j[2]) * len(j[3]))
    with mp.get_context("fork").Pool(2, _init) as pool:
        records = [r for part in pool.imap_unordered(_build, jobs) for r in part]
    records.sort(key=lambda r: (r["path"], r["draw"], r["kind"]))
    return [r for r in records if r["fold"] != outer], [r for r in records if r["fold"] == outer]


# ---------------------------------------------------------------------------
# The three corrections
# ---------------------------------------------------------------------------
class Correction(nn.Module):
    """final score = reference score + this. The last layer starts at zero, so an untrained arm is the reference."""

    def __init__(self, arm: str):
        super().__init__()
        self.arm, self.k = arm, C.N_CLUES if arm == "separate" else 1
        if arm == "nongraph":
            self.reader = nn.Sequential(nn.Linear(len(evidence.KINDS), 112), nn.ReLU(), nn.Linear(112, 144), nn.ReLU(), nn.Linear(144, D), nn.ReLU())
        else:
            self.start = nn.Parameter(torch.randn(D) * 0.5)
            self.own = nn.ParameterList([nn.Parameter(torch.randn(D, D) / D ** 0.5) for _ in range(LAYERS)])
            self.rel = nn.ParameterList([nn.Parameter(torch.randn(RELATIONS * D, D) / (RELATIONS * D) ** 0.5) for _ in range(LAYERS)])
            self.bias = nn.ParameterList([nn.Parameter(torch.zeros(D)) for _ in range(LAYERS)])
        self.head = nn.Sequential(nn.Linear(2 * D, D), nn.ReLU(), nn.Linear(D, 1))
        nn.init.zeros_(self.head[2].weight)
        nn.init.zeros_(self.head[2].bias)

    def signals(self, rec: dict) -> torch.Tensor:
        """[candidate, signal, D]: what each supplied protein's signal (or the merged one) carries at each candidate."""
        if self.arm == "nongraph":
            return self.reader(torch.from_numpy(rec["ev"]))
        n, k = rec["n"], self.k
        op = torch.sparse_coo_tensor(torch.from_numpy(rec["op_idx"].astype(np.int64)), torch.from_numpy(rec["op_val"]),
                                     (RELATIONS * n, n), is_coalesced=True)
        at = torch.arange(C.N_CLUES)
        h0 = torch.zeros(n, k, D).index_put((1 + at, at % k), self.start.expand(C.N_CLUES, D), accumulate=True)
        h = h0
        for own, rel, bias in zip(self.own, self.rel, self.bias):
            msg = torch.sparse.mm(op, h.reshape(n, k * D)).view(RELATIONS, n, k, D).permute(1, 2, 0, 3).reshape(n * k, RELATIONS * D)
            h = h + torch.relu(h @ own + (msg @ rel).view(n, k, D) + bias + h0)
        return h[torch.from_numpy(rec["nodes"])]

    def forward(self, rec: dict) -> torch.Tensor:
        z = self.signals(rec)
        return self.head(torch.cat([z.mean(1), z.max(1).values], -1)).squeeze(-1)


@torch.no_grad()
def evaluate(model, records: list, seed: int, arm: str) -> tuple:
    rows, tops = [], []
    for r in records:
        s = r["ref"][seed] + (model(r).numpy() if model is not None else 0.0)
        hits, recall = recall_at_k(s, r["tie"], r["target"], r["den"])
        rows.append(dict(arm=arm, seed=seed, fold=r["fold"], condition=r["kind"], path=r["path"], group=r["group"], draw=r["draw"], hits=hits, recall=recall))
        if arm in ("base", "separate") and r["kind"] == "hard":
            top = np.lexsort((r["tie"], -s.astype(np.float64)))[:C.TOP_K]
            tops.append((arm, seed, r["path"], r["draw"], frozenset(r["cand"][top][r["target"][top]].tolist())))
    return rows, tops


def pair_loss(model, r: dict, seed: int) -> torch.Tensor:
    """Each recorded member on the list should score above each unrecorded candidate."""
    s, y = torch.from_numpy(r["ref"][seed]) + model(r), torch.from_numpy(r["target"])
    return F.softplus(s[~y][None, :] - s[y][:, None]).mean()


def macro(rows: list) -> float:
    t = pd.DataFrame(rows)
    return float(t.groupby("path").recall.mean().mean() * 100)


def fit(arm: str, train: list, seed: int, passes: int, validate: list | None = None) -> tuple:
    """The combiner's recipe: pairwise loss within query, 64 queries per update, AdamW."""
    torch.manual_seed(seed)
    model = Correction(arm)
    optimizer = torch.optim.AdamW(model.parameters(), lr=C.COMBINER["lr"], weight_decay=1e-4)
    rng, size, trace = np.random.default_rng(seed), C.COMBINER["batch"], {}
    usable = np.array([i for i, r in enumerate(train) if r["target"].any() and not r["target"].all()])
    for e in range(1, passes + 1):
        order, total = rng.permutation(usable), 0.0
        for i in range(0, len(order), size):
            batch, loss = order[i:i + size], 0.0
            for j in batch:
                loss = loss + pair_loss(model, train[j], seed)
            loss = loss / len(batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += float(loss) * len(batch)
        trace[f"loss{e}"] = round(total / len(order), 5)
        if validate is not None and e in PASSES:
            trace[f"validation{e}"] = round(macro(evaluate(model.eval(), validate, seed, arm)[0]), 4)
            model.train()
    return model.eval(), trace


def _fit(job: tuple) -> dict:
    arm, seed, passes, validating = job
    t = time.time()
    model, trace = fit(arm, S["train"], seed, passes, S["test"] if validating else None)
    rows, tops = ([], []) if validating else evaluate(model, S["test"], seed, arm)
    return dict(arm=arm, seed=seed, rows=rows, tops=tops, trace=trace, seconds=round(time.time() - t, 1))


def select() -> None:
    """Passes per arm from one inner split of outer fold 0: train on folds 1 to 3, validate on fold 4, seed 11."""
    t0 = time.time()
    train, _ = build(0, test=False)
    torch.save(train, WORK / "train0.pt")
    S["train"], S["test"] = [r for r in train if r["fold"] != 4], [r for r in train if r["fold"] == 4]
    reference = round(macro(evaluate(None, S["test"], C.SEEDS[0], "base")[0]), 4)
    with mp.get_context("fork").Pool(2) as pool:
        fits = list(pool.imap_unordered(_fit, [(arm, C.SEEDS[0], max(PASSES), True) for arm in ARMS]))
    out = dict(inner_training_queries=len(S["train"]), inner_validation_queries=len(S["test"]), reference_validation=reference, passes={}, validation={}, seconds={})
    for f in fits:
        scores = [f["trace"][f"validation{p}"] for p in PASSES]
        out["passes"][f["arm"]] = int(PASSES[int(np.argmax(scores))])
        out["validation"][f["arm"]] = dict(zip(map(str, PASSES), scores))
        out["seconds"][f["arm"]] = f["seconds"]
        out.setdefault("loss", {})[f["arm"]] = {k: v for k, v in f["trace"].items() if k.startswith("loss") and int(k[4:]) in (1, 5, 10, 15)}
    out["total_seconds"] = round(time.time() - t0)
    json.dump(out, open(OUT / "selection.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


def run() -> None:
    passes = json.load(open(OUT / "selection.json"))["passes"]
    for outer in range(C.FOLDS):
        dest, t0 = WORK / f"fold{outer}.pt", time.time()
        if dest.exists():
            continue
        if outer == 0 and (WORK / "train0.pt").exists():
            S["train"] = torch.load(WORK / "train0.pt", weights_only=False)
            S["test"] = build_test(0)
        else:
            S["train"], S["test"] = build(outer)
        built = time.time() - t0
        rows, tops = [], []
        for s in C.SEEDS:
            r, t = evaluate(None, S["test"], s, "base")
            rows, tops = rows + r, tops + t
        with mp.get_context("fork").Pool(2) as pool:
            fits = list(pool.imap_unordered(_fit, [(arm, s, passes[arm], False) for arm in ARMS for s in C.SEEDS]))
        torch.save(dict(rows=rows + [r for f in fits for r in f["rows"]], tops=tops + [t for f in fits for t in f["tops"]],
                        fits=[dict(arm=f["arm"], seed=f["seed"], seconds=f["seconds"], trace=f["trace"]) for f in fits],
                        fallbacks=int(sum(r["fallback"] for r in S["test"] if r["kind"] == "near")), near=int(sum(r["kind"] == "near" for r in S["test"])),
                        build_seconds=round(built)), dest)
        (WORK / "train0.pt").unlink(missing_ok=True)
        print(f"fold {outer}: {len(S['train'])} training and {len(S['test'])} test records, built in {built:.0f}s, total {time.time() - t0:.0f}s", flush=True)


def build_test(outer: int) -> list:
    kg = data.load()
    queries = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == outer]
    half = len(queries) // 2
    with mp.get_context("fork").Pool(2, _init) as pool:
        return sorted((r for part in pool.imap_unordered(_build, [((outer,), outer, queries[:half], KINDS), ((outer,), outer, queries[half:], KINDS)]) for r in part),
                      key=lambda r: (r["path"], r["draw"], r["kind"]))


# ---------------------------------------------------------------------------
# Gates (EXPERIMENT_PLAN.md)
# ---------------------------------------------------------------------------
def gates() -> None:
    _init()
    kg, held, report = S["kg"], (0,), {}
    S["nets"] = {held: {s: P.load_net("motif", "partial", held, s) for s in C.SEEDS}}
    recorded = pd.read_csv(C.RECORDED / "crossval_strict_rows.csv.gz")
    recorded = recorded[recorded.arm == "motif_rules_evidence_256"].set_index(["condition", "path", "draw", "seed"]).hits
    queries = [(u, d) for u, d in data.training_queries(kg) if kg.folds[u] == 0][:24]
    same = total = 0
    worst, records = 0.0, []
    torch.manual_seed(34)
    probe = Correction("separate")
    nn.init.normal_(probe.head[2].weight, std=0.5)
    for u, draw in queries:
        m = kg.masked_membership(u, held)
        assert_masked(kg, m, u, held)  # gate 4
        for kind in ("hard", "clean"):
            q = data.make_query(kg, u, draw, kind)
            rec = prepare(kg, q, m, held, 0, kind, u, draw)
            records.append(rec)
            for s in C.SEEDS:  # gate 1: zero correction is the reference, and the reference is the record
                zero = rec["ref"][s] + Correction("separate")(rec).detach().numpy()
                assert np.array_equal(zero, rec["ref"][s])
                same += int(recall_at_k(zero, rec["tie"], rec["target"], rec["den"])[0] == recorded[(kind, rec["path"], draw, s)])
                total += 1
        perm = np.random.default_rng(u).permutation(C.N_CLUES)  # gate 2: order invariance of the separate correction
        other = prepare(kg, replace(q, clues=q.clues[perm]), m, held, 0, "clean", u, draw)
        assert np.array_equal(rec["cand"], other["cand"])
        worst = max(worst, float((probe(rec) - probe(other)).abs().max()))
    report["gate1_rows_equal_to_record"] = [same, total]
    report["gate2_largest_change_under_reordering"] = worst
    report["gate2_spread_of_probe_correction"] = float(probe(records[0]).std())
    model = Correction("separate")  # gate 3: gradients reach the layers
    before = [p.detach().clone() for p in list(model.own) + list(model.rel)]
    optimizer = torch.optim.AdamW(model.parameters(), lr=C.COMBINER["lr"], weight_decay=1e-4)
    hard = [r for r in records if r["kind"] == "hard" and r["target"].any()]
    for _ in range(3):
        loss = sum(pair_loss(model, r, C.SEEDS[0]) for r in hard) / len(hard)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    report["gate3_layer_weight_change_after_three_updates"] = float(sum((a - b.detach()).abs().sum() for a, b in zip(before, list(model.own) + list(model.rel))))
    fallbacks = same_as_standard = 0  # gate 5: near substitutes
    everything = data.training_queries(kg)
    for u, draw in everything:
        q, fallback = near_query(kg, u, draw)
        substitute, last = int(q.clues[q.replaced]), int(q.excluded[C.N_CLUES - 1])
        assert substitute not in set(q.truth.tolist()) and substitute == int(q.excluded[-1])
        assert fallback or kg.P[last, substitute] != 0
        fallbacks += int(fallback)
        same_as_standard += int(substitute == int(data.make_query(kg, u, draw, "hard").excluded[-1]))
    report.update(gate5_near_queries=len(everything), gate5_fallbacks=fallbacks, gate5_same_as_standard_substitute=same_as_standard,
                  gate4_masking="asserted on every prepared query",
                  weights={arm: sum(p.numel() for p in Correction(arm).parameters()) for arm in ARMS},
                  local_graph=dict(nodes=int(np.median([r["n"] for r in records])), edges=int(np.median([len(r["op_val"]) for r in records]))))
    report["passed"] = bool(same == total and worst < 1e-4 and report["gate3_layer_weight_change_after_three_updates"] > 0)
    json.dump(report, open(OUT / "gates.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


# ---------------------------------------------------------------------------
# Secondary: P33's estimator, refitted identically, applied to graph-near substitutes
# ---------------------------------------------------------------------------
def _detect(fold: int) -> list:
    f, kg = p33._features_one(fold), p33._S["kg"]
    test = np.array([r[3] == fold for r in f["rows"]])
    fitted = [p33.fit_estimator(f["x"][~test], f["y"][~test], s) for s in C.SEEDS]
    out = []
    for u, draw in data.training_queries(kg):
        if kg.folds[u] == fold:
            q, fallback = near_query(kg, u, draw)
            x = p33.reliability_features(kg, q.clues, kg.masked_membership(u, (fold,)))[None]
            out.append((np.mean([g(x)[0] for g in fitted], 0), q.replaced, fallback))
    return out


def detect() -> None:
    with mp.get_context("fork").Pool(2, p33._init) as pool:
        found = [x for part in pool.imap_unordered(_detect, range(C.FOLDS)) for x in part if not x[2]]
    p = np.concatenate([a for a, _, _ in found])
    y = np.concatenate([np.arange(C.N_CLUES) != r for _, r, _ in found])
    out = dict(near_queries=len(found), auc=round(p33.auc(p, y), 4), lowest_is_substitute=round(float(np.mean([a.argmin() == r for a, r, _ in found])), 4),
               mean_probability_substitute=round(float(p[~y].mean()), 4), mean_probability_genuine=round(float(p[y].mean()), 4),
               substitute_below_half=round(float(np.mean([a[r] < 0.5 for a, r, _ in found])), 4))
    json.dump(out, open(OUT / "near_detection.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    step = sys.argv[2]
    if step == "analyse":
        from analyse34 import analyse  # noqa: E402
        analyse(WORK, OUT, C, summarize)
    else:
        dict(gates=gates, select=select, run=run, detect=detect)[step]()
