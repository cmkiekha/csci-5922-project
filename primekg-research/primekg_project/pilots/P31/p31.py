"""P31: can the final scorer be adapted to a wider candidate list?

System A: frozen P27a on today's rule list (committed rows). System B: the same frozen scorer on a 256-candidate rule
list. System C: the scorer refitted on 256-candidate lists with P27a's fitting function. The graph network's weights
are never changed; its representations are recomputed for each list. See EXPERIMENT_PLAN.md.

Commands, in this order:
  gate        software gates on a sample
  diagnostic  no training: P30's saved scores with all 256 competing, and with only today's proteins competing
  build       rebuild every query on the 256-candidate list (nested strict folds, all four clue draws)
  fit         refit the scorer per outer fold and seed; score the held-out fold with B and C
  analyze     declared contrasts and the decision table
Usage: python p31.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["gate", "diagnostic", "build", "fit", "analyze"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p27a.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P27a"))
import p27a as A  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

S, pk, c, n, p24, p25, p26 = A.S, A.pk, A.c, A.n, A.p24, A.p25, A.p26
WORK, OUT = BASE / "p31_cache", P / "results"
SEEDS, FOLD, N, WIDE, DRAWS, TOP = list(S.SEEDS), S.FOLD, len(pk.cand), 256, (20, 21, 22, 23), 20
RULES = {(int(q["u"]), int(q["draw"])): q for q in p24.load_rules()}
TRAIN = [int(u) for u in pk.train]
FROZEN = torch.load(P.parent / "P28" / "results" / "frozen_system.pt", map_location="cpu", weights_only=False)
_CTX: dict = {}


def _init() -> None:
    torch.set_num_threads(1)
    _CTX.update(motif=c.load_model(), nets={}, frozen={})


def net(held: tuple[int, ...], seed: int) -> torch.nn.Module:
    if (held, seed) not in _CTX["nets"]:
        model = p26.make_net("motif", seed)
        model.load_state_dict(torch.load(S.model_file("motif", held, seed), map_location="cpu", weights_only=True), strict=True)
        _CTX["nets"][(held, seed)] = model.eval()
    return _CTX["nets"][(held, seed)]


def frozen_score(o: int, seed: int, x: np.ndarray, table: np.ndarray) -> np.ndarray:
    if (o, seed) not in _CTX["frozen"]:
        f = FROZEN[(o, seed)]["evidence"]
        model = A.EvidenceRanker(6, len(A.TYPES))
        model.load_state_dict(f["state"])
        _CTX["frozen"][(o, seed)] = (model.eval(), f)
    model, f = _CTX["frozen"][(o, seed)]
    with torch.no_grad():
        return model(torch.tensor((x - f["mu"]) / f["sd"], dtype=torch.float32), torch.tensor((table - f["emu"]) / f["esd"], dtype=torch.float32)).numpy()


def wide_list(base: dict, clues: np.ndarray, excluded: np.ndarray) -> np.ndarray:
    """The 256 best eligible proteins under today's rule written as a ranking (better of the two rule positions)."""
    eligible, allowed = np.setdiff1d(np.arange(N), excluded), np.setdiff1d(np.arange(N), clues)
    rv, rw = np.full(N, N), np.full(N, N)
    rv[c.rank(base["vote"], allowed)] = np.arange(len(allowed))
    rw[c.rank(base["walk"], allowed)] = np.arange(len(allowed))
    return np.sort(eligible[np.argsort(np.minimum(rv, rw)[eligible].astype(np.int64) * (2 * N) + rv[eligible], kind="stable")][:WIDE])


