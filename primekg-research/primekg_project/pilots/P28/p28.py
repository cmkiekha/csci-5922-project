"""P28: does a prediction of the frozen P27a system depend on the graph records cited for it?

Nothing is trained to answer the question. The frozen P27a system (evidence_by_clue) is rebuilt, saved, and then
rescored after graph records are deleted. Training pathways, strict evidence policy, hard input, clue draw 20,
seeds 11, 17, 31. See EXPERIMENT_PLAN.md, AMENDMENT_1.md (which governs) and protocol.json.

Commands, in this order:
  freeze    rebuild the frozen system, reproduce every committed hit count, save weights, scores and selections
  selftest  software gates on a sample (changed-graph evidence, path listing, derivative, zero deletions)
  run       all deletions; zero-deletion and path-listing checks are enforced for every query
  analyze   declared contrasts and the decision table of amendment 1
Usage: python p28.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["freeze", "selftest", "run", "analyze"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p27a.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P27a"))
import p27a as A  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from scipy import sparse  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

S, p25, p24, p26, n, c, pk = A.S, A.p25, A.p24, A.p26, A.n, A.c, A.pk
WORK, OUT = BASE / "p28_cache", P / "results"
SEEDS, FOLD, TYPES = list(S.SEEDS), S.FOLD, A.TYPES
DRAW, BUDGETS, PRIMARY_K, TOP = 20, (1, 3, 10), 3, 20
SPAN = 20000
BIG = SPAN * SPAN  # a record is one integer: kind * BIG + a * SPAN + b
INTERACTION, ANNOTATION, MEMBERSHIP = 0, 1, 2
ORIG_P, ORIG_G = pk.P, pk.G
PB, GB = (pk.P > 0).tocsr(), (pk.G > 0).tocsr()
DP, DG, DT = A.PDEG.astype(float), np.asarray(GB.sum(1)).ravel().astype(float), np.asarray(GB.sum(0)).ravel().astype(float)
_CTX: dict = {}


# ----------------------------------------------------------------------------
# freeze: the frozen system as a saved object
# ----------------------------------------------------------------------------
def closure(fn) -> dict:
    return dict(zip(fn.__code__.co_freevars, (cell.cell_contents for cell in fn.__closure__)))


def ranks(score: np.ndarray, tie: np.ndarray) -> np.ndarray:
    order = np.lexsort((tie, -np.asarray(score, dtype=np.float64)))
    out = np.empty(len(order), dtype=int)
    out[order] = np.arange(len(order))
    return out


def _freeze_one(job: tuple[int, int]) -> tuple[list, dict, dict]:
    o, k = job
    torch.set_num_threads(1)
    xs, es, ys, spans, a = [], [], [], [], 0
    for rec in A.training_records(o):
        x, y, _ = S.features(rec, A.BASE_SOURCES, False, k)
        xs.append(x)
        es.append(A.table(rec, "evidence_by_clue"))
        ys.append(y)
        spans.append((a, a + len(y)))
        a += len(y)
    base = p25.fit_pairwise(np.vstack(xs), np.concatenate(ys), spans, A.HIDDEN, A.LR, SEEDS[k])[0]
    evid = A.fit_evidence(xs, es, ys, SEEDS[k])
    hits, scores = [], {}
    for rec in A._REC[(o,)]:
        x = S.features(rec, A.BASE_SOURCES, False, k)[0]
        vis = np.flatnonzero(rec["visible"])
        both = dict(baseline=base(x), evidence_by_clue=evid(x, A.table(rec, "evidence_by_clue")))
        for arm, s in both.items():
            hits.append(dict(arm=arm, seed=SEEDS[k], path=rec["path"], draw=rec["draw"], hits=p25.recall20(s, pk.tie[rec["pool"][vis]], rec["target"][vis], rec["den"])[0]))
        if rec["draw"] == DRAW:
            scores[(int(rec["path"]), SEEDS[k])] = both
    b, e = closure(base), closure(evid)
    frozen = dict(baseline=dict(state=b["model"].state_dict(), mu=b["mu"], sd=b["sd"]),
                  evidence=dict(state=e["model"].state_dict(), mu=e["mu"], sd=e["sd"], emu=e["emu"], esd=e["esd"]))
    return hits, scores, {(o, SEEDS[k]): frozen}


def lead_and_rank(score: np.ndarray, j: int, tie: np.ndarray) -> tuple[float, int]:
    """Score of candidate j minus the 20th-highest score among the others, and j's rank (0 is best)."""
    cut = np.sort(np.delete(score, j))[-TOP]
    return float(score[j] - cut), int(ranks(score, tie)[j])


