"""P29 stage 1: build each query's evidence graphs once and store them compactly.

Why this file exists. export_primekg.py and run_p29.py rebuild every candidate's graph in Python at every training
step. On this project's 2-core machine that makes the declared fits take about 200 core-hours (AMENDMENT_1.md).
This script does the same work once per query. It reuses the pilot's own evidence_graph.py and models.pack without
change, so the graphs are the ones the declared code builds. It differs from export_primekg.py in three declared
ways: paths are listed faster (checked equal to P28's listing), the two "hash-selected" paths in a cell are chosen
by a fast integer hash instead of SHA-256, and only training clue draws 20 and 21 are prepared.

Stage 1 prepares the `shared` graph and the 30 descriptors, which is all the `shared` and `summary` arms need.
Labels are written to a separate file. Only training pathways are read; reserved pathways are never touched.

Usage: python prepare_stage1.py --base /path/to/motif_stage3 --out /path/to/p29_stage1_cache [--limit N]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--base", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--limit", type=int, default=0, help="queries per split and fold, for the gate; 0 means all")
ARGS = parser.parse_args()
_argv, sys.argv = sys.argv, ["p28.py", "--base", str(ARGS.base.resolve()), "analyze"]
sys.path.insert(0, str(HERE.parent / "P28"))
import p28 as B  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

from evidence_graph import build_graph, descriptors, path_key, retain_paths, validate_paths  # noqa: E402
from models import pack  # noqa: E402

A, S, pk = B.A, B.S, B.pk
TRAIN_DRAWS, CAP, HEAVIEST = (20, 21), 4, 2
PB, GB, DP, DG, DT = B.PB, B.GB, B.DP, B.DG, B.DT
GBC = GB.tocsc()
_CTX: dict = {}


def clue_tables(clues: np.ndarray, mp) -> list[SimpleNamespace]:
    """Per supplied protein, the slices that every candidate of the query reuses."""
    mpc = mp.tocsc()
    out = []
    for s in clues:
        part, term, pw = PB[s].indices, GB[s].indices, mp[s].indices
        out.append(SimpleNamespace(s=int(s), part=part, term=term, pw=pw, g_near=GB[part].tocsc(), m_near=mp[part].tocsc(),
                                   g_term=GBC[:, term].tocsr(), m_pw=mpc[:, pw].tocsr()))
    return out


def fast_paths(ctx: SimpleNamespace, tables: list[SimpleNamespace], cand: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The same paths as P28's `paths` (supplied-protein position, type, weight, records), listed with slices shared
    across candidates. Equality with `B.paths` is checked on sampled candidates before anything is prepared."""
    w = lambda *d: np.prod([np.asarray(x, dtype=float) ** -A.DAMPING for x in np.broadcast_arrays(*d)], axis=0)  # noqa: E731
    pair = lambda u, v: B.code(B.INTERACTION, np.minimum(u, v), np.maximum(u, v))  # noqa: E731
    ann, mem = lambda p, g: B.code(B.ANNOTATION, p, g), lambda t, p: B.code(B.MEMBERSHIP, t, p)  # noqa: E731
    mp, dm, ds = ctx.mp, ctx.dm, ctx.ds
    part_c, term_c, pw_c = PB[cand].indices, GB[cand].indices, mp[cand].indices
    out = []

    def add(i: int, kind: str, weight, r1, r2, r3=None) -> None:
        weight = np.atleast_1d(np.asarray(weight, dtype=float))
        n = len(weight)
        if n:
            full = lambda r: np.full(n, -1, dtype=np.int64) if r is None else np.broadcast_to(np.asarray(r, dtype=np.int64), n)  # noqa: E731
            out.append((np.full(n, i), np.full(n, B.TYPES.index(kind)), weight, np.stack([full(r1), full(r2), full(r3)], 1)))

    for i, t in enumerate(tables):
        s = t.s
        if cand in t.part:
            add(i, "P", w(DP[s], DP[cand]), pair(s, cand), None)
        a = np.intersect1d(t.part, part_c)
        add(i, "PP", w(DP[s], DP[a], DP[a], DP[cand]), pair(s, a), pair(a, cand))
        g = np.intersect1d(t.term, term_c)
        add(i, "F", w(DG[s], DT[g], DT[g], DG[cand]), ann(s, g), ann(cand, g))
        q = np.intersect1d(t.pw, pw_c)
        add(i, "M", w(dm[s], ds[q], ds[q], dm[cand]), mem(q, s), mem(q, cand))
        near_c = part_c[part_c != s]
        sub = t.g_near[:, term_c].tocoo()
        a, g = t.part[sub.row], term_c[sub.col]
        keep = a != cand
        a, g = a[keep], g[keep]
        add(i, "PF", w(DP[s], DP[a], DG[a], DT[g], DT[g], DG[cand]), pair(s, a), ann(a, g), ann(cand, g))
        sub = t.g_term[near_c].tocoo()
        a, g = near_c[sub.row], t.term[sub.col]
        add(i, "FP", w(DG[s], DT[g], DT[g], DG[a], DP[a], DP[cand]), ann(s, g), ann(a, g), pair(a, cand))
        sub = t.m_near[:, pw_c].tocoo()
        a, q = t.part[sub.row], pw_c[sub.col]
        keep = a != cand
        a, q = a[keep], q[keep]
        add(i, "PM", w(DP[s], DP[a], dm[a], ds[q], ds[q], dm[cand]), pair(s, a), mem(q, a), mem(q, cand))
        sub = t.m_pw[near_c].tocoo()
        a, q = near_c[sub.row], t.pw[sub.col]
        add(i, "MP", w(dm[s], ds[q], ds[q], dm[a], DP[a], DP[cand]), mem(q, s), mem(q, a), pair(a, cand))
    if not out:
        return np.empty(0, int), np.empty(0, int), np.empty(0), np.empty((0, 3), np.int64)
    return tuple(np.concatenate(x) for x in zip(*out))