def build(job: tuple[int, int, int, str, bool]) -> dict:
    """One query rebuilt around a candidate list. `o` is the outer fold; a training query also loses its own fold."""
    o, u, draw, kind, wide = job
    j = int(FOLD[u])
    held = (o,) if j == o else tuple(sorted((j, o)))
    q = RULES[(u, draw)]
    clues = np.asarray(q["clean"] if kind == "clean" else q["context"])
    m, _ = S.strict_membership(u, held)
    base = n.old.fixed_scores(clues, m, "hard")
    pool = wide_list(base, clues, q["excluded"]) if wide else base["pool"]
    visible = ~np.isin(pool, q["excluded"])
    vis = np.flatnonzero(visible)
    view = c.prefix(_CTX["motif"], p24.local_graph(np.r_[clues, pool], list(range(5)), m))
    with torch.no_grad():
        motif = np.stack([net(held, seed)(dict(pool=pool, views=[view])).numpy() for seed in SEEDS]).astype(np.float32)
    rec = dict(pool=pool, visible=visible, target=np.isin(pool, q["truth"]) & visible, den=len(q["truth"]) - 5, vote=base["vote"][pool].astype(np.float32), walk=base["walk"][pool].astype(np.float32), motif=motif)
    feats = [S.features(rec, A.BASE_SOURCES, False, k) for k in range(3)]
    return dict(o=o, u=u, path=int(pk.ids[u]), group=int(pk.groups[u]), draw=draw, kind=kind, train=j != o, ids=pool[vis].astype(np.int32), y=feats[0][1], tie=feats[0][2], den=rec["den"],
                x=np.stack([f[0] for f in feats]), table=A.scale(A.evidence(clues, pool[vis], m).astype(np.float32).astype(np.float64)))


