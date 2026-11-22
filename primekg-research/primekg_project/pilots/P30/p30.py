"""P30: can a learned retriever find pathway members that the rule retriever never considers?

Training pathways, strict evidence policy (nested), hard input. See EXPERIMENT_PLAN.md and protocol.json.

Commands, in this order:
  gate      software gates on a sample, and timing
  features  universe-wide features for the training queries of every outer fold (sampled candidates)
  fit       three learned retrievers per outer fold and seed, with P27a's fitting functions
  retrieve  stages A and B: rank the whole universe for every evaluation query; coverage and list ceiling
  pipeline  stage C: the frozen ranker applied to new candidate lists (clue draw 20)
  analyze   declared contrasts and the decision table
Usage: python p30.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["gate", "features", "fit", "retrieve", "pipeline", "analyze"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p28.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P28"))
import p28 as B  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

A, S, pk, c, n, p24, p25 = B.A, B.S, B.pk, B.c, B.n, B.p24, B.p25
WORK, OUT = BASE / "p30_cache", P / "results"
SEEDS, FOLD, N, TOP = list(B.SEEDS), S.FOLD, len(pk.cand), 20
EVAL_DRAWS, TRAIN_DRAWS, SIZES, NEGATIVES = (20, 21, 22, 23), (20, 21), (128, 256), 128
ARMS = ("learned_rules", "learned_merged", "learned_by_clue")
RULES = {(int(q["u"]), int(q["draw"])): q for q in p24.load_rules()}
TRAIN = [int(u) for u in pk.train]
_CTX: dict = {}


def universe(u: int, draw: int, held: tuple[int, ...]) -> dict:
    """Everything a retriever may use for one query, for every eligible protein. `held` folds have no membership rows."""
    q = RULES[(u, draw)]
    clues = np.asarray(q["context"])
    m, _ = S.strict_membership(u, held)
    base = n.old.fixed_scores(clues, m, "hard")
    eligible = np.setdiff1d(np.arange(N), q["excluded"])
    hidden = np.setdiff1d(q["truth"], q["excluded"])
    assert len(hidden) == len(q["truth"]) - 5 and len(hidden) > 0
    allowed = np.setdiff1d(np.arange(N), clues)
    rv, rw = np.full(N, N), np.full(N, N)
    rv[c.rank(base["vote"], allowed)] = np.arange(len(allowed))
    rw[c.rank(base["walk"], allowed)] = np.arange(len(allowed))
    # today's rule as a ranking: the better of the two rule positions, the vote position breaking the tie
    rule_order = eligible[np.argsort(np.minimum(rv, rw)[eligible].astype(np.int64) * (2 * N) + rv[eligible], kind="stable")]
    today = np.setdiff1d(base["pool"], q["excluded"])
    assert set(rule_order[:len(today)].tolist()) == set(today.tolist()), "the rule ranking does not reproduce today's list"

    def two(v: np.ndarray) -> list[np.ndarray]:  # standard score and rank position over the universe
        x = v[eligible].astype(np.float64)
        position = np.empty(len(x))
        position[np.lexsort((pk.tie[eligible], -x))] = np.arange(len(x))
        return [(x - x.mean()) / x.std() if x.std() > 0 else np.zeros(len(x)), position / len(x)]

    raw = A.evidence(clues, eligible, m)
    scaled = lambda t: np.arcsinh(t / np.where(t.reshape(-1, t.shape[-1]).mean(0) > 0, t.reshape(-1, t.shape[-1]).mean(0), 1.0)).astype(np.float32)  # noqa: E731
    return dict(q=q, clues=clues, m=m, eligible=eligible, hidden=hidden, today=today, rule_order=rule_order, rv=rv, rw=rw, vote=base["vote"], walk=base["walk"], raw=raw,
                x=np.column_stack(two(base["vote"]) + two(base["walk"])).astype(np.float32), learned_by_clue=scaled(raw), learned_merged=scaled(raw.sum(1, keepdims=True)))


def _train_features(job: tuple[int, int, int]) -> dict:
    o, u, draw = job
    j = int(FOLD[u])
    assert j != o
    f = universe(u, draw, tuple(sorted((j, o))))  # both folds' membership rows are gone before any feature exists
    e = f["eligible"]
    rng = np.random.default_rng(int(hashlib.sha256(f"P30:{o}:{u}:{draw}".encode()).hexdigest()[:12], 16))
    near = np.r_[np.argsort(f["rv"][e], kind="stable")[:NEGATIVES], np.argsort(f["rw"][e], kind="stable")[:NEGATIVES], rng.choice(len(e), NEGATIVES, replace=False)]
    keep = np.union1d(near, np.flatnonzero(np.isin(e, f["hidden"])))
    return dict(o=o, u=u, draw=draw, x=f["x"][keep], learned_by_clue=f["learned_by_clue"][keep], learned_merged=f["learned_merged"][keep], y=np.isin(e[keep], f["hidden"]))


def features() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    groups = {o: {int(pk.groups[u]) for u in TRAIN if FOLD[u] == o} for o in range(5)}
    assert all(not groups[a] & groups[b] for a in range(5) for b in range(a + 1, 5)), "an overlap group is in two folds"
    jobs = [(o, u, d) for o in range(5) for u in TRAIN if FOLD[u] != o for d in TRAIN_DRAWS]
    with ProcessPoolExecutor(max_workers=2) as ex:
        rows = list(ex.map(_train_features, jobs, chunksize=16))
    for o in range(5):
        torch.save([r for r in rows if r["o"] == o], WORK / f"train_fold{o}.pt")
    print(json.dumps(dict(training_queries=len(rows), candidates_per_query=float(np.mean([len(r["y"]) for r in rows])), members_per_query=float(np.mean([r["y"].sum() for r in rows])), seconds=round(time.monotonic() - start))))


def _fit(job: tuple[int, int]) -> dict:
    o, k = job
    torch.set_num_threads(1)
    rows, seed, start = torch.load(WORK / f"train_fold{o}.pt", weights_only=False), SEEDS[k], time.monotonic()
    rows = [r for r in rows if r["y"].any() and not r["y"].all()]
    xs, ys = [r["x"].astype(np.float64) for r in rows], [r["y"] for r in rows]
    spans, a = [], 0
    for y in ys:
        spans.append((a, a + len(y)))
        a += len(y)
    out = {(o, seed, "learned_rules"): B.closure(p25.fit_pairwise(np.vstack(xs), np.concatenate(ys), spans, A.HIDDEN, A.LR, seed)[0])}
    for arm in ARMS[1:]:
        out[(o, seed, arm)] = B.closure(A.fit_evidence(xs, [r[arm] for r in rows], ys, seed))
    print("fitted fold", o, "seed", seed, len(rows), "queries", round(time.monotonic() - start), "s", flush=True)
    return out


def fit() -> None:
    with ProcessPoolExecutor(max_workers=2) as ex:
        parts = list(ex.map(_fit, [(o, k) for k in range(3) for o in range(5)]))
    models = {key: v for part in parts for key, v in part.items()}
    torch.save(models, WORK / "retrievers.pt")
    count = lambda v: int(sum(p.numel() for p in v["model"].parameters()))  # noqa: E731
    print(json.dumps(dict(models=len(models), weights={arm: count(models[(0, SEEDS[0], arm)]) for arm in ARMS})))


def score(parts: dict, f: dict, arm: str) -> np.ndarray:
    with torch.no_grad():
        x = torch.tensor((f["x"].astype(np.float64) - parts["mu"]) / parts["sd"], dtype=torch.float32)
        if arm == "learned_rules":
            return parts["model"](x).squeeze(-1).numpy()
        return parts["model"](x, torch.tensor((f[arm] - parts["emu"]) / parts["esd"], dtype=torch.float32)).numpy()


def _retrieve(job: tuple[int, int]) -> tuple[list[dict], dict]:
    u, draw = job
    o = int(FOLD[u])
    f = universe(u, draw, (o,))
    e, hidden, n_today = f["eligible"], f["hidden"], len(f["today"])
    lists = {("rule", -1): f["rule_order"][:512].astype(np.int32)}
    for arm in ARMS:
        for seed in SEEDS:
            s = score(_CTX["models"][(o, seed, arm)], f, arm)
            lists[(arm, seed)] = e[np.lexsort((pk.tie[e], -s.astype(np.float64)))[:max(SIZES)]].astype(np.int32)
    rows = []
    for (name, seed), order in lists.items():
        for label, size in [("matched", n_today)] + [(str(k), k) for k in SIZES] + ([("512", 512)] if name == "rule" else []):
            on = int(np.isin(order[:size], hidden).sum())
            rows.append(dict(path=int(pk.ids[u]), group=int(pk.groups[u]), fold=o, draw=draw, retriever=name, seed=seed, size=label, list_size=size, on_list=on, hidden=len(hidden),
                             coverage=on / len(hidden), ceiling=min(TOP, on) / len(hidden)))
    reach = f["raw"][np.isin(e, hidden)].reshape(len(hidden), -1).max(1) > 0
    info = dict(u=u, draw=draw, hidden=hidden.astype(np.int32), today=f["today"].astype(np.int32), lists=lists, members_with_a_counted_path=int(reach.sum()),
                members_with_a_rule_score=int(((f["vote"][hidden] > 0) | (f["walk"][hidden] > 0)).sum()))
    return rows, info


def _load_models() -> None:
    torch.set_num_threads(1)
    _CTX["models"] = torch.load(WORK / "retrievers.pt", weights_only=False)


def retrieve() -> None:
    OUT.mkdir(exist_ok=True)
    start, rows, infos = time.monotonic(), [], []
    with ProcessPoolExecutor(max_workers=2, initializer=_load_models) as ex:
        for r, info in ex.map(_retrieve, [(u, d) for u in TRAIN for d in EVAL_DRAWS], chunksize=8):
            rows += r
            infos.append(info)
    pd.DataFrame(rows).to_csv(OUT / "retrieval.csv.gz", index=False)
    torch.save(infos, WORK / "lists.pt")
    print("retrieve", len(infos), "queries", round(time.monotonic() - start), "s")


def ranker_scores(q: dict, m, pool: np.ndarray, visible: np.ndarray, seeds: list[int]) -> dict[int, np.ndarray]:
    """The frozen ranker (MOTIF, two rules, P27a scorer) applied to a candidate list: graph, representations and
    features are rebuilt around `pool`; no weight changes."""
    o, clues, vis = q["fold"], q["clues"], np.flatnonzero(visible)
    rules = n.old.fixed_scores(clues, m, "hard")
    view = c.prefix(B._CTX["motif"], p24.local_graph(np.r_[clues, pool], list(range(5)), m))
    table = A.scale(A.evidence(clues, pool[vis], m).astype(np.float32).astype(np.float64))
    out = {}
    for seed in seeds:
        k = SEEDS.index(seed)
        motif = np.zeros((3, len(pool)), dtype=np.float32)
        with torch.no_grad():
            motif[k] = B.network(o, seed)(dict(pool=pool, views=[view])).numpy()
        rec = dict(pool=pool, visible=visible, target=np.zeros(len(pool), dtype=bool), vote=rules["vote"][pool].astype(np.float32), walk=rules["walk"][pool].astype(np.float32), motif=motif)
        out[seed] = B.final_score(o, seed, S.features(rec, A.BASE_SOURCES, False, k)[0], table)
    return out


def _pipeline(index: int) -> tuple[list[dict], dict, dict]:
    q = B._CTX["queries"][index]
    info = _CTX["lists"][(q["u"], 20)]
    m, _ = S.strict_membership(q["u"], (q["fold"],))
    hidden, n_today = info["hidden"], len(info["today"])
    rows, saved = [], {}

    def record(name: str, size: int, seed: int, pool: np.ndarray, s: np.ndarray) -> None:
        top = pool[np.lexsort((pk.tie[pool], -s.astype(np.float64)))[:TOP]]
        hits = int(np.isin(top, hidden).sum())
        saved[f"{q['path']}|{name}|{seed}"] = np.stack([pool.astype(np.float64), s.astype(np.float64)])
        rows.append(dict(path=q["path"], group=q["group"], fold=q["fold"], seed=seed, list=name, list_size=size, on_list=int(np.isin(pool, hidden).sum()), hits=hits, hidden=len(hidden), recall=hits / len(hidden)))

    vis = np.flatnonzero(q["visible"])
    assert np.array_equal(np.sort(q["pool"][vis]), info["today"])
    today = ranker_scores(q, m, q["pool"], q["visible"], SEEDS)
    check = dict(gap=max(float(np.abs(today[s] - q["scores"][s]["evidence_by_clue"]).max()) for s in SEEDS),
                 same_top=all(set(np.flatnonzero(B.ranks(today[s], pk.tie[q["pool"][vis]]) < TOP)) == set(np.flatnonzero(B.ranks(q["scores"][s]["evidence_by_clue"], pk.tie[q["pool"][vis]]) < TOP)) for s in SEEDS))
    rule = np.sort(info["lists"][("rule", -1)][:256]).astype(np.int64)
    by_rule = ranker_scores(q, m, rule, np.ones(len(rule), dtype=bool), SEEDS)
    for seed in SEEDS:
        record("today", n_today, seed, q["pool"][vis], today[seed])
        record("rule_256", 256, seed, rule, by_rule[seed])
        for name, size in (("learned_matched", n_today), ("learned_256", 256)):
            pool = np.sort(info["lists"][("learned_by_clue", seed)][:size]).astype(np.int64)
            record(name, size, seed, pool, ranker_scores(q, m, pool, np.ones(len(pool), dtype=bool), [seed])[seed])
    return rows, saved, check


def _pipeline_init() -> None:
    B._init()
    _CTX["lists"] = {(i["u"], i["draw"]): i for i in torch.load(WORK / "lists.pt", weights_only=False) if i["draw"] == 20}


def pipeline() -> None:
    start, rows, saved, checks = time.monotonic(), [], {}, []
    count = len(torch.load(B.WORK / "queries.pt", weights_only=False))
    with ProcessPoolExecutor(max_workers=2, initializer=_pipeline_init) as ex:
        for r, s, ch in ex.map(_pipeline, range(count), chunksize=4):
            if not (ch["gap"] < 1e-4 and ch["same_top"]):
                raise SystemExit(f"Stage C does not reproduce the saved system: {ch}")
            rows += r
            saved.update(s)
            checks.append(ch)
    pd.DataFrame(rows).to_csv(OUT / "stage_c.csv.gz", index=False)
    np.savez_compressed(OUT / "stage_c_scores.npz", **saved)
    report = dict(queries=len(checks), largest_score_difference_with_todays_list=float(max(ch["gap"] for ch in checks)), same_top20_in_all=bool(all(ch["same_top"] for ch in checks)), seconds=round(time.monotonic() - start))
    (OUT / "stage_c_checks.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report))


def gate() -> None:
    OUT.mkdir(exist_ok=True)
    B._init()
    start, queries = time.monotonic(), B._CTX["queries"][::25]
    list_same = evidence_gap = 0
    for q in queries:
        f = universe(q["u"], 20, (q["fold"],))
        vis = np.flatnonzero(q["visible"])
        list_same += int(np.array_equal(np.sort(q["pool"][vis]), f["today"]) and set(f["rule_order"][:len(f["today"])].tolist()) == set(q["pool"][vis].tolist()))
        at = np.searchsorted(f["eligible"], q["pool"][vis])
        evidence_gap = max(evidence_gap, float(np.abs(f["raw"][at].astype(np.float32) - q["evidence"]).max()))
    per_query = (time.monotonic() - start) / len(queries)
    q = queries[0]
    m, _ = S.strict_membership(q["u"], (q["fold"],))
    today = ranker_scores(q, m, q["pool"], q["visible"], SEEDS)
    out = dict(queries=len(queries), rule_ranking_reproduces_saved_list=list_same, universe_evidence_largest_difference_from_saved=evidence_gap, seconds_per_query_universe_features=round(per_query, 3),
               stage_c_largest_score_difference_one_query=max(float(np.abs(today[s] - q["scores"][s]["evidence_by_clue"]).max()) for s in SEEDS), universe_size=int(len(f["eligible"])))
    out["passed"] = bool(list_same == len(queries) and evidence_gap == 0 and out["stage_c_largest_score_difference_one_query"] < 1e-4)
    (OUT / "gate.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    if not out["passed"]:
        raise SystemExit("P30 gate FAILED. Nothing is measured until it passes.")


def analyze() -> None:
    r = pd.read_csv(OUT / "retrieval.csv.gz")
    assert not set(r.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))
    value = lambda t, m: t.groupby(["path", "group"])[m].mean()  # noqa: E731  (mean over clue draws and seeds)
    pick = lambda name, size: r[(r.retriever == name) & (r["size"] == size)]  # noqa: E731
    summary, contrasts = [], []
    for name in ("rule",) + ARMS:
        for size in ("matched", "128", "256") + (("512",) if name == "rule" else ()):
            t = pick(name, size)
            summary.append(dict(retriever=name, size=size, mean_list_size=float(t.list_size.mean()), coverage=float(value(t, "coverage").mean()), ceiling=float(value(t, "ceiling").mean())))
    for size in ("matched", "128", "256"):
        for a, b in (("learned_by_clue", "rule"), ("learned_rules", "rule"), ("learned_merged", "rule"), ("learned_by_clue", "learned_rules"), ("learned_by_clue", "learned_merged")):
            for measure in ("coverage", "ceiling"):
                d = value(pick(a, size), measure) - value(pick(b, size), measure)
                by_seed = {f"seed_{s}": float((value(pick(a, size)[pick(a, size).seed == s], measure) - (value(pick(b, size)[pick(b, size).seed == s], measure) if b != "rule" else value(pick(b, size), measure))).mean()) for s in SEEDS}
                contrasts.append(dict(stage="B", measure=measure, size=size, left=a, right=b, **B.boot(d), **by_seed))
    sc = pd.read_csv(OUT / "stage_c.csv.gz")
    for name in ("today", "learned_matched", "rule_256", "learned_256"):
        t = sc[sc.list == name]
        summary.append(dict(retriever="stage C: " + name, size=str(int(round(t.list_size.mean()))), mean_list_size=float(t.list_size.mean()), coverage=float(value(t.assign(coverage=t.on_list / t.hidden), "coverage").mean()),
                            ceiling=float("nan"), final_recall=float(value(t, "recall").mean())))
    for a, b in (("learned_matched", "today"), ("learned_256", "rule_256"), ("rule_256", "today"), ("learned_256", "today")):
        d = value(sc[sc.list == a], "recall") - value(sc[sc.list == b], "recall")
        contrasts.append(dict(stage="C", measure="final_recall", size="", left=a, right=b, **B.boot(d), **{f"seed_{s}": float((value(sc[(sc.list == a) & (sc.seed == s)], "recall") - value(sc[(sc.list == b) & (sc.seed == s)], "recall")).mean()) for s in SEEDS}))
    pd.DataFrame(summary).to_csv(OUT / "summary.csv", index=False)
    con = pd.DataFrame(contrasts)
    con.to_csv(OUT / "contrasts.csv", index=False)
    primary = con[(con.stage == "B") & (con.measure == "coverage") & (con["size"] == "matched") & (con.left == "learned_by_clue") & (con.right == "rule")].iloc[0]
    final = con[(con.stage == "C") & (con.left == "learned_matched")].iloc[0]
    if primary.low > 0 and final.low > 0:
        verdict = "primary passed and final Recall@20 improves through the frozen ranker: the learned retriever with the frozen ranker is a candidate complete procedure"
    elif primary.low > 0:
        verdict = "primary passed; final Recall@20 through the frozen ranker does not improve: one declared follow-up, refit the ranker on the new lists; no end-to-end claim"
    else:
        verdict = "primary not passed: learning from these features does not beat the rules at equal list size; keep the rule retriever"
    infos = torch.load(WORK / "lists.pt", weights_only=False)
    hidden = sum(len(i["hidden"]) for i in infos)
    num = lambda x: dict(estimate=float(x.estimate), low=float(x.low), high=float(x.high), pathways=int(x.pathways))  # noqa: E731
    result = dict(primary=dict(contrast="coverage at matched list size, learned retriever with evidence by clue minus rule list, hard input, four clue draws", **num(primary), passed=bool(primary.low > 0)),
                  final_recall_learned_matched_minus_today=num(final), verdict=verdict,
                  hidden_member_instances=int(hidden), share_with_a_counted_path_to_a_supplied_protein=float(sum(i["members_with_a_counted_path"] for i in infos) / hidden),
                  share_with_a_nonzero_rule_score=float(sum(i["members_with_a_rule_score"] for i in infos) / hidden),
                  note="Training pathways, strict evidence policy, hard input. Stage C uses clue draw 20 and frozen weights. Development and reserved pathways were not read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    show = pd.DataFrame(summary)
    for col in ("coverage", "ceiling", "final_recall"):
        show[col] = (100 * show[col]).round(2)
    print(show.round(1).to_string(index=False))
    view = con.copy()
    for col in ("estimate", "low", "high", "seed_11", "seed_17", "seed_31"):
        view[col] = (100 * view[col]).round(2)
    print(view[["stage", "measure", "size", "left", "right", "estimate", "low", "high", "seed_11", "seed_17", "seed_31"]].to_string(index=False))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    dict(gate=gate, features=features, fit=fit, retrieve=retrieve, pipeline=pipeline, analyze=analyze)[ARGS.command]()