def freeze() -> None:
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    A.load_all()
    with ProcessPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(_freeze_one, [(o, k) for o in range(5) for k in range(3)]))
    hits = pd.DataFrame([h for r in results for h in r[0]])
    old = pd.read_csv(P.parent / "P27a" / "results" / "scores.csv.gz")
    old = old[(old.input == "hard") & old.arm.isin(["baseline", "evidence_by_clue"])]
    both = hits.merge(old, on=["arm", "seed", "path", "draw"], suffixes=("", "_committed"))
    gate = dict(rows_compared=len(both), rows_committed=len(old), hit_mismatches=int((both.hits != both.hits_committed).sum()))
    gate["passed"] = bool(gate["rows_compared"] == gate["rows_committed"] == 17904 and gate["hit_mismatches"] == 0)
    if not gate["passed"]:
        (OUT / "freeze.json").write_text(json.dumps(gate, indent=2))
        raise SystemExit("Gate 1 FAILED: the refitted scorers do not reproduce the committed hits.")
    scores = {key: v for r in results for key, v in r[1].items()}
    torch.save({key: v for r in results for key, v in r[2].items()}, OUT / "frozen_system.pt")
    clues = {(int(q["u"]), int(q["draw"])): np.asarray(q["context"]) for q in p24.load_rules()}
    queries, labels, selected, arrays = [], {}, [], {}
    for o in range(5):
        for rec in A._REC[(o,)]:
            if rec["draw"] != DRAW:
                continue
            path, vis = int(rec["path"]), np.flatnonzero(rec["visible"])
            labels[path] = rec["target"][vis].copy()
            q = dict(u=int(rec["u"]), path=path, group=int(rec["group"]), fold=o, clues=clues[(int(rec["u"]), DRAW)], pool=rec["pool"], visible=rec["visible"],
                     vote=rec["vote"], walk=rec["walk"], motif=rec["motif"], evidence=rec["evidence"], scores={s: scores[(path, s)] for s in SEEDS})
            assert "target" not in q  # selection below never sees a label
            queries.append(q)
            tie = pk.tie[q["pool"][vis]]
            arrays[f"{path}_candidates"] = q["pool"][vis]
            for s in SEEDS:
                sb, se = q["scores"][s]["baseline"], q["scores"][s]["evidence_by_clue"]
                arrays[f"{path}_{s}_baseline"], arrays[f"{path}_{s}_evidence_by_clue"] = sb, se
                rb, re = ranks(sb, tie), ranks(se, tie)
                promoted = np.flatnonzero((re < TOP) & (rb >= TOP))
                if len(promoted) == 0 or len(vis) <= TOP:
                    continue
                j = int(promoted[np.lexsort((tie[promoted], -(rb - re)[promoted]))[0]])
                lead, rank = lead_and_rank(se, j, tie)
                selected.append(dict(path=path, group=q["group"], fold=o, seed=s, position=j, candidate=int(q["pool"][vis][j]), rank_baseline=int(rb[j]), rank_p27a=rank,
                                     promoted_in_query=len(promoted), candidates=len(vis), lead_raw=lead, score_sd=float(se.std()), cutoff=float(se[j] - lead)))
    torch.save(queries, WORK / "queries.pt")
    torch.save(labels, WORK / "labels.pt")
    np.savez_compressed(OUT / "frozen_scores.npz", **arrays)
    sel = pd.DataFrame(selected)
    sel.to_csv(OUT / "selected.csv", index=False)
    sha = lambda f: hashlib.sha256((OUT / f).read_bytes()).hexdigest()  # noqa: E731
    gate.update(queries=len(queries), query_and_seed_pairs=len(queries) * 3, predictions_selected=len(sel), pathways_with_a_selection=int(sel.path.nunique()),
                selected_by_seed={int(s): int((sel.seed == s).sum()) for s in SEEDS}, median_promoted_per_query=float(sel.promoted_in_query.median()),
                note="P27a saved hit counts, not per-candidate scores. The scores saved here are the canonical frozen system for P28.",
                sha256={f: sha(f) for f in ("frozen_system.pt", "frozen_scores.npz", "selected.csv")}, seconds=round(time.monotonic() - start))
    (OUT / "freeze.json").write_text(json.dumps(gate, indent=2))
    print(json.dumps(gate, indent=2))


# ----------------------------------------------------------------------------
# records, paths and deletions
# ----------------------------------------------------------------------------
def code(kind: int, a, b) -> np.ndarray:
    return kind * BIG + np.asarray(a, dtype=np.int64) * SPAN + np.asarray(b, dtype=np.int64)