def mix(recs: np.ndarray, cell: np.ndarray) -> np.ndarray:
    """A fixed 64-bit integer hash of a path (its records and its cell). No label, no random state."""
    h = cell.astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
    with np.errstate(over="ignore"):
        for col in range(3):
            h ^= (recs[:, col] + 2).astype(np.uint64) * np.uint64(0xBF58476D1CE4E5B9)
            h = (h ^ (h >> np.uint64(30))) * np.uint64(0x94D049BB133111EB)
            h ^= h >> np.uint64(31)
    return h


def retain(ci: np.ndarray, ti: np.ndarray, wt: np.ndarray, recs: np.ndarray) -> np.ndarray:
    """Indices kept: per (supplied protein, type) cell, the two heaviest paths (ties broken exactly as
    evidence_graph.retain_paths does) and two more by the integer hash."""
    if len(wt) == 0:
        return np.empty(0, dtype=int)
    cell = ci * len(B.TYPES) + ti
    by_weight = np.lexsort((recs[:, 2], recs[:, 1], recs[:, 0], -wt, cell))
    first = np.r_[0, np.flatnonzero(np.diff(cell[by_weight])) + 1]
    rank = np.arange(len(wt)) - np.repeat(first, np.diff(np.r_[first, len(wt)]))
    top, rest = by_weight[rank < HEAVIEST], by_weight[rank >= HEAVIEST]
    if len(rest):
        by_hash = rest[np.lexsort((mix(recs[rest], cell[rest]), cell[rest]))]
        first = np.r_[0, np.flatnonzero(np.diff(cell[by_hash])) + 1]
        rank = np.arange(len(rest)) - np.repeat(first, np.diff(np.r_[first, len(rest)]))
        top = np.r_[top, by_hash[rank < CAP - HEAVIEST]]
    return top


def as_paths(clues: np.ndarray, ci: np.ndarray, ti: np.ndarray, wt: np.ndarray, recs: np.ndarray) -> list[dict]:
    out = []
    for c, t, w, r in zip(ci, ti, wt, recs):
        kind, a, b = B.parts(r[r >= 0])
        out.append(dict(source=int(clues[c]), type=int(t), weight=float(w), records=np.stack([kind, a, b], 1).tolist()))
    return sorted(out, key=path_key)


