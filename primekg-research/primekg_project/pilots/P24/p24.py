"""P24: three diagnostics on TRAINING pathways. See EXPERIMENT_PLAN.md and protocol.json.

Commands (run in this order, or `all`):
  selftest  the new row builder must reproduce cached P18 rows exactly
  rules     fixed-rule ranks and candidate lists for every condition; input plausibility
  rows      query graphs for the four-input and five-input conditions (frozen MOTIF layers only)
  fit       cross-fitted MOTIF models, standard and input-count-varied
  score     every condition scored by models fitted without the pathway's fold
  encoders  cross-fitted P23 encoders ranking all proteins for held-out queries
  analyze   error budget, input diagnostic, retrieval screen and the declared decisions

Usage: python p24.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
import argparse
import hashlib
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, default=P.parents[2] / "motif_stage3")
_parser.add_argument("command", choices=["selftest", "rules", "rows", "fit", "score", "encoders", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()

# Reuse the P23 code unchanged. It reads its own command line on import, so give it one.
_argv, sys.argv = sys.argv, ["p23.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P23"))
import p23  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from scipy import sparse  # noqa: E402

n, c, pk, interval = p23.n, p23.c, p23.pk, p23.interval
CONF = json.loads((P / "protocol.json").read_text())
WORK = BASE / "p24_cache"
ROWS = WORK / "rows"
OUT = P / "results"
SEEDS = CONF["folds"]["seeds"]
DRAWS = [20, 21, 22, 23]
PLAUSIBILITY_DRAWS = (20, 21)
N = len(pk.cand)
TRAIN = np.array(sorted(int(u) for u in pk.train))
CONDITIONS = ["four_plus_x", "four_fixed", "five_fixed", "four_rebuilt", "five_rebuilt"]
assert not set(pk.ids[TRAIN]) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))


def fold_of_pathway():
    groups = pk.groups[TRAIN]
    order = sorted(np.unique(groups), key=lambda g: hashlib.sha256(f"P24-fold:{int(g)}".encode()).hexdigest())
    fold_of_group = {int(g): i % 5 for i, g in enumerate(order)}
    return {int(u): fold_of_group[int(g)] for u, g in zip(TRAIN, groups)}


FOLD = fold_of_pathway()
QUERIES = [(int(u), d) for u in TRAIN for d in DRAWS]


def row_file(condition, u, draw):
    return ROWS / f"{condition}_{int(pk.ids[u])}_{draw}.pt"


def load_condition_row(condition, u, draw):
    if condition == "four_plus_x":
        return p23.load_row("train", u, draw, "hard")
    return torch.load(row_file(condition, u, draw), map_location="cpu", weights_only=False)


# ----------------------------------------------------------------------------
# rules: fixed-rule ranks, lists for each condition, input plausibility
# ----------------------------------------------------------------------------
def rule_ranks(clues, m):
    base = n.old.fixed_scores(clues, m, "hard")
    allowed = np.setdiff1d(np.arange(N), clues)
    vr, wr = c.rank(base["vote"], allowed), c.rank(base["walk"], allowed)
    rv = np.full(N, N, dtype=np.int32)
    rw = rv.copy()
    rv[vr] = np.arange(len(vr))
    rw[wr] = np.arange(len(wr))
    assert np.array_equal(base["pool"], np.union1d(vr[:64], wr[:64]))
    return rv, rw, base["vote"], base["pool"], allowed


def rrf_of(rv, rw):
    return 1 / (61 + rv) + 1 / (61 + rw)


def _rules_one(query):
    u, draw = query
    context, replaced, excluded, truth = c.episode(pk, u, "hard", draw)
    true5, _, _ = pk.sample(u, draw)
    order = np.random.default_rng([763, int(pk.ids[u]), draw]).permutation(5)
    clean = true5[order]
    assert np.array_equal(np.delete(clean, replaced), np.delete(context, replaced))
    x, e = int(context[replaced]), int(clean[replaced])
    assert x not in set(truth) and e in set(truth) and set(excluded) == set(clean) | {x}
    m, allowed_rows = c.masked_membership(u, "train")
    hidden = np.setdiff1d(truth, excluded)
    four = np.delete(context, replaced)

    rv, rw, vote, pool_hard, _ = rule_ranks(context, m)
    rv4, rw4, _, pool_four, allowed4 = rule_ranks(four, m)
    rv5, rw5, _, pool_five, _ = rule_ranks(clean, m)
    pool_four = pool_four[pool_four != x]
    pool_five_fixed = pool_hard[pool_hard != e]
    rrf, rrf4, rrf5 = rrf_of(rv, rw), rrf_of(rv4, rw4), rrf_of(rv5, rw5)

    # Input plausibility: rank of each supplied protein under the fused rule computed from the other four.
    plausibility = np.full(5, np.nan)
    plausibility[replaced] = int(np.flatnonzero(c.rank(rrf4, allowed4) == x)[0])
    if draw in PLAUSIBILITY_DRAWS:
        for position in range(5):
            if position == replaced:
                continue
            others = np.delete(context, position)
            a, b, _, _, allowed = rule_ranks(others, m)
            plausibility[position] = int(np.flatnonzero(c.rank(rrf_of(a, b), allowed) == context[position])[0])

    return dict(
        u=u, draw=draw, path=int(pk.ids[u]), group=int(pk.groups[u]), context=context, clean=clean, replaced=int(replaced), x=x, e=e,
        excluded=excluded, truth=truth, hidden=hidden, masked_rows=int((~allowed_rows).sum()),
        pool_hard=pool_hard, pool_four=pool_four, pool_five=pool_five, pool_five_fixed=pool_five_fixed,
        rv=rv.astype(np.int16), rw=rw.astype(np.int16),
        rules={"four_plus_x": rrf[pool_hard], "four_fixed": rrf4[pool_hard], "five_fixed": rrf5[pool_five_fixed],
               "four_rebuilt": rrf4[pool_four], "five_rebuilt": rrf5[pool_five]},
        vote_hidden=vote[hidden], other_pathways_hidden=np.asarray(m[:, hidden].sum(0)).ravel().astype(np.int32),
        plausibility=plausibility)


def rules():
    WORK.mkdir(parents=True, exist_ok=True)
    start, out = time.monotonic(), []
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, r in enumerate(ex.map(_rules_one, QUERIES, chunksize=8)):
            out.append(r)
            if (i + 1) % 500 == 0:
                print("rules", i + 1, "of", len(QUERIES), round(time.monotonic() - start, 1), "s", flush=True)
    torch.save(out, WORK / "rules.pt")
    print("rules complete", len(out), round(time.monotonic() - start, 1), "s", flush=True)


def load_rules():
    return torch.load(WORK / "rules.pt", weights_only=False)


# ----------------------------------------------------------------------------
# rows: query graphs for the new conditions
# ----------------------------------------------------------------------------
def local_graph(proteins, support, m, isolate=()):
    """motif_core.local_graph, with every edge of the proteins at positions `isolate` removed."""
    isolate = np.asarray(list(isolate), dtype=int)
    count = len(proteins)

    def drop(matrix, rows=True, cols=False):
        keep = np.ones(matrix.nnz, dtype=bool)
        if rows:
            keep &= ~np.isin(matrix.row, isolate)
        if cols:
            keep &= ~np.isin(matrix.col, isolate)
        return sparse.coo_matrix((matrix.data[keep], (matrix.row[keep], matrix.col[keep])), shape=matrix.shape)

    go = drop(pk.G[proteins].tocoo(), rows=True)
    terms, gidx = np.unique(go.col, return_inverse=True)
    bg = drop(m[:, proteins].tocoo(), rows=False, cols=True)
    cats, pidx = np.unique(bg.row, return_inverse=True)
    ppi = drop(pk.P[proteins][:, proteins].tocoo(), rows=True, cols=True)
    triples = np.concatenate([
        np.stack([count + 1 + len(terms) + pidx, 1 + bg.col, np.zeros(bg.nnz, int)], 1),
        np.stack([1 + ppi.row, 1 + ppi.col, np.ones(ppi.nnz, int)], 1),
        np.stack([1 + go.row, count + 1 + gidx, np.full(go.nnz, 2, int)], 1),
        np.array([[0, 1 + int(i), 0] for i in support])])
    edge = torch.as_tensor(triples, dtype=torch.long)
    idx = edge[:, :2].T.contiguous()
    obj = c.Data(edge_index=torch.cat([idx, idx.flip(0)], 1), edge_type=torch.cat([edge[:, 2], edge[:, 2] + 3]),
                 num_relations=6, num_nodes=count + 1 + len(terms) + len(cats), device=torch.device("cpu"))
    return c.tasks.build_relation_hypergraph(obj)


def build_row(model, q, condition, context, support, isolate, pool):
    proteins = np.r_[context, pool]
    assert len(np.unique(proteins)) == len(proteins)
    m, _ = c.masked_membership(q["u"], "train")
    graph = local_graph(proteins, support, m, isolate)
    view = c.prefix(model, graph)
    visible = ~np.isin(pool, q["excluded"])
    target = np.isin(pool, q["truth"]) & visible
    return dict(path=q["path"], group=q["group"], draw=q["draw"], condition=condition, clues=context, pool=pool,
                visible=visible, target=target, den=len(q["truth"]) - 5, views=[view], graph_nodes=graph.num_nodes)


def condition_spec(q, condition):
    genuine = [i for i in range(5) if i != q["replaced"]]
    return {
        "four_plus_x": (q["context"], list(range(5)), [], q["pool_hard"]),
        "four_fixed": (q["context"], genuine, [q["replaced"]], q["pool_hard"]),
        "five_fixed": (q["clean"], list(range(5)), [], q["pool_five_fixed"]),
        "four_rebuilt": (q["context"], genuine, [q["replaced"]], q["pool_four"]),
        "five_rebuilt": (q["clean"], list(range(5)), [], q["pool_five"]),
    }[condition]


_RULES = []


def _rows_one(index):
    q = _RULES[index]
    for condition in CONDITIONS[1:]:
        dest = row_file(condition, q["u"], q["draw"])
        if not dest.exists():
            torch.save(build_row(n._MODEL, q, condition, *condition_spec(q, condition)), dest)
    return index


def rows():
    ROWS.mkdir(parents=True, exist_ok=True)
    _RULES.extend(load_rules())
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2, initializer=n.init_worker) as ex:
        for i, _ in enumerate(ex.map(_rows_one, range(len(_RULES)), chunksize=8)):
            if (i + 1) % 500 == 0:
                print("rows", i + 1, "of", len(_RULES), round(time.monotonic() - start, 1), "s", flush=True)
    print("rows complete", round(time.monotonic() - start, 1), "s", flush=True)


def selftest():
    """The new builder with nothing removed must equal the cached P18 rows, hard and clean."""
    model = c.load_model()
    checked = 0
    for u, draw in QUERIES[:: len(QUERIES) // 6][:6]:
        q = _rules_one((u, draw))
        cached = p23.load_row("train", u, draw, "hard")
        mine = build_row(model, q, "four_plus_x", *condition_spec(q, "four_plus_x"))
        assert np.array_equal(cached["pool"], mine["pool"]) and np.array_equal(cached["target"], mine["target"])
        assert torch.equal(cached["views"][0]["h"], mine["views"][0]["h"]) and torch.equal(cached["views"][0]["rel"], mine["views"][0]["rel"])
        assert np.allclose(cached["rrf"], q["rules"]["four_plus_x"])
        standard, _, _, _ = n.prepare_row(model, "train", u, draw, "clean")
        mine = build_row(model, q, "five_rebuilt", *condition_spec(q, "five_rebuilt"))
        assert np.array_equal(standard["pool"], mine["pool"]) and torch.equal(standard["views"][0]["h"], mine["views"][0]["h"])
        four = build_row(model, q, "four_fixed", *condition_spec(q, "four_fixed"))
        assert not torch.equal(four["views"][0]["h"], cached["views"][0]["h"]) and np.array_equal(four["target"], cached["target"])
        checked += 1
    print("selftest passed on", checked, "queries: new builder equals cached hard and clean rows", flush=True)


# ----------------------------------------------------------------------------
# fit: cross-fitted MOTIF, P18 recipe
# ----------------------------------------------------------------------------
def uses_four(u, draw):
    return int(hashlib.sha256(f"P24-varied:{int(pk.ids[u])}:{draw}".encode()).hexdigest(), 16) % 2 == 0


def model_file(variant, fold, seed):
    return WORK / f"motif_{variant}_fold{fold}_seed{seed}.pt"


def _fit_one(job):
    variant, fold, seed = job
    torch.set_num_threads(1)
    train_paths = [int(u) for u in TRAIN if FOLD[int(u)] != fold]
    assert not {int(pk.groups[u]) for u in train_paths} & {int(pk.groups[u]) for u in TRAIN if FOLD[int(u)] == fold}
    net = n.NextRanker("partial", seed)
    params = [p for p in net.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=1e-4, weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    log, start = [], time.monotonic()
    for epoch, draw in enumerate(DRAWS, 1):
        rows_ = [load_condition_row("four_fixed" if variant == "varied" and uses_four(u, draw) else "four_plus_x", u, draw) for u in train_paths]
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
        log.append(dict(variant=variant, fold=fold, seed=seed, epoch=epoch, draw=draw, updates=len(losses), loss=float(np.mean(losses)), seconds=time.monotonic() - start))
        del rows_
    torch.save(net.state_dict(), model_file(variant, fold, seed))
    return log


def fit():
    WORK.mkdir(parents=True, exist_ok=True)
    jobs = [(v, f, s) for v in ("standard", "varied") for f in range(5) for s in SEEDS if not model_file(v, f, s).exists()]
    logs, start = [], time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for log in ex.map(_fit_one, jobs):
            logs += log
            print("fitted", log[-1]["variant"], "fold", log[-1]["fold"], "seed", log[-1]["seed"], "loss", round(log[-1]["loss"], 4), "elapsed", round(time.monotonic() - start), "s", flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(logs).to_csv(OUT / "motif_training.csv", index=False)


# ----------------------------------------------------------------------------
# score: every condition, models fitted without the pathway's fold
# ----------------------------------------------------------------------------
def _score_fold(fold):
    torch.set_num_threads(1)
    models = {}
    for variant in ("standard", "varied"):
        for seed in SEEDS:
            net = n.NextRanker("partial", seed)
            net.load_state_dict(torch.load(model_file(variant, fold, seed), map_location="cpu", weights_only=True), strict=True)
            models[(variant, seed)] = net.eval()
    records, members, top20 = [], [], []
    with torch.no_grad():
        for u, draw in QUERIES:
            if FOLD[u] != fold:
                continue
            for condition in CONDITIONS:
                row = load_condition_row(condition, u, draw)
                eligible = np.flatnonzero(row["visible"])
                for (variant, seed), net in models.items():
                    s = net(row).numpy()
                    hits, recall = c.evaluate_scores(row, s)
                    records.append(dict(fold=fold, path=row["path"], group=row["group"], draw=draw, condition=condition, model=variant, seed=seed, hits=hits, hidden=row["den"], recall=recall))
                    if condition == "four_plus_x" and variant == "standard":
                        order = eligible[np.lexsort((pk.tie[row["pool"][eligible]], -s[eligible]))]
                        position = {int(row["pool"][j]): r for r, j in enumerate(order)}
                        for j in np.flatnonzero(row["target"]):
                            members.append((row["path"], draw, seed, int(row["pool"][j]), position[int(row["pool"][j])]))
                        top20 += [(row["path"], draw, seed, r + 1, int(pk.cand[row["pool"][j]])) for r, j in enumerate(order[:20])]
    return records, members, top20


def score():
    OUT.mkdir(exist_ok=True)
    records, members, top20, start = [], [], [], time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for r, mlist, t in ex.map(_score_fold, range(5)):
            records += r
            members += mlist
            top20 += t
            print("scored a fold; rows so far", len(records), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(records).to_csv(OUT / "scores.csv", index=False)
    pd.DataFrame(members, columns=["path", "draw", "seed", "protein", "rank"]).to_csv(WORK / "member_ranks.csv", index=False)
    pd.DataFrame(top20, columns=["path", "draw", "seed", "rank", "protein_id"]).to_csv(OUT / "oof_top20_lists.csv.gz", index=False, compression="gzip")


# ----------------------------------------------------------------------------
# encoders: cross-fitted P23 encoders ranking all proteins
# ----------------------------------------------------------------------------
_CTX = {}


def _encoder_one(job):
    arm, fold = job
    torch.set_num_threads(1)
    spec = _CTX["frozen"]["arms"][arm]
    train_paths = np.array([int(u) for u in TRAIN if FOLD[int(u)] != fold])
    held = [q for q in _CTX["rules"] if FOLD[q["u"]] == fold]
    out = {}

    def snap_fn(passes, snap):
        if passes != spec["passes"]:
            return
        for q in held:
            p = snap["pred"](snap["zc"][torch.as_tensor(q["context"], dtype=torch.long)].mean(0, keepdim=True))
            s = F.cosine_similarity(p, snap["zs"], dim=-1).numpy()
            allowed = np.setdiff1d(np.arange(N), q["context"])
            rank = np.full(N, N, dtype=np.int32)
            rank[c.rank(s, allowed)] = np.arange(len(allowed))
            out[(q["u"], q["draw"])] = rank.astype(np.int16)
    log, _ = p23.train_encoder(arm, spec["config"], 11, train_paths, _CTX["bank"], _CTX["graphs"], snap_fn, stop_at=spec["passes"])
    return arm, fold, out, log[-1]["main_loss"]


def encoders():
    _CTX.update(frozen=json.loads((P.parent / "P23" / "results" / "frozen_configuration.json").read_text()),
                rules=load_rules(), bank=torch.load(p23.WORK / "bank.pt", weights_only=False), graphs=p23.graph_tensors())
    assert set(_CTX["bank"]) == set(int(u) for u in TRAIN)
    ranks, start = {"latent": {}, "supervised": {}}, time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for arm, fold, out, loss in ex.map(_encoder_one, [(a, f) for a in ("latent", "supervised") for f in range(5)]):
            ranks[arm].update(out)
            print("encoder", arm, "fold", fold, "final loss", round(loss, 4), "elapsed", round(time.monotonic() - start), "s", flush=True)
    torch.save(ranks, WORK / "encoder_ranks.pt")


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def macro(frame, value="recall"):
    """Average within pathway (draws, seeds), keep the overlap group for resampling."""
    return frame.groupby(["path", "group"], as_index=False)[value].mean()


def estimate(frame, value="recall"):
    g = macro(frame, value)
    return interval(g[value], g["group"])


def contrast(left, right, value="recall"):
    a, b = macro(left, value).set_index(["path", "group"])[value], macro(right, value).set_index(["path", "group"])[value]
    d = (a - b).dropna()
    return interval(d, d.index.get_level_values("group"))


def top20_recall(score_rank, eligible, q):
    """Recall@20 of a ranking (smaller rank is better) over the eligible proteins, excluded proteins never scored."""
    ok = eligible.copy()
    ok[q["excluded"]] = False
    ids = np.flatnonzero(ok)
    chosen = ids[np.lexsort((pk.tie[ids], score_rank[ids]))][:20]
    return np.isin(chosen, q["hidden"]).sum() / len(q["hidden"])


def analyze():
    rules_ = load_rules()
    scores = pd.read_csv(OUT / "scores.csv")
    members = pd.read_csv(WORK / "member_ranks.csv")
    enc = torch.load(WORK / "encoder_ranks.pt", weights_only=False)
    assert scores.path.nunique() == 746 and len(rules_) == 2984 and not set(scores.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test]))
    result = {}

    # ---------------- D1: error budget ----------------
    per_query = []
    for q in rules_:
        den = len(q["hidden"])
        on = np.isin(q["hidden"], q["pool_hard"])
        per_query.append(dict(path=q["path"], group=q["group"], draw=q["draw"], den=den, cap=min(20, den) / den,
                              ceiling=min(20, int(on.sum())) / den, coverage=on.mean(), list_size=len(q["pool_hard"])))
    pq = pd.DataFrame(per_query)
    base = scores[(scores.condition == "four_plus_x") & (scores.model == "standard")]
    budget = dict(metric_cap=estimate(pq, "cap"), list_ceiling=estimate(pq, "ceiling"), coverage=estimate(pq, "coverage"), achieved=estimate(base),
                  mean_list_size=float(pq.list_size.mean()))
    by_seed = base.groupby(["seed", "path"]).recall.mean().groupby("seed").mean()
    by_fold = base.groupby(["fold", "path"]).recall.mean().groupby("fold").mean()
    budget["achieved_by_seed"] = {int(k): float(v) for k, v in by_seed.items()}
    budget["achieved_by_fold"] = {int(k): float(v) for k, v in by_fold.items()}
    budget["fold_sizes"] = {int(k): int(v) for k, v in base.groupby("fold").path.nunique().items()}
    result["d1_budget"] = budget

    # Member-level status, averaged over the three seeds.
    rank_of = {(r.path, r.draw, r.seed, r.protein): r.rank for r in members.itertuples()}
    status = []
    for q in rules_:
        den = len(q["hidden"])
        band = "5-10" if den <= 10 else "11-20" if den <= 20 else "21-40" if den <= 40 else "41-95"
        on = np.isin(q["hidden"], q["pool_hard"])
        best = np.minimum(q["rv"][q["hidden"]].astype(int), q["rw"][q["hidden"]].astype(int))
        for j, protein in enumerate(q["hidden"]):
            ranks = [rank_of[(q["path"], q["draw"], s, int(protein))] for s in SEEDS] if on[j] else []
            status.append(dict(path=q["path"], draw=q["draw"], band=band, den=den, on_list=bool(on[j]),
                               recovered=float(np.mean([r < 20 for r in ranks])) if on[j] else 0.0,
                               motif_rank=float(np.mean(ranks)) + 1 if on[j] else np.nan, best_rule_rank=int(best[j]) + 1,
                               vote_support=bool(q["vote_hidden"][j] > 0), other_pathways=int(q["other_pathways_hidden"][j]),
                               degree=int(pk.degree[protein]), functions=int(pk.gn[protein])))
    st = pd.DataFrame(status)
    st["off_list"] = (~st.on_list).astype(float)
    st["ranked_below_20"] = st.on_list.astype(float) - st.recovered
    shares = st.groupby("band")[["off_list", "ranked_below_20", "recovered"]].mean()
    shares.loc["all"] = st[["off_list", "ranked_below_20", "recovered"]].mean()
    shares["occurrences"] = st.groupby("band").size().reindex(shares.index).fillna(len(st)).astype(int)
    shares.loc[["5-10", "11-20", "21-40", "41-95", "all"]].to_csv(OUT / "d1_member_status_by_size.csv")
    st["class"] = np.where(~st.on_list, "off list", np.where(st.recovered >= 0.5, "recovered", "ranked below 20"))
    profile = st.groupby("class").agg(occurrences=("den", "size"), vote_support=("vote_support", "mean"),
                                      in_another_training_pathway=("other_pathways", lambda v: float((v > 0).mean())),
                                      median_other_pathways=("other_pathways", "median"), median_interaction_degree=("degree", "median"),
                                      no_interactions=("degree", lambda v: float((v == 0).mean())), no_function_annotation=("functions", lambda v: float((v == 0).mean())),
                                      median_best_rule_rank=("best_rule_rank", "median"))
    profile.to_csv(OUT / "d1_evidence_profile.csv")
    off = st[~st.on_list]
    result["d1_off_list_best_rule_rank"] = {k: float(v) for k, v in pd.cut(off.best_rule_rank, [64, 128, 256, 1024, N + 1], labels=["65-128", "129-256", "257-1024", "beyond 1024"]).value_counts(normalize=True).sort_index().items()}
    below = st[st.on_list & (st.recovered < 0.5)]
    result["d1_ranked_below_20_motif_rank"] = {k: float(v) for k, v in pd.cut(below.motif_rank, [20, 40, 64, 1000], labels=["21-40", "41-64", "65 or lower"]).value_counts(normalize=True).sort_index().items()}
    small = st[st.den <= 20]
    result["d1_small_pathways"] = {k: float(small[k].mean()) for k in ("off_list", "ranked_below_20", "recovered")}

    # ---------------- D2: input diagnostic ----------------
    rule_rows = []
    for q in rules_:
        for condition in CONDITIONS:
            pool = {"four_plus_x": q["pool_hard"], "four_fixed": q["pool_hard"], "five_fixed": q["pool_five_fixed"], "four_rebuilt": q["pool_four"], "five_rebuilt": q["pool_five"]}[condition]
            visible = ~np.isin(pool, q["excluded"])
            target = np.isin(pool, q["truth"]) & visible
            den = len(q["truth"]) - 5
            eligible = np.flatnonzero(visible)
            order = eligible[np.lexsort((pk.tie[pool[eligible]], -q["rules"][condition][eligible]))][:20]
            rule_rows.append(dict(path=q["path"], group=q["group"], draw=q["draw"], condition=condition, model="rules", seed=0,
                                  recall=target[order].sum() / den, coverage=target.sum() / den, ceiling=min(20, int(target.sum())) / den, list_size=len(pool)))
    rr = pd.DataFrame(rule_rows)
    allm = pd.concat([scores[["path", "group", "draw", "condition", "model", "seed", "recall"]], rr[["path", "group", "draw", "condition", "model", "seed", "recall"]]])
    d2_levels, d2_contrasts = [], []
    for model in ("varied", "standard", "rules"):
        for condition in CONDITIONS:
            d2_levels.append(dict(model=model, condition=condition, **estimate(allm[(allm.model == model) & (allm.condition == condition)])))
        for mode, four, five in (("fixed_list", "four_fixed", "five_fixed"), ("rebuilt_list", "four_rebuilt", "five_rebuilt")):
            pick = lambda cnd: allm[(allm.model == model) & (allm.condition == cnd)]  # noqa: E731
            d2_contrasts.append(dict(model=model, mode=mode, quantity="H: four minus four_plus_x", **contrast(pick(four), pick("four_plus_x"))))
            d2_contrasts.append(dict(model=model, mode=mode, quantity="B: five minus four", **contrast(pick(five), pick(four))))
            d2_contrasts.append(dict(model=model, mode=mode, quantity="five minus four_plus_x", **contrast(pick(five), pick("four_plus_x"))))
    pd.DataFrame(d2_levels).rename(columns={"difference": "recall"}).to_csv(OUT / "d2_recall_by_condition.csv", index=False)
    d2c = pd.DataFrame(d2_contrasts)
    d2c.to_csv(OUT / "d2_contrasts.csv", index=False)
    lists = rr[rr.condition.isin(["four_plus_x", "four_rebuilt", "five_rebuilt"])]
    pd.DataFrame([dict(condition=cnd, coverage=estimate(g, "coverage")["difference"], ceiling=estimate(g, "ceiling")["difference"], mean_list_size=float(g.list_size.mean()))
                  for cnd, g in lists.groupby("condition")]).to_csv(OUT / "d2_list_by_condition.csv", index=False)
    aucs, worst, x_ranks, genuine_ranks = [], [], [], []
    for q in rules_:
        if q["draw"] not in PLAUSIBILITY_DRAWS:
            continue
        r = q["plausibility"]
        xr, gr = r[q["replaced"]], np.delete(r, q["replaced"])
        aucs.append(dict(path=q["path"], group=q["group"], auc=float(np.mean((xr > gr) + 0.5 * (xr == gr))), x_is_worst=float(xr > gr.max())))
        x_ranks.append(xr)
        genuine_ranks.extend(gr)
    au = pd.DataFrame(aucs)
    result["d2_plausibility"] = dict(queries=len(au), auc=estimate(au, "auc"), x_ranked_worst_of_five=estimate(au, "x_is_worst"),
                                     median_rank_of_x=float(np.median(x_ranks)) + 1, median_rank_of_genuine_input=float(np.median(genuine_ranks)) + 1,
                                     genuine_inputs_in_top_64=float(np.mean(np.array(genuine_ranks) < 64)), x_in_top_64=float(np.mean(np.array(x_ranks) < 64)))

    def d2(model, mode, quantity):
        return d2c[(d2c.model == model) & (d2c["mode"] == mode) & d2c.quantity.str.startswith(quantity)].iloc[0]
    h, b = d2("varied", "fixed_list", "H"), d2("varied", "fixed_list", "B")
    auc = result["d2_plausibility"]["auc"]["difference"]
    share = float(b.difference / (b.difference + h.difference)) if (b.difference + h.difference) > 0 else float("nan")
    result["d2_decision"] = dict(H=dict(difference=float(h.difference), low=float(h.low), high=float(h.high)), B=dict(difference=float(b.difference), low=float(b.low), high=float(b.high)),
                                 plausibility_auc=float(auc), H_at_least_one_point_with_interval_above_zero=bool(h.difference >= 0.01 and h.low > 0),
                                 auc_at_least_0_75=bool(auc >= 0.75), bad_input_handling_proceeds=bool(h.difference >= 0.01 and h.low > 0 and auc >= 0.75),
                                 share_of_gap_from_restoring_E=share, effort_moves_to_fewer_inputs_and_complementary_evidence=bool(share >= 2 / 3))

    # ---------------- D3a: retrieval screen ----------------
    pool_rows, cover_rows = [], []
    sizes = {k: [] for k in range(30, 65)}
    for q in rules_:
        re_ = enc["latent"][(q["u"], q["draw"])].astype(int)
        for k in sizes:
            sizes[k].append(int(((q["rv"] < k) | (q["rw"] < k) | (re_ < k)).sum()))
    current_size = float(np.mean([len(q["pool_hard"]) for q in rules_]))
    k_star = max(k for k, v in sizes.items() if np.mean(v) <= current_size)
    for q in rules_:
        rv, rw = q["rv"].astype(int), q["rw"].astype(int)
        re_l, re_s = enc["latent"][(q["u"], q["draw"])].astype(int), enc["supervised"][(q["u"], q["draw"])].astype(int)
        allowed = rv < N
        fused3 = -(1 / (61 + rv) + 1 / (61 + rw) + 1 / (61 + re_l))
        for label, eligible in (("64", (rv < 64) | (rw < 64)), ("128", (rv < 128) | (rw < 128)), ("256", (rv < 256) | (rw < 256)), ("all", allowed)):
            for scorer, ranking in (("latent encoder", re_l), ("supervised encoder", re_s), ("vote + walk + latent fusion", fused3), ("vote + walk fusion", -(1 / (61 + rv) + 1 / (61 + rw)))):
                pool_rows.append(dict(path=q["path"], group=q["group"], draw=q["draw"], eligible=label, scorer=scorer, recall=top20_recall(ranking, eligible & allowed, q)))
        hidden, den = q["hidden"], len(q["hidden"])
        novote = q["vote_hidden"] == 0
        for label, member in (("current: 64 vote + 64 walk", (rv < 64) | (rw < 64)), (f"matched: {k_star} each of vote, walk, latent", (rv < k_star) | (rw < k_star) | (re_l < k_star)),
                              ("larger: current plus 64 latent", (rv < 64) | (rw < 64) | (re_l < 64)), ("larger: 128 vote + 128 walk", (rv < 128) | (rw < 128))):
            got = member[hidden]
            cover_rows.append(dict(path=q["path"], group=q["group"], draw=q["draw"], policy=label, list_size=int(member.sum()), coverage=got.mean(), ceiling=min(20, int(got.sum())) / den,
                                   no_vote_members=int(novote.sum()), no_vote_covered=int(got[novote].sum())))
    pr, cr = pd.DataFrame(pool_rows), pd.DataFrame(cover_rows)
    pool_table = [dict(scorer=s, eligible=e, **estimate(g)) for (s, e), g in pr.groupby(["scorer", "eligible"])]
    pd.DataFrame(pool_table).rename(columns={"difference": "recall"}).to_csv(OUT / "d3a_answer_pool.csv", index=False)
    cover_table = []
    for policy, g in cr.groupby("policy"):
        cover_table.append(dict(policy=policy, mean_list_size=float(g.list_size.mean()), coverage=estimate(g, "coverage")["difference"], ceiling=estimate(g, "ceiling")["difference"],
                                no_vote_coverage=float(g.no_vote_covered.sum() / g.no_vote_members.sum())))
    pd.DataFrame(cover_table).to_csv(OUT / "d3a_third_list.csv", index=False)
    cur = cr[cr.policy.str.startswith("current")]
    mat = cr[cr.policy.str.startswith("matched")]
    ceiling_gain, coverage_gain = contrast(mat, cur, "ceiling"), contrast(mat, cur, "coverage")
    pool_gain = {}
    for scorer, g in pr.groupby("scorer"):
        pool_gain[scorer] = contrast(g[g.eligible == "128"], g[g.eligible == "64"])
    best_scorer = max(pool_gain, key=lambda s: estimate(pr[(pr.scorer == s) & (pr.eligible == "64")])["difference"])
    a = bool(ceiling_gain["difference"] >= 0.01 and ceiling_gain["low"] > 0)
    bflag = bool(pool_gain[best_scorer]["difference"] >= 0.01 and pool_gain[best_scorer]["low"] > 0)
    result["d3a_decision"] = dict(matched_k=int(k_star), current_mean_list_size=current_size, matched_mean_list_size=float(np.mean(sizes[k_star])),
                                  matched_third_list_ceiling_gain=ceiling_gain, matched_third_list_coverage_gain=coverage_gain,
                                  pool_64_to_128_recall_gain_by_scorer=pool_gain, best_global_scorer_at_64=best_scorer,
                                  criterion_a_ceiling_gain=a, criterion_b_pool_gain=bflag, controlled_expansion_proceeds=bool(a or bflag))
    result["note"] = "Training pathways only, scored out of fold. No development or reserved pathway was read."
    (OUT / "decision.json").write_text(json.dumps(result, indent=2, default=float))
    print(json.dumps(result, indent=2, default=float))


if __name__ == "__main__":
    steps = {"selftest": selftest, "rules": rules, "rows": rows, "fit": fit, "score": score, "encoders": encoders, "analyze": analyze}
    for name in (["selftest", "rules", "rows", "fit", "score", "encoders", "analyze"] if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