def gate() -> None:
    OUT.mkdir(exist_ok=True)
    _init()
    old = pd.read_csv(P.parent / "P27a" / "results" / "scores.csv.gz")
    old = old[old.arm == "evidence_by_clue"].set_index(["input", "seed", "path", "draw"]).hits
    p30 = {(i["u"], i["draw"]): np.sort(i["lists"][("rule", -1)][:WIDE]) for i in torch.load(BASE / "p30_cache" / "lists.pt", weights_only=False)}
    start, checked, wrong, same_list, lists = time.monotonic(), 0, 0, 0, 0
    for u in TRAIN[::62]:
        o = int(FOLD[u])
        for draw in DRAWS:
            for kind in ("hard", "clean"):
                r = build((o, u, draw, kind, False))
                for k, seed in enumerate(SEEDS):
                    hits = p25.recall20(frozen_score(o, seed, r["x"][k], r["table"]), r["tie"], r["y"], r["den"])[0]
                    wrong += int(hits != old.loc[(kind, seed, r["path"], draw)])
                    checked += 1
            same_list += int(np.array_equal(build((o, u, draw, "hard", True))["ids"], p30[(u, draw)]))
            lists += 1
    loaded = sum(1 for held in S.HELD for seed in SEEDS if net(tuple(held), seed) is not None)
    out = dict(original_list_hit_counts_checked=checked, mismatches_against_committed_p27a=wrong, wide_lists_checked=lists, wide_lists_equal_to_p30=same_list, network_checkpoints_loaded=loaded,
               seconds=round(time.monotonic() - start))
    out["passed"] = bool(wrong == 0 and same_list == lists and loaded == 45)
    (OUT / "gate.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    if not out["passed"]:
        raise SystemExit("P31 gate FAILED. Nothing is measured until it passes.")


def boot(v: pd.Series) -> dict:
    g = v.index.get_level_values("group").to_numpy()
    ids, inv = np.unique(g, return_inverse=True)
    sums, counts = np.bincount(inv, weights=v.to_numpy(dtype=float)), np.bincount(inv)
    pick = np.random.default_rng(3131).integers(0, len(ids), size=(5000, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return dict(estimate=float(v.mean()), low=float(np.quantile(means, 0.025)), high=float(np.quantile(means, 0.975)), pathways=len(v))


def diagnostic() -> None:
    """P30's saved scores (clue draw 20, hard). Nothing is recomputed: the 256-candidate scores are ranked once with all
    256 competing and once with only today's proteins competing."""
    scores = np.load(P.parent / "P30" / "results" / "stage_c_scores.npz")
    infos = {int(pk.ids[i["u"]]): i for i in torch.load(BASE / "p30_cache" / "lists.pt", weights_only=False) if i["draw"] == 20}
    rows = []
    for path, i in infos.items():
        hidden, group = i["hidden"], int(pk.groups[i["u"]])
        for seed in SEEDS:
            pool, s = scores[f"{path}|rule_256|{seed}"]
            pool = pool.astype(int)
            order = pool[np.lexsort((pk.tie[pool], -s))]
            today_pool, today_s = scores[f"{path}|today|{seed}"]
            today_pool = today_pool.astype(int)
            hits = lambda ranked: int(np.isin(ranked[:TOP], hidden).sum()) / len(hidden)  # noqa: E731
            rows.append(dict(path=path, group=group, seed=seed, today=hits(today_pool[np.lexsort((pk.tie[today_pool], -today_s))]), wide_all=hits(order), wide_restricted=hits(order[np.isin(order, today_pool)]),
                             todays_proteins_on_wide_list=float(np.isin(today_pool, pool).mean())))
    t = pd.DataFrame(rows).groupby(["path", "group"]).mean()
    out = dict(recall_today=float(t.today.mean()), recall_wide_scores_only_todays_proteins_compete=float(t.wide_restricted.mean()), recall_wide_scores_all_256_compete=float(t.wide_all.mean()),
               share_of_todays_proteins_on_the_wide_list=float(t.todays_proteins_on_wide_list.mean()),
               changed_context_and_scaling=boot(t.wide_restricted - t.today), more_proteins_competing_under_identical_scores=boot(t.wide_all - t.wide_restricted), total=boot(t.wide_all - t.today),
               note="Descriptive. Clue draw 20, hard input, three seeds, 746 pathways. Decides nothing.")
    (OUT / "diagnostic.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def build_all() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2, initializer=_init) as ex:
        for o in range(5):
            jobs = [(o, u, d, "hard", True) for u in TRAIN for d in DRAWS] + [(o, u, d, "clean", True) for u in TRAIN if FOLD[u] == o for d in DRAWS]
            rows = list(ex.map(build, jobs, chunksize=8))
            assert not {r["group"] for r in rows if r["train"]} & {r["group"] for r in rows if not r["train"]}
            torch.save(rows, WORK / f"rows_fold{o}.pt")
            print("fold", o, len(rows), "rows", round(time.monotonic() - start), "s", flush=True)


def _fit(job: tuple[int, int]) -> list[dict]:
    o, k = job
    torch.set_num_threads(1)
    _CTX.setdefault("frozen", {})
    rows, seed, start = torch.load(WORK / f"rows_fold{o}.pt", weights_only=False), SEEDS[k], time.monotonic()
    train = [r for r in rows if r["train"]]
    refit = A.fit_evidence([r["x"][k] for r in train], [r["table"] for r in train], [r["y"] for r in train], seed)
    out, saved = [], {}
    for r in rows:
        if r["train"]:
            continue
        for system, s in (("B", frozen_score(o, seed, r["x"][k], r["table"])), ("C", refit(r["x"][k], r["table"]))):
            hits = int(p25.recall20(s, r["tie"], r["y"], r["den"])[0])
            saved[f"{system}|{r['kind']}|{r['path']}|{r['draw']}"] = s.astype(np.float32)
            out.append(dict(system=system, input=r["kind"], fold=o, seed=seed, path=r["path"], group=r["group"], draw=r["draw"], hits=hits, hidden=r["den"], on_list=int(r["y"].sum()), recall=hits / r["den"]))
        if k == 0:
            saved[f"labels|{r['kind']}|{r['path']}|{r['draw']}"] = np.stack([r["ids"].astype(np.int64), r["y"].astype(np.int64)])
    np.savez_compressed(OUT / "scores" / f"fold{o}_seed{seed}.npz", **saved)
    print("fitted fold", o, "seed", seed, len(train), "training queries", round(time.monotonic() - start), "s", flush=True)
    return out


def fit() -> None:
    (OUT / "scores").mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as ex:
        rows = [r for part in ex.map(_fit, [(o, k) for k in range(3) for o in range(5)]) for r in part]
    pd.DataFrame(rows).to_csv(OUT / "query_scores.csv.gz", index=False)


def analyze() -> None:
    d = pd.read_csv(OUT / "query_scores.csv.gz")
    assert not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))
    old = pd.read_csv(P.parent / "P27a" / "results" / "scores.csv.gz")
    a = old[old.arm == "evidence_by_clue"][["input", "seed", "path", "draw", "hits"]].merge(d[d.system == "B"][["input", "seed", "path", "draw", "group", "fold", "hidden"]], on=["input", "seed", "path", "draw"])
    assert len(a) == (d.system == "B").sum()
    d = pd.concat([d, a.assign(system="A", recall=a.hits / a.hidden)], ignore_index=True)
    value = lambda t: t.groupby(["path", "group"]).recall.mean()  # noqa: E731  (mean over clue draws and seeds)
    pick = lambda system, kind: d[(d.system == system) & (d.input == kind)]  # noqa: E731
    summary = [dict(system=s, input=kind, recall=float(value(pick(s, kind)).mean()), hits=int(pick(s, kind).hits.sum()), hidden_members_on_list=float((pick(s, kind).on_list / pick(s, kind).hidden).groupby(pick(s, kind).path).mean().mean()) if s != "A" else float("nan"))
               for kind in ("hard", "clean") for s in "ABC"]
    contrasts = []
    for kind in ("hard", "clean"):
        for left, right in (("C", "B"), ("B", "A"), ("C", "A")):
            by_seed = {f"seed_{s}": float((value(pick(left, kind)[pick(left, kind).seed == s]) - value(pick(right, kind)[pick(right, kind).seed == s])).mean()) for s in SEEDS}
            contrasts.append(dict(input=kind, left=left, right=right, **boot(value(pick(left, kind)) - value(pick(right, kind))), **by_seed))
    pd.DataFrame(summary).to_csv(OUT / "summary.csv", index=False)
    con = pd.DataFrame(contrasts)
    con.to_csv(OUT / "contrasts.csv", index=False)
    get = lambda kind, left, right: con[(con.input == kind) & (con.left == left) & (con.right == right)].iloc[0]  # noqa: E731
    c_beats_b, b_beats_a = bool(get("hard", "C", "B").low > 0), bool(get("hard", "B", "A").low > 0)
    c_clean, b_clean = bool(get("clean", "C", "A").low > -0.005), bool(get("clean", "B", "A").low > -0.005)
    if c_beats_b and c_clean:
        verdict = "adaptation helps: carry C forward (256-candidate rule list with the refitted scorer)"
    elif b_beats_a and b_clean:
        verdict = "keep the wider list with the original frozen scorer (B); the extra training is not shown to add anything"
    else:
        verdict = "keep the original reference (A); the wider-list benefit does not hold across four clue draws or fails the clean safeguard"
    result = dict(primary=dict(contrast="C minus B, hard input, Recall@20", estimate=float(get("hard", "C", "B").estimate), low=float(get("hard", "C", "B").low), high=float(get("hard", "C", "B").high), passed=c_beats_b),
                  b_beats_a_on_hard=b_beats_a, clean_safeguard=dict(B=b_clean, C=c_clean), verdict=verdict,
                  note="Training pathways, strict evidence policy, four clue draws, three seeds. Network weights unchanged. Development and reserved pathways were not read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    show = pd.DataFrame(summary)
    show[["recall", "hidden_members_on_list"]] = (100 * show[["recall", "hidden_members_on_list"]]).round(2)
    print(show.to_string(index=False))
    view = con.copy()
    for col in ("estimate", "low", "high", "seed_11", "seed_17", "seed_31"):
        view[col] = (100 * view[col]).round(2)
    print(view.to_string(index=False))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    dict(gate=gate, diagnostic=diagnostic, build=build_all, fit=fit, analyze=analyze)[ARGS.command]()