def prepare_one(job: tuple[int, str, int]) -> dict:
    outer, split, index = job
    rec = _CTX["sets"][(outer, split)][index]
    held = tuple(map(int, str(rec["held"]).split("-")))
    assert int(rec["u"]) in _CTX["train"] and outer in held and int(rec["fold"]) in held and (split == "train") == (int(rec["fold"]) != outer)
    clues = np.asarray(_CTX["rules"][(int(rec["u"]), int(rec["draw"]))]["clean" if split == "clean" else "context"])
    m, keep = S.strict_membership(rec["u"], held)
    forbidden = np.flatnonzero(~keep).tolist()
    mp = (m > 0).T.tocsr()
    ctx = SimpleNamespace(q={"clues": clues}, m=m, mp=mp, dm=np.asarray(mp.sum(1)).ravel().astype(float), ds=np.asarray(mp.sum(0)).ravel().astype(float))
    visible = np.flatnonzero(rec["visible"])
    ids = rec["pool"][visible]
    y = np.asarray(rec["target"][visible], dtype=bool)
    features, scores, checks = [], [], 0
    for k, seed in enumerate(B.SEEDS):
        x, yy, tie = S.features(rec, A.BASE_SOURCES, False, k)
        assert np.array_equal(y, yy)
        model, f = _CTX["models"][(outer, seed)]
        with torch.no_grad():
            score = model(torch.tensor((x - f["mu"]) / f["sd"], dtype=torch.float32), torch.tensor((A.table(rec, "evidence_by_clue") - f["emu"]) / f["esd"], dtype=torch.float32)).numpy()
        if split != "train":  # the rebuilt reference must reproduce P27a's committed hit count
            assert int(B.p25.recall20(score, tie, y, rec["den"])[0]) == int(_CTX["reference"].loc[(split, seed, int(rec["path"]), int(rec["draw"]))])
            checks += 1
        features.append(x)
        scores.append(score.astype(np.float64))
    tables, graphs, desc, cover = clue_tables(clues, mp), [], [], np.zeros(4)
    for cand in ids:
        ci, ti, wt, recs = fast_paths(ctx, tables, int(cand))
        kept = retain(ci, ti, wt, recs)
        paths = as_paths(clues, ci[kept], ti[kept], wt[kept], recs[kept])
        validate_paths(clues, int(cand), paths, forbidden)
        desc.append(descriptors(clues, paths))
        graphs.append(build_graph(clues, int(cand), paths, False))
        cover += (len(wt), len(kept), wt.sum(), wt[kept].sum())
    b = pack(graphs)
    x = b["x"].numpy()
    assert np.array_equal(x[:, :8], x[:, :8].astype(np.uint8))  # type one-hot and two role flags are exactly 0 or 1
    name = f"{split}_{int(rec['path'])}_{int(rec['draw'])}"
    np.savez_compressed(_CTX["out"] / f"fold{outer}" / f"{name}.npz", flags=x[:, :8].astype(np.uint8), mass=x[:, 8].copy(), src=b["src"].numpy().astype(np.int32), dst=b["dst"].numpy().astype(np.int32),
                        role=b["role"].numpy().astype(np.uint8), clues=b["clues"].numpy().astype(np.int32), target=b["target"].numpy().astype(np.int32), facts=b["facts"].numpy().astype(np.int32),
                        fact_group=b["fact_group"].numpy().astype(np.int32), descriptors=np.stack(desc), base_features=np.stack(features), baseline_scores=np.stack(scores),
                        tie=pk.tie[ids], candidate_ids=ids, donors=A.donors(ids))
    return dict(outer=outer, split=split, name=name, path=int(rec["path"]), group=int(rec["group"]), fold=int(rec["fold"]), draw=int(rec["draw"]), candidates=len(ids), hidden=int(rec["den"]),
                nodes=len(x), edges=len(b["src"]), all_paths=int(cover[0]), kept_paths=int(cover[1]), all_weight=float(cover[2]), kept_weight=float(cover[3]), reference_checks=checks, labels=y)


def listing_gate(n_queries: int = 12) -> dict:
    """Before preparing anything: the fast listing equals P28's listing, and the two heaviest paths per cell are the
    ones evidence_graph.retain_paths keeps."""
    compared = paths_seen = cells = 0
    for index in np.linspace(0, len(_CTX["sets"][(0, "hard")]) - 1, n_queries).astype(int):
        rec = _CTX["sets"][(0, "hard")][index]
        clues = np.asarray(_CTX["rules"][(int(rec["u"]), int(rec["draw"]))]["context"])
        m, _ = S.strict_membership(rec["u"], (0,))
        mp = (m > 0).T.tocsr()
        ctx = SimpleNamespace(q={"clues": clues}, m=m, mp=mp, dm=np.asarray(mp.sum(1)).ravel().astype(float), ds=np.asarray(mp.sum(0)).ravel().astype(float))
        tables = clue_tables(clues, mp)
        for cand in rec["pool"][np.flatnonzero(rec["visible"])][::9]:
            ci, ti, wt, recs = fast_paths(ctx, tables, int(cand))
            ci0, ti0, wt0, recs0, _ = B.paths(ctx, int(cand))
            key = lambda c, t, w, r: sorted(zip(c.tolist(), t.tolist(), map(tuple, r.tolist()), w.tolist()))  # noqa: E731
            assert key(ci, ti, wt, recs) == key(ci0, ti0, wt0, recs0), "fast listing differs from P28's listing"
            theirs = retain_paths(as_paths(clues, ci, ti, wt, recs), CAP)
            mine = as_paths(clues, *(v[retain(ci, ti, wt, recs)] for v in (ci, ti, wt, recs)))
            by_cell = lambda ps: {c: sorted(p["weight"] for p in ps if (p["source"], p["type"]) == c) for c in {(p["source"], p["type"]) for p in ps}}  # noqa: E731
            a, b = by_cell(theirs), by_cell(mine)
            assert a.keys() == b.keys() and all(len(a[c]) == len(b[c]) and a[c][-HEAVIEST:] == b[c][-HEAVIEST:] for c in a), "heaviest paths differ from retain_paths"
            compared, paths_seen, cells = compared + 1, paths_seen + len(wt), cells + len(a)
    return dict(candidates_compared=compared, paths_compared=paths_seen, cells_compared=cells, fast_listing_equals_p28=True, two_heaviest_equal_retain_paths=True)