def parts(codes: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    codes = np.asarray(codes, dtype=np.int64)
    return codes // BIG, (codes % BIG) // SPAN, codes % SPAN


def context(q: dict) -> SimpleNamespace:
    m, _ = S.strict_membership(q["u"], (q["fold"],))
    mp = (m > 0).T.tocsr()  # protein x visible training pathway
    vis = np.flatnonzero(q["visible"])
    mean = q["evidence"].astype(np.float64).reshape(-1, len(TYPES)).mean(0)
    return SimpleNamespace(q=q, m=m, mp=mp, vis=vis, cands=q["pool"][vis], tie=pk.tie[q["pool"][vis]], dm=np.asarray(mp.sum(1)).ravel().astype(float),
                           ds=np.asarray(mp.sum(0)).ravel().astype(float), mean=np.where(mean > 0, mean, 1.0))


def degree_product(ctx: SimpleNamespace, codes: np.ndarray) -> np.ndarray:
    kind, a, b = parts(codes)
    out = np.empty(len(kind))
    for value, left, right in ((INTERACTION, DP, DP), (ANNOTATION, DG, DT), (MEMBERSHIP, ctx.ds, ctx.dm)):
        pick = kind == value
        out[pick] = left[a[pick]] * right[b[pick]]
    return out


def paths(ctx: SimpleNamespace, cand: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Every counted simple path from each supplied protein to `cand` in the query's permitted graph: supplied-protein
    position, path type, weight, the two or three records on it (-1 where there is no third) and its middle node."""
    w = lambda *d: np.prod([np.asarray(x, dtype=float) ** -A.DAMPING for x in np.broadcast_arrays(*d)], axis=0)  # noqa: E731
    pair = lambda u, v: code(INTERACTION, np.minimum(u, v), np.maximum(u, v))  # noqa: E731
    mp, dm, ds = ctx.mp, ctx.dm, ctx.ds
    part_c, term_c, pw_c = PB[cand].indices, GB[cand].indices, mp[cand].indices
    out = []

    def add(i: int, kind: str, weight, r1, r2, r3=None, mid=None) -> None:
        weight = np.atleast_1d(np.asarray(weight, dtype=float))
        size = len(weight)
        if size:
            full = lambda r: np.full(size, -1, dtype=np.int64) if r is None else np.broadcast_to(np.asarray(r, dtype=np.int64), size)  # noqa: E731
            out.append((np.full(size, i), np.full(size, TYPES.index(kind)), weight, np.stack([full(r1), full(r2), full(r3)], 1), full(mid)))

    for i, s in enumerate(ctx.q["clues"]):
        part_s, term_s, pw_s = PB[s].indices, GB[s].indices, mp[s].indices
        if cand in part_s:
            add(i, "P", w(DP[s], DP[cand]), pair(s, cand), None)
        a = np.intersect1d(part_s, part_c)
        add(i, "PP", w(DP[s], DP[a], DP[a], DP[cand]), pair(s, a), pair(a, cand), mid=a)
        g = np.intersect1d(term_s, term_c)
        add(i, "F", w(DG[s], DT[g], DT[g], DG[cand]), code(ANNOTATION, s, g), code(ANNOTATION, cand, g), mid=g)
        t = np.intersect1d(pw_s, pw_c)
        add(i, "M", w(dm[s], ds[t], ds[t], dm[cand]), code(MEMBERSHIP, t, s), code(MEMBERSHIP, t, cand), mid=t)
        near_s, near_c = part_s[part_s != cand], part_c[part_c != s]
        sub = GB[near_s][:, term_c].tocoo()
        a, g = near_s[sub.row], term_c[sub.col]
        add(i, "PF", w(DP[s], DP[a], DG[a], DT[g], DT[g], DG[cand]), pair(s, a), code(ANNOTATION, a, g), code(ANNOTATION, cand, g), a)
        sub = GB[near_c][:, term_s].tocoo()
        a, g = near_c[sub.row], term_s[sub.col]
        add(i, "FP", w(DG[s], DT[g], DT[g], DG[a], DP[a], DP[cand]), code(ANNOTATION, s, g), code(ANNOTATION, a, g), pair(a, cand), a)
        sub = mp[near_s][:, pw_c].tocoo()
        a, t = near_s[sub.row], pw_c[sub.col]
        add(i, "PM", w(DP[s], DP[a], dm[a], ds[t], ds[t], dm[cand]), pair(s, a), code(MEMBERSHIP, t, a), code(MEMBERSHIP, t, cand), a)
        sub = mp[near_c][:, pw_s].tocoo()
        a, t = near_c[sub.row], pw_s[sub.col]
        add(i, "MP", w(dm[s], ds[t], ds[t], dm[a], DP[a], DP[cand]), code(MEMBERSHIP, t, s), code(MEMBERSHIP, t, a), pair(a, cand), a)
    if not out:
        return np.empty(0, int), np.empty(0, int), np.empty(0), np.empty((0, 3), np.int64), np.empty(0, np.int64)
    return tuple(np.concatenate(x) for x in zip(*out))


def drop_entries(mat: sparse.spmatrix, rows: np.ndarray, cols: np.ndarray) -> sparse.csr_matrix:
    coo = mat.tocoo()
    keep = ~np.isin(coo.row.astype(np.int64) * mat.shape[1] + coo.col, np.asarray(rows, dtype=np.int64) * mat.shape[1] + np.asarray(cols, dtype=np.int64))
    assert (~keep).sum() == len(rows), "a record to delete is not in the permitted graph"
    return sparse.csr_matrix((coo.data[keep], (coo.row[keep], coo.col[keep])), shape=mat.shape)


def reduced(ctx: SimpleNamespace, codes: np.ndarray) -> tuple[sparse.spmatrix, sparse.spmatrix, sparse.spmatrix]:
    kind, a, b = parts(np.unique(codes))
    i, g, t = kind == INTERACTION, kind == ANNOTATION, kind == MEMBERSHIP
    return (drop_entries(ORIG_P, np.r_[a[i], b[i]], np.r_[b[i], a[i]]) if i.any() else ORIG_P,
            drop_entries(ORIG_G, a[g], b[g]) if g.any() else ORIG_G, drop_entries(ctx.m, a[t], b[t]) if t.any() else ctx.m)


@contextmanager
def graph(pm: sparse.spmatrix, gm: sparse.spmatrix):
    """Everything that reads the interaction or annotation graph reads these while the block runs."""
    old = (pk.P, pk.G, A.PN, A.GN, A.GG_SELF, A._PB, A._GB, A._GC)
    pk.P, pk.G = pm, gm
    A.PN, A.GN = A.weighted(pm > 0), A.weighted(gm > 0)
    A.GG_SELF = np.asarray(A.GN.multiply(A.GN).sum(1)).ravel()
    A._PB, A._GB = (pm > 0).tocsr(), (gm > 0).tocsr()
    A._GC = A._GB.tocsc()
    try:
        yield
    finally:
        pk.P, pk.G, A.PN, A.GN, A.GG_SELF, A._PB, A._GB, A._GC = old


# ----------------------------------------------------------------------------
# rescoring with the frozen system
# ----------------------------------------------------------------------------
def _init() -> None:
    torch.set_num_threads(1)
    _CTX.update(motif=c.load_model(), frozen=torch.load(OUT / "frozen_system.pt", weights_only=False), queries=torch.load(WORK / "queries.pt", weights_only=False), nets={}, models={})
    sel = pd.read_csv(OUT / "selected.csv")
    _CTX["selected"] = {int(path): dict(zip(g.seed.astype(int), g.position.astype(int))) for path, g in sel.groupby("path")}


def scorer(o: int, seed: int) -> tuple[torch.nn.Module, dict]:
    if (o, seed) not in _CTX["models"]:
        f = _CTX["frozen"][(o, seed)]["evidence"]
        model = A.EvidenceRanker(6, len(TYPES))
        model.load_state_dict(f["state"])
        _CTX["models"][(o, seed)] = (model.eval(), f)
    return _CTX["models"][(o, seed)]


def final_score(o: int, seed: int, x: np.ndarray, table: np.ndarray) -> np.ndarray:
    model, f = scorer(o, seed)
    with torch.no_grad():
        return model(torch.tensor((x - f["mu"]) / f["sd"], dtype=torch.float32), torch.tensor((table - f["emu"]) / f["esd"], dtype=torch.float32)).numpy()


def network(o: int, seed: int) -> torch.nn.Module:
    if (o, seed) not in _CTX["nets"]:
        net = p26.make_net("motif", seed)
        net.load_state_dict(torch.load(S.model_file("motif", (o,), seed), map_location="cpu", weights_only=True), strict=True)
        _CTX["nets"][(o, seed)] = net.eval()
    return _CTX["nets"][(o, seed)]


def rescore(ctx: SimpleNamespace, codes: np.ndarray, full: bool, seeds: list[int]) -> dict:
    """Final scores of the visible candidates after deleting `codes`. Returns {"evidence": {seed: scores}} and, if
    `full`, also {"full": {seed: scores}} with rule scores and network representations recomputed (weights unchanged).
    The candidate list is never rebuilt."""
    q, o = ctx.q, ctx.q["fold"]
    pool, blank = q["pool"], np.zeros(len(q["pool"]), dtype=bool)  # `blank` stands where a label array is expected
    pm, gm, m2 = reduced(ctx, codes)
    with graph(pm, gm):
        raw = A.evidence(q["clues"], ctx.cands, m2).astype(np.float32)
        if full:
            rules = n.old.fixed_scores(q["clues"], m2, "hard")
            view = c.prefix(_CTX["motif"], p24.local_graph(np.r_[q["clues"], pool], list(range(5)), m2))
    table = A.scale(raw.astype(np.float64))
    out = dict(evidence={}, raw=raw)
    for seed in seeds:
        k = SEEDS.index(seed)
        out["evidence"][seed] = final_score(o, seed, S.features(dict(q, target=blank), A.BASE_SOURCES, False, k)[0], table)
    if full:
        out.update(full={}, vote=rules["vote"][pool].astype(np.float32), walk=rules["walk"][pool].astype(np.float32), motif={})
        for seed in seeds:
            k = SEEDS.index(seed)
            with torch.no_grad():
                out["motif"][seed] = network(o, seed)(dict(pool=pool, views=[view])).numpy().astype(np.float32)
            motif = np.zeros((3, len(pool)), dtype=np.float32)
            motif[k] = out["motif"][seed]
            rec = dict(pool=pool, visible=q["visible"], target=blank, vote=out["vote"], walk=out["walk"], motif=motif)
            out["full"][seed] = final_score(o, seed, S.features(rec, A.BASE_SOURCES, False, k)[0], table)
    return out


def sensitivity(ctx: SimpleNamespace, seed: int, x_row: np.ndarray, raw: np.ndarray) -> np.ndarray:
    """d(candidate's final score) / d(raw evidence value), for each supplied protein and path type, by automatic
    differentiation through the scaling and the frozen scorer, in double precision. The query mean is held fixed."""
    model, f = scorer(ctx.q["fold"], seed)
    model = copy.deepcopy(model).double()
    value = torch.tensor(raw, dtype=torch.float64, requires_grad=True)
    table = (torch.asinh(value / torch.tensor(ctx.mean)) - torch.tensor(f["emu"], dtype=torch.float64)) / torch.tensor(f["esd"], dtype=torch.float64)
    base = torch.tensor((x_row - f["mu"]) / f["sd"], dtype=torch.float64)
    model(base[None, :], table[None, :, :]).sum().backward()
    return value.grad.numpy()


def explain(ctx: SimpleNamespace, seed: int, j: int) -> SimpleNamespace:
    """On-path records of candidate j with two rankings: `cited` (estimated fall of the candidate's own score if the
    record goes) and `weight` (path weight through the record, each type over its query mean). No label is read."""
    assert "target" not in ctx.q
    ci, ti, wt, recs, mid = paths(ctx, int(ctx.cands[j]))
    total = np.zeros((5, len(TYPES)))
    np.add.at(total, (ci, ti), wt)
    codes = np.unique(recs[recs >= 0])
    through = np.zeros((len(codes), 5, len(TYPES)))
    for col in range(3):
        ok = recs[:, col] >= 0
        np.add.at(through, (np.searchsorted(codes, recs[ok, col]), ci[ok], ti[ok]), wt[ok])
    k = SEEDS.index(seed)
    x_row = S.features(dict(ctx.q, target=np.zeros(len(ctx.q["pool"]), dtype=bool)), A.BASE_SOURCES, False, k)[0][j]
    grad = sensitivity(ctx, seed, x_row, total)
    return SimpleNamespace(codes=codes, cited=(through * grad).sum((1, 2)), weight=(through / ctx.mean).sum((1, 2)), total=total, grad=grad, x_row=x_row,
                           paths=(ci, ti, wt, recs, mid))


def match(ctx: SimpleNamespace, chosen: np.ndarray, pool: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray | None, float]:
    """For each chosen record, one record of the same kind from `pool`: random among the five nearest in the log of
    the product of endpoint degrees, without replacement, never a chosen record. None if that cannot be done."""
    pool = np.setdiff1d(pool, chosen)
    kind, free = pool // BIG, np.ones(len(pool), dtype=bool)
    lp, lc = np.log(degree_product(ctx, pool)), np.log(degree_product(ctx, chosen))
    out, gaps = [], []
    for r, target in zip(chosen, lc):
        idx = np.flatnonzero(free & (kind == r // BIG))
        if len(idx) == 0:
            return None, float("nan")
        pick = int(rng.choice(idx[np.argsort(np.abs(lp[idx] - target), kind="stable")[:5]]))
        free[pick] = False
        out.append(pool[pick])
        gaps.append(abs(lp[pick] - target))
    return np.array(out, dtype=np.int64), float(np.mean(gaps))


def off_path_pool(ctx: SimpleNamespace, chosen: np.ndarray, on_path: np.ndarray) -> np.ndarray:
    """Records that share a protein with a chosen record and lie on no counted path of the candidate."""
    out = [np.empty(0, np.int64)]
    for kind, a, b in zip(*parts(chosen)):
        if kind == INTERACTION:
            out += [code(INTERACTION, np.minimum(u, PB[u].indices), np.maximum(u, PB[u].indices)) for u in (a, b)]
        elif kind == ANNOTATION:
            out.append(code(ANNOTATION, a, GB[a].indices))
        else:
            out.append(code(MEMBERSHIP, ctx.mp[b].indices, b))
    return np.setdiff1d(np.concatenate(out), on_path)


def generator(*key) -> np.random.Generator:
    return np.random.default_rng(int(hashlib.sha256(("P28:" + ":".join(map(str, key))).encode()).hexdigest()[:12], 16))


def kinds(codes: np.ndarray) -> str:
    kind = parts(codes)[0]
    return f"I{int((kind == 0).sum())}A{int((kind == 1).sum())}M{int((kind == 2).sum())}"


def _job(index: int) -> tuple[list, list, dict]:
    q = _CTX["queries"][index]
    picks = _CTX["selected"].get(q["path"], {})
    if not picks:
        return [], [], {}
    ctx, o = context(q), q["fold"]
    zero = rescore(ctx, np.empty(0, np.int64), True, SEEDS)
    check = dict(path=q["path"], vote=float(np.abs(zero["vote"] - q["vote"]).max()), walk=float(np.abs(zero["walk"] - q["walk"]).max()), evidence=float(np.abs(zero["raw"] - q["evidence"]).max()),
                 motif=max(float(np.abs(zero["motif"][s] - q["motif"][SEEDS.index(s)]).max()) for s in SEEDS),
                 final=max(float(np.abs(zero[t][s] - q["scores"][s]["evidence_by_clue"]).max()) for t in ("full", "evidence") for s in SEEDS),
                 same_top=all(set(np.flatnonzero(ranks(zero["full"][s], ctx.tie) < TOP)) == set(np.flatnonzero(ranks(q["scores"][s]["evidence_by_clue"], ctx.tie) < TOP)) for s in SEEDS),
                 path_sum=0.0, all_deleted_left=0.0)
    wanted, info, rows, cited_rows = {}, {}, [], []

    def ask(codes: np.ndarray, full: bool, seed: int, **tag) -> None:
        key = tuple(np.sort(codes).tolist())
        wanted.setdefault(key, dict(full=False, seeds=set(), tags=[]))
        wanted[key]["full"] |= full
        wanted[key]["seeds"].add(seed)
        wanted[key]["tags"].append(dict(tag, seed=seed, full=full, records=len(codes), kinds=kinds(codes)))

    for seed, j in picks.items():
        ex = explain(ctx, seed, j)
        raw_j = q["evidence"][j].astype(np.float64)
        check["path_sum"] = max(check["path_sum"], float(np.abs(ex.total - raw_j).max() / max(raw_j.max(), 1e-12)))
        before = q["scores"][seed]["evidence_by_clue"]
        lead, rank = lead_and_rank(before, j, ctx.tie)
        info[seed] = dict(j=j, lead=lead, rank=rank, sd=float(before.std()), score=float(before[j]), on_path=len(ex.codes))
        by_cited, by_weight = np.lexsort((ex.codes, -ex.cited)), np.lexsort((ex.codes, -ex.weight))
        ci, ti, wt, recs, mid = ex.paths
        for place, r in enumerate(by_cited[:max(BUDGETS)]):
            on = np.flatnonzero((recs == ex.codes[r]).any(1))
            top = on[np.argmax(wt[on])]
            kind, a, b = (int(v[0]) for v in parts(ex.codes[r:r + 1]))
            cited_rows.append(dict(path=q["path"], seed=seed, candidate=int(ctx.cands[j]), place=place, kind="IAM"[kind], a=a, b=b, estimated_fall=float(ex.cited[r]), weight_score=float(ex.weight[r]),
                                   paths_through=len(on), heaviest_type=TYPES[ti[top]], heaviest_supplied=int(q["clues"][ci[top]]), heaviest_middle=int(mid[top])))
        for k in BUDGETS:
            if len(ex.codes) < k:
                continue
            sets = dict(cited=ex.codes[by_cited[:k]], weight=ex.codes[by_weight[:k]])
            for name, chosen in sets.items():
                ask(chosen, True, seed, cond=name, k=k, draw=0, estimate=float(ex.cited[np.searchsorted(ex.codes, chosen)].sum()))
                for d in range(3 if k == PRIMARY_K else 1):
                    other, gap = match(ctx, chosen, ex.codes, generator(q["path"], ctx.cands[j], seed, k, name, d))
                    if other is not None:
                        ask(other, True, seed, cond="matched_" + name, k=k, draw=d, gap=gap)
            other, gap = match(ctx, sets["cited"], off_path_pool(ctx, sets["cited"], ex.codes), generator(q["path"], ctx.cands[j], seed, k, "off", 0))
            if other is not None:
                ask(other, True, seed, cond="off_cited", k=k, draw=0, gap=gap)
            ask(np.setdiff1d(ex.codes, sets["cited"]), False, seed, cond="keep_cited", k=k, draw=0)
        ask(ex.codes, False, seed, cond="all", k=0, draw=0)
    for key, want in wanted.items():
        res = rescore(ctx, np.array(key, dtype=np.int64), want["full"], sorted(want["seeds"]))
        for tag in want["tags"]:
            seed, base = tag["seed"], info[tag["seed"]]
            if tag["cond"] == "all":
                check["all_deleted_left"] = max(check["all_deleted_left"], float(res["raw"][base["j"]].max()))
            for test in (("evidence", "full") if tag["full"] else ("evidence",)):
                s = res[test][seed]
                lead, rank = lead_and_rank(s, base["j"], ctx.tie)
                rows.append(dict(path=q["path"], group=q["group"], fold=o, seed=seed, candidate=int(ctx.cands[base["j"]]), test=test, cond=tag["cond"], k=tag["k"], draw=tag["draw"], records=tag["records"],
                                 kinds=tag["kinds"], gap=tag.get("gap", np.nan), estimate=tag.get("estimate", np.nan), on_path=base["on_path"], lead_before=base["lead"] / base["sd"],
                                 lead_after=lead / base["sd"], rank_before=base["rank"], rank_after=rank, own_fall=(base["score"] - float(s[base["j"]])) / base["sd"]))
    return rows, cited_rows, check


def zero_ok(ch: dict) -> bool:
    return ch["vote"] == 0 and ch["walk"] == 0 and ch["evidence"] == 0 and ch["motif"] < 1e-4 and ch["final"] < 1e-4 and ch["same_top"] and ch["path_sum"] < 1e-6 and ch["all_deleted_left"] < 1e-9


def run() -> None:
    assert json.loads((OUT / "freeze.json").read_text())["passed"] and json.loads((OUT / "selftest.json").read_text())["passed"]
    start, n_queries = time.monotonic(), len(torch.load(WORK / "queries.pt", weights_only=False))
    rows, cited, checks = [], [], []
    with ProcessPoolExecutor(max_workers=2, initializer=_init) as ex:
        for i, (r, e, ch) in enumerate(ex.map(_job, range(n_queries), chunksize=4)):
            if ch and not zero_ok(ch):
                raise SystemExit(f"A zero-deletion or path-listing check FAILED: {ch}")
            rows += r
            cited += e
            checks += [ch] if ch else []
            if (i + 1) % 100 == 0:
                print("queries", i + 1, "of", n_queries, round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "deletions.csv.gz", index=False)
    pd.DataFrame(cited).to_csv(OUT / "explanations.csv.gz", index=False)
    ch = pd.DataFrame(checks)
    report = dict(queries_checked=len(ch), largest={k: float(ch[k].max()) for k in ("vote", "walk", "evidence", "motif", "final", "path_sum", "all_deleted_left")},
                  same_top20_in_all=bool(ch.same_top.all()), passed=bool(all(zero_ok(x) for x in checks)), seconds=round(time.monotonic() - start))
    (OUT / "run_checks.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


# ----------------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------------
def selftest() -> None:
    _init()
    out, sample = {}, [i for i, q in enumerate(_CTX["queries"]) if q["path"] in _CTX["selected"]][::37][:16]
    unchanged, brute, listing, deriv, zero = [], [], [], [], []
    for index in sample:
        q = _CTX["queries"][index]
        ctx = context(q)
        seed, j = next(iter(_CTX["selected"][q["path"]].items()))
        with graph(ORIG_P, ORIG_G):
            unchanged.append(float(np.abs(A.evidence(q["clues"], ctx.cands, ctx.m).astype(np.float32) - q["evidence"]).max()))
        ex = explain(ctx, seed, j)
        raw_j = q["evidence"][j].astype(np.float64)
        listing.append(float(np.abs(ex.total - raw_j).max() / max(raw_j.max(), 1e-12)))
        # after deleting six on-path records: matrix products against explicit enumeration, both on the changed graph
        gone = generator("selftest", q["path"]).choice(ex.codes, size=min(6, len(ex.codes)), replace=False)
        pm, gm, m2 = reduced(ctx, gone)
        with graph(pm, gm):
            fast = A.evidence(q["clues"], ctx.cands[[j]], m2)[0]
            slow = np.stack([A.brute_force(int(s), int(ctx.cands[j]), m2) for s in q["clues"]])
        brute.append(float(np.abs(fast - slow).max() / max(slow.max(), 1e-12)))
        # derivative: automatic differentiation against a small finite change, on entries away from zero
        model, f = scorer(q["fold"], seed)
        model64 = copy.deepcopy(model).double()

        def score_of(raw: np.ndarray) -> float:
            table = (np.arcsinh(raw / ctx.mean) - f["emu"]) / f["esd"]
            with torch.no_grad():
                return float(model64(torch.tensor((ex.x_row - f["mu"]) / f["sd"], dtype=torch.float64)[None, :], torch.tensor(table, dtype=torch.float64)[None, :, :]))
        for i, t in zip(*np.nonzero(ex.total)):
            step = np.zeros_like(ex.total)
            step[i, t] = 1e-6 * ctx.mean[t]
            numeric = (score_of(ex.total + step) - score_of(ex.total - step)) / (2 * step[i, t])
            deriv.append(abs(numeric - ex.grad[i, t]) / max(abs(numeric), abs(ex.grad[i, t]), 1e-12))
        res = rescore(ctx, np.empty(0, np.int64), True, SEEDS)
        zero.append(max(float(np.abs(res[t][s] - q["scores"][s]["evidence_by_clue"]).max()) for t in ("full", "evidence") for s in SEEDS))
    deriv = np.array(deriv)
    out["queries_sampled"] = len(sample)
    out["evidence_on_unchanged_graph_largest_difference"] = max(unchanged)
    out["evidence_on_changed_graph_products_against_enumeration_largest_relative_difference"] = max(brute)
    out["listed_paths_against_evidence_largest_relative_difference"] = max(listing)
    out["derivative_against_finite_difference"] = dict(entries=len(deriv), median_relative_difference=float(np.median(deriv)), share_within_one_in_a_thousand=float((deriv < 1e-3).mean()),
                                                       note="entries beyond that sit at a kink of the scorer (ReLU or maximum), where a finite step crosses it")
    out["zero_deletion_largest_score_difference"] = max(zero)
    out["passed"] = bool(max(unchanged) == 0 and max(brute) < 1e-9 and max(listing) < 1e-6 and np.median(deriv) < 1e-6 and (deriv < 1e-3).mean() >= 0.95 and max(zero) < 1e-4)
    (OUT / "selftest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    if not out["passed"]:
        raise SystemExit("P28 self-test FAILED. Per protocol, nothing is measured until it passes.")


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def boot(values: pd.Series) -> dict:
    """Mean over pathways with a 95% interval; overlap groups are resampled together. `values` is indexed by (path, group)."""
    v, g = values.to_numpy(dtype=float), values.index.get_level_values("group").to_numpy()
    ids, inv = np.unique(g, return_inverse=True)
    sums, counts = np.bincount(inv, weights=v), np.bincount(inv)
    pick = np.random.default_rng(2828).integers(0, len(ids), size=(5000, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return dict(estimate=float(v.mean()), low=float(np.quantile(means, 0.025)), high=float(np.quantile(means, 0.975)), pathways=len(v))


def analyze() -> None:
    d = pd.read_csv(OUT / "deletions.csv.gz")
    assert not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))
    labels, sel = torch.load(WORK / "labels.pt", weights_only=False), pd.read_csv(OUT / "selected.csv")
    sel["member"] = [bool(labels[p][j]) for p, j in zip(sel.path, sel.position)]
    d["drop"], d["exit"], d["places"] = d.lead_before - d.lead_after, (d.rank_after >= TOP).astype(float), d.rank_after - d.rank_before
    per = d.groupby(["path", "group", "seed", "test", "cond", "k"])[["drop", "exit", "places", "own_fall", "estimate"]].mean().reset_index()  # matched draws averaged within a prediction
    wide = {m: per.pivot_table(index=["path", "group", "seed", "test", "k"], columns="cond", values=m) for m in ("drop", "exit", "places")}

    def contrast(measure: str, test: str, k: int, left: str, right: str | None, keep: pd.Index | None = None) -> dict:
        t = wide[measure].xs((test, k), level=("test", "k")).dropna(subset=[left] + ([right] if right else []))
        if keep is not None:
            t = t[t.index.droplevel("group").isin(keep)]
        v = (t[left] - (t[right] if right else 0)).groupby(level=["path", "group"]).mean()  # a pathway's value: mean over its seeds
        return dict(measure=measure, test=test, k=k, left=left, right=right or "", predictions=len(t), **boot(v))

    out = []
    for test in ("full", "evidence"):
        for k in BUDGETS:
            for measure in ("drop", "exit", "places"):
                out += [contrast(measure, test, k, a, b) for a, b in (("cited", None), ("weight", None), ("matched_cited", None), ("matched_weight", None), ("off_cited", None),
                                                                       ("cited", "matched_cited"), ("weight", "matched_weight"), ("cited", "weight"), ("cited", "off_cited"))]
            if test == "evidence":
                out += [contrast("drop", test, k, "keep_cited", None)]
    out.append(contrast("drop", "evidence", 0, "all", None))
    out.append(contrast("exit", "evidence", 0, "all", None))
    con = pd.DataFrame(out)
    members = pd.MultiIndex.from_frame(sel[sel.member][["path", "seed"]])
    others = pd.MultiIndex.from_frame(sel[~sel.member][["path", "seed"]])
    sub = [dict(contrast("drop", "full", PRIMARY_K, "cited", "matched_cited", keep), subgroup=name) for name, keep in (("recorded member", members), ("not recorded", others))]
    sub += [dict(contrast("drop", "full", PRIMARY_K, "cited", "matched_cited", pd.MultiIndex.from_frame(sel[sel.seed == s][["path", "seed"]])), subgroup=f"seed {s}") for s in SEEDS]
    pd.DataFrame(sub).to_csv(OUT / "subgroups.csv", index=False)
    con.to_csv(OUT / "contrasts.csv", index=False)

    get = lambda measure, test, k, a, b="": con[(con.measure == measure) & (con.test == test) & (con.k == k) & (con.left == a) & (con.right == b)].iloc[0]  # noqa: E731
    above = lambda r: bool(r.low > 0)  # noqa: E731
    beats = lambda test, name: above(get("drop", test, PRIMARY_K, name, "matched_" + name)) and above(get("drop", test, PRIMARY_K, name))  # noqa: E731
    cited, weight, versus = beats("full", "cited"), beats("full", "weight"), get("drop", "full", PRIMARY_K, "cited", "weight")
    if cited and not weight:
        verdict = "the cited-record method is carried forward; the weight-only method is not validated"
    elif cited and weight and versus.low > 0:
        verdict = "both methods beat their matched controls and the evidence favours the cited-record method"
    elif cited and weight:
        verdict = "both methods beat their matched controls; " + ("weight-only does better than cited" if versus.high < 0 else "their difference is uncertain") + "; either is reasonable and preferring the simpler is a practical choice"
    elif weight:
        verdict = "only the weight-only method beats its matched control; the cited-record method is not validated"
    else:
        verdict = "neither method is shown to pick out the records that support a prediction"
    scope = "claims are limited to the added scorer" if beats("evidence", "cited") and not cited else "no limitation to the added scorer is triggered"
    eligible = per[(per.test == "full") & (per.k == PRIMARY_K)].pivot_table(index=["path", "seed"], columns="cond", values="drop")
    all_drop = get("drop", "evidence", 0, "all")
    e1 = per[(per.test == "evidence") & (per.cond == "cited")]
    num = lambda r: dict(estimate=float(r.estimate), low=float(r.low), high=float(r.high), predictions=int(r.predictions), pathways=int(r.pathways))  # noqa: E731
    result = dict(
        population=dict(selected=len(sel), recorded_members=int(sel.member.sum()), with_three_cited_records=int(eligible.cited.notna().sum()),
                        with_matched_control_for_cited=int(eligible.matched_cited.notna().sum()), with_matched_control_for_weight_only=int(eligible.matched_weight.notna().sum()),
                        with_off_path_control=int(eligible.off_cited.notna().sum()), cited_and_weight_only_sets_identical_at_k3=int((d[(d.test == "full") & (d.k == PRIMARY_K) & (d.cond == "cited")].set_index(["path", "seed"]).lead_after
                                                                                                                                 == d[(d.test == "full") & (d.k == PRIMARY_K) & (d.cond == "weight")].set_index(["path", "seed"]).lead_after).sum())),
        primary=dict(contrast="drop in lead, 3 cited records minus 3 matched records on other paths, full rescoring with candidates fixed", **num(get("drop", "full", PRIMARY_K, "cited", "matched_cited")),
                     own_drop=num(get("drop", "full", PRIMARY_K, "cited")), beats_control=cited),
        weight_only=dict(**num(get("drop", "full", PRIMARY_K, "weight", "matched_weight")), own_drop=num(get("drop", "full", PRIMARY_K, "weight")), beats_control=weight),
        cited_minus_weight_only=num(versus), verdict=verdict, scope=scope,
        evidence_only_primary=dict(**num(get("drop", "evidence", PRIMARY_K, "cited", "matched_cited")), beats_control=beats("evidence", "cited")),
        ratio_of_total_drops_evidence_only=None if not all_drop.low > 0 else {int(k): float(per[(per.test == "evidence") & (per.cond == "cited") & (per.k == k)]["drop"].sum()
                                                                                              / per[(per.test == "evidence") & (per.cond == "all")].merge(per[(per.test == "evidence") & (per.cond == "cited") & (per.k == k)][["path", "seed"]])["drop"].sum()) for k in BUDGETS},
        first_order_estimate_against_actual_own_score_fall={int(k): dict(spearman=float(spearmanr(e1[e1.k == k].estimate, e1[e1.k == k].own_fall)[0]), predictions=int((e1.k == k).sum())) for k in BUDGETS},
        note="Training pathways, clue draw 20, strict evidence policy. Results apply to proteins the evidence scorer promoted into the top 20. No development or reserved pathway was read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    show = con[(con.measure.isin(["drop", "exit"])) & (con.k.isin([0, PRIMARY_K]))][["measure", "test", "k", "left", "right", "estimate", "low", "high", "predictions", "pathways"]]
    print(show.round(3).to_string(index=False))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    dict(freeze=freeze, selftest=selftest, run=run, analyze=analyze)[ARGS.command]()