if __name__ == "__main__":
    start = time.monotonic()
    ARGS.out.mkdir(parents=True, exist_ok=True)
    if (ARGS.out / "manifest.json").exists():
        raise SystemExit("Use a new cache directory; an existing prepared cache is not overwritten.")
    torch.set_num_threads(1)
    A.load_all()
    frozen = torch.load(HERE.parent / "P28" / "results" / "frozen_system.pt", map_location="cpu", weights_only=False)
    reference = pd.read_csv(HERE.parent / "P27a" / "results" / "scores.csv.gz")
    sets, models = {}, {}
    for o in range(5):
        sets[(o, "train")] = [r for r in A.training_records(o) if int(r["draw"]) in TRAIN_DRAWS]
        sets[(o, "hard")], sets[(o, "clean")] = A._REC[(o,)], A._CLEAN[o]
        for seed in B.SEEDS:
            f = frozen[(o, seed)]["evidence"]
            model = A.EvidenceRanker(6, len(A.TYPES))
            model.load_state_dict(f["state"])
            models[(o, seed)] = (model.eval(), f)
        (ARGS.out / f"fold{o}").mkdir(exist_ok=True)
    _CTX.update(sets=sets, models=models, out=ARGS.out, train=set(map(int, pk.train)), rules={(int(q["u"]), int(q["draw"])): q for q in B.p24.load_rules()},
                reference=reference[reference.arm == "evidence_by_clue"].set_index(["input", "seed", "path", "draw"]).hits)
    gate = listing_gate()
    print("listing gate", gate, flush=True)
    jobs = [(o, split, i) for o in range(5) for split in ("train", "hard", "clean") for i in range(len(sets[(o, split)]) if not ARGS.limit else min(ARGS.limit, len(sets[(o, split)])))]
    rows = []
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, row in enumerate(ex.map(prepare_one, jobs, chunksize=8)):
            rows.append(row)
            if (i + 1) % 1000 == 0:
                print("queries", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    for o in range(5):
        np.savez_compressed(ARGS.out / f"fold{o}" / "labels.npz", **{r["name"]: r["labels"] for r in rows if r["outer"] == o})
    table = pd.DataFrame([{k: v for k, v in r.items() if k != "labels"} for r in rows])
    table.to_csv(ARGS.out / "queries.csv", index=False)
    for o in range(5):  # no overlap group may be on both sides of an outer fold
        t = table[table.outer == o]
        assert not set(t[t.split == "train"].group) & set(t[t.split != "train"].group)
    sha = lambda name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()  # noqa: E731
    manifest = dict(policy=S.POLICY, complete=not ARGS.limit, train_draws=list(TRAIN_DRAWS), cap=CAP, seeds=list(B.SEEDS), queries=len(table), by_split=table.groupby("split").size().to_dict(),
                    reference_hit_checks=int(table.reference_checks.sum()), listing_gate=gate, mean_candidates=float(table.candidates.mean()), mean_nodes=float(table.nodes.mean()), mean_directed_edges=float(table.edges.mean()),
                    paths_per_query_listed=float(table.all_paths.mean()), paths_per_query_kept=float(table.kept_paths.mean()), share_of_path_weight_kept=float(table.kept_weight.sum() / table.all_weight.sum()),
                    protocol_sha256=sha("EXPERIMENT_PLAN.md"), amendment_sha256=sha("AMENDMENT_1.md"), code_sha256={n: sha(n) for n in ("evidence_graph.py", "models.py", "prepare_stage1.py")},
                    frozen_sha256=hashlib.sha256((HERE.parent / "P28" / "results" / "frozen_system.pt").read_bytes()).hexdigest(), seconds=round(time.monotonic() - start),
                    note="Graphs and descriptors only. No model was fitted and no accuracy of a new arm was computed. Labels are in labels.npz, apart from the graph files.")
    (ARGS.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
