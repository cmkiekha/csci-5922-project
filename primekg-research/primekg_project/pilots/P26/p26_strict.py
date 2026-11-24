"""P26 amendment 1: the P26 comparisons repeated under the strict evidence policy.

Training pathways only, nested group folds. See AMENDMENT_1_PLAN.md and protocol_amendment1.json.

Strict evidence policy. A model that holds out a set of folds H is built from a background in which every
membership record of every training pathway in H has been deleted, the way development and reserved pathways
are already treated. The deletion is applied once, to the membership matrix, before candidate retrieval, both
rule scores, the query graph, the frozen network layers, fine-tuning and scoring. Proteins, protein
interactions and function annotations are untouched. The query's own overlap group is deleted as before.

Commands (in this order, or `all`):
  selftest     software checks on training pathways: the evidence policy, and agreement with the released
               forward pass in scores, rankings and gradients, including graphs whose final node has connections
  equivalence  with the deletion switched off, the new pipeline must reproduce the committed P26 hits for fold 0
  run          for each of the 15 held-out sets: rebuild rows, fine-tune both backbones, score the held-out queries
  combine      nested combiner arms: fitted on inner held-out scores, evaluated on the outer fold
  analyze      the declared primary contrast and decision, the P26 secondary contrasts, strict against lenient

Usage: python p26_strict.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import copy
import json
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["selftest", "equivalence", "run", "combine", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p26.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P))
import p26  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

p25, p24, p23, n, c, pk, interval, tasks = p26.p25, p26.p24, p26.p23, p26.n, p26.c, p26.pk, p26.interval, p26.tasks
WORK, OUT, LENIENT = BASE / "p26_cache" / "strict", P / "results_strict", P / "results"
SEEDS, FOLD, TRAIN, QUERIES, DRAWS, HELD, BACKBONES, ARMS = p26.SEEDS, p26.FOLD, p26.TRAIN, p26.QUERIES, p26.DRAWS, p26.HELD, p26.BACKBONES, p26.ARMS
POLICY = "strict-v1"
IN_FOLD = np.array([[FOLD[int(v)] == f for v in pk.train] for f in range(5)])  # one row per fold, columns follow pk.mem_train


def tag(held):
    return "-".join(map(str, held))


# ----------------------------------------------------------------------------
# the evidence policy
# ----------------------------------------------------------------------------
def strict_membership(u, held):
    """Membership records the system may see for a query on pathway u when the folds in `held` are held out.
    Deleted: the query's own overlap group (as always) and every pathway in a held-out fold. Nothing else."""
    keep = (pk.groups[pk.train] != pk.groups[u]) & ~IN_FOLD[list(held)].any(0)
    m = pk.mem_train.multiply(keep[:, None]).tocsr()
    m.eliminate_zeros()
    assert m[~keep].nnz == 0
    return m, keep


_CTX = {}


def _init():
    torch.set_num_threads(1)
    _CTX.update(rules=p24.load_rules(), motif=c.load_model(), ultra=p26.load_ultra())


def build_row(q, held):
    """Everything downstream of the membership matrix is recomputed from the reduced matrix: the candidate list,
    both rule scores, the query graph and the frozen layers of both networks."""
    m, keep = strict_membership(q["u"], held)
    base = n.old.fixed_scores(q["context"], m, "hard")
    pool = base["pool"]
    graph = tasks.build_relation_graph(p24.local_graph(np.r_[q["context"], pool], list(range(5)), m))
    visible = ~np.isin(pool, q["excluded"])
    target = np.isin(pool, q["truth"]) & visible
    ultra = p26.ultra_prefix(_CTX["ultra"], graph)
    return dict(u=q["u"], path=q["path"], group=q["group"], draw=q["draw"], fold=FOLD[q["u"]], held=tag(held), policy=POLICY,
                pool=pool, visible=visible, target=target, den=len(q["truth"]) - 5,
                vote=base["vote"][pool].astype(np.float32), walk=base["walk"][pool].astype(np.float32),
                views=[c.prefix(_CTX["motif"], graph)], ultra=dict(h=ultra["h"], rel=ultra["rel"]),
                deleted_rows=int((~keep).sum()), graph_nodes=int(graph.num_nodes))


def rows_key(held):
    """Cache name: the policy and the held-out folds are both part of it."""
    return f"rows_{POLICY}_held{tag(held)}"


def row_file(key, path, draw):
    return WORK / key / f"{path}_{draw}.pt"


def _build_one(job):
    key, held, index = job
    q = _CTX["rules"][index]
    file = row_file(key, q["path"], q["draw"])
    if not file.exists():
        tmp = file.with_suffix(".tmp")
        torch.save(build_row(q, held), tmp)
        tmp.rename(file)
    return index


def build_rows(key, held):
    (WORK / key).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2, initializer=_init) as ex:
        list(ex.map(_build_one, [(key, held, i) for i in range(len(QUERIES))], chunksize=8))


def load_row(backbone, key, u, draw):
    row = torch.load(row_file(key, int(pk.ids[u]), draw), map_location="cpu", weights_only=False)
    if backbone == "ultra":
        v = row["ultra"]
        boundary = torch.zeros_like(v["h"])
        boundary[0] = v["rel"][0, 0]
        row = dict(row, views=[dict(h=v["h"], rel=v["rel"], boundary=boundary, adj=row["views"][0]["adj"])])
    return row


# ----------------------------------------------------------------------------
# fit and score: the P18 recipe, exactly as in p26._fit_one
# ----------------------------------------------------------------------------
def model_file(backbone, held, seed):
    return WORK / "models" / f"{backbone}_{POLICY}_held{tag(held)}_seed{seed}.pt"


def _fit_score(job):
    backbone, held, seed, key, save = job
    torch.set_num_threads(1)
    train_paths = [int(u) for u in TRAIN if FOLD[int(u)] not in held]
    held_paths = [int(u) for u in TRAIN if FOLD[int(u)] in held]
    assert not {int(pk.groups[u]) for u in train_paths} & {int(pk.groups[u]) for u in held_paths}
    net = p26.make_net(backbone, seed)
    params = [p for p in net.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=1e-4, weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    start, last = time.monotonic(), None
    for draw in DRAWS:
        rows_ = [load_row(backbone, key, u, draw) for u in train_paths]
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
    if save:
        torch.save(net.state_dict(), model_file(backbone, held, seed))
    net.eval()
    scores = {}
    with torch.no_grad():
        for u in held_paths:
            for draw in DRAWS:
                scores[(u, draw)] = net(load_row(backbone, key, u, draw)).numpy().astype(np.float32)
    log = dict(backbone=backbone, held=tag(held), seed=seed, final_loss=last, training_pathways=len(train_paths), seconds=time.monotonic() - start)
    return log, scores


def records_file(held):
    return WORK / f"records_{POLICY}_held{tag(held)}.pt"


def run():
    (WORK / "models").mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    gate = json.loads((OUT / "pipeline_equivalence.json").read_text())
    assert gate["passed"], "The pipeline equivalence gate has not passed."
    start = time.monotonic()
    for held in HELD:
        if records_file(held).exists():
            continue
        key = rows_key(held)
        build_rows(key, held)
        built = time.monotonic()
        jobs = [(b, held, s, key, True) for b in BACKBONES for s in SEEDS]
        with ProcessPoolExecutor(max_workers=2) as ex:
            results = list(ex.map(_fit_score, jobs))
        scored = {(job[0], job[2]): r[1] for job, r in zip(jobs, results)}
        records, every = [], []
        for u, draw in QUERIES:
            row = torch.load(row_file(key, int(pk.ids[u]), draw), map_location="cpu", weights_only=False)
            every.append(dict(path=row["path"], draw=draw, fold=row["fold"], scored=FOLD[u] in held, list_size=int(row["visible"].sum()),
                              members_on_list=int(row["target"].sum()), hidden=int(row["den"]), deleted_rows=row["deleted_rows"]))
            if FOLD[u] not in held:
                continue
            rec = {k: row[k] for k in ("u", "path", "group", "draw", "fold", "held", "policy", "pool", "visible", "target", "den", "vote", "walk", "deleted_rows", "graph_nodes")}
            for b in BACKBONES:
                rec[b] = np.stack([scored[(b, s)][(u, draw)] for s in SEEDS])
            records.append(rec)
        tmp = records_file(held).with_suffix(".tmp")
        torch.save(dict(records=records, logs=[r[0] for r in results], rows=every), tmp)
        tmp.rename(records_file(held))
        shutil.rmtree(WORK / key)  # the rows are large; everything needed later is in the records file
        print("held", tag(held), "| rows", round(built - start), "s | fitted and scored", len(records), "queries | elapsed", round(time.monotonic() - start), "s", flush=True)
        start = time.monotonic()
    logs = [log for held in HELD for log in torch.load(records_file(held), weights_only=False)["logs"]]
    pd.DataFrame(logs).to_csv(OUT / "backbone_training.csv", index=False)


# ----------------------------------------------------------------------------
# combine: nested. The combiner for outer fold o learns from fold j scored with folds {j, o} both held out and
# both deleted from the background; it is evaluated on fold o scored with fold o held out and deleted.
# ----------------------------------------------------------------------------
_REC = {}


def features(rec, sources, desc, k):
    vis = np.flatnonzero(rec["visible"])
    cand = rec["pool"][vis]
    tie = pk.tie[cand]
    cols = []
    for s in sources:
        v = rec[s] if s in ("vote", "walk") else rec[s][k]
        cols += [p25.zscore(v[vis]), p25.rank_fraction(v[vis], tie)]
    if desc:
        cols += [np.log1p(pk.degree[cand]), np.log1p(pk.gn[cand]), np.full(len(vis), float(len(vis)))]
    return np.column_stack(cols), rec["target"][vis], tie


def _combine_one(job):
    arm, o, k = job
    torch.set_num_threads(1)
    sources, desc, method = ARMS[arm]
    xs, ys, spans, a = [], [], [], 0
    for j in range(5):
        if j == o:
            continue
        for rec in _REC[tuple(sorted((j, o)))]:
            if rec["fold"] != j:
                continue
            x, y, _ = features(rec, sources, desc, k)
            xs.append(x)
            ys.append(y)
            spans.append((a, a + len(y)))
            a += len(y)
    xtr, ytr = np.vstack(xs), np.concatenate(ys)
    predict = p25.fit_pairwise(xtr, ytr, spans, 16, 0.003, SEEDS[k])[0] if method == "mlp" else p26.fit_linear(xtr, ytr, spans, method, SEEDS[k])
    out = []
    for rec in _REC[(o,)]:
        assert rec["fold"] == o
        x, y, tie = features(rec, sources, desc, k)
        hits, recall = p25.recall20(predict(x), tie, y, rec["den"])
        out.append(dict(arm=arm, seed=SEEDS[k], fold=o, path=rec["path"], group=rec["group"], draw=rec["draw"], hits=hits, hidden=rec["den"], recall=recall))
    return out


def combine():
    OUT.mkdir(exist_ok=True)
    rows = []
    for held in HELD:
        saved = torch.load(records_file(held), weights_only=False)
        _REC[held] = saved["records"]
        rows += [dict(held=tag(held), **r) for r in saved["rows"]]
    pd.DataFrame(rows).to_csv(OUT / "rows_built.csv.gz", index=False)
    records, coverage, start = [], [], time.monotonic()
    for o in range(5):
        for rec in _REC[(o,)]:  # the networks alone, no combiner
            vis = np.flatnonzero(rec["visible"])
            tie, y = pk.tie[rec["pool"][vis]], rec["target"][vis]
            for backbone in BACKBONES:
                for k, seed in enumerate(SEEDS):
                    hits, recall = p25.recall20(rec[backbone][k][vis], tie, y, rec["den"])
                    records.append(dict(arm=backbone + "_alone", seed=seed, fold=o, path=rec["path"], group=rec["group"], draw=rec["draw"], hits=hits, hidden=rec["den"], recall=recall))
            old = p24.load_condition_row("four_plus_x", rec["u"], rec["draw"])
            coverage.append(dict(path=rec["path"], group=rec["group"], draw=rec["draw"], fold=o, hidden=int(rec["den"]),
                                 on_list_strict=int(y.sum()), on_list_lenient=int(old["target"].sum()), list_size_strict=len(vis), list_size_lenient=int(old["visible"].sum()),
                                 same_list=bool(np.array_equal(rec["pool"], old["pool"])), deleted_rows=rec["deleted_rows"]))
    pd.DataFrame(coverage).to_csv(OUT / "coverage.csv", index=False)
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
PAIRS = [("motif_rules", "rules_only", "PRIMARY: what MOTIF adds to learned rules"),
         ("motif_rules", "motif_alone", "what the rules add to MOTIF"),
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


def analyze():
    d = pd.read_csv(OUT / "scores.csv.gz")
    assert d.path.nunique() == 746 and not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test])) and not d.duplicated(["arm", "seed", "path", "draw"]).any()
    old = pd.read_csv(LENIENT / "scores.csv.gz")
    estimate, contrast, macro = p24.estimate, p24.contrast, p24.macro
    S, L = (lambda a: d[d.arm == a]), (lambda a: old[old.arm == a])  # noqa: E731
    arms = ["motif_alone", "ultra_alone", *ARMS]
    summary = pd.DataFrame([dict(arm=a, recall=estimate(S(a))["difference"], hits=int(S(a).hits.sum()), recall_lenient=estimate(L(a))["difference"]) for a in arms])
    summary.to_csv(OUT / "summary.csv", index=False)
    con = pd.DataFrame([dict(left=a, right=b, question=q_, **contrast(S(a), S(b)), lenient_difference=contrast(L(a), L(b))["difference"]) for a, b, q_ in PAIRS])
    con.to_csv(OUT / "contrasts.csv", index=False)

    # strict against lenient: each arm, and the change in each key contrast (a difference of paired differences)
    def gap(frame, a, b):
        pick = lambda x: macro(frame[frame.arm == x]).set_index(["path", "group"]).recall  # noqa: E731
        return pick(a) - pick(b)

    policy = [dict(quantity=a, kind="arm", **contrast(S(a), L(a))) for a in arms]
    for a, b, q_ in PAIRS[:8]:
        change = (gap(d, a, b) - gap(old, a, b)).dropna()
        policy.append(dict(quantity=f"{a} minus {b}", kind="change in contrast", **interval(change, change.index.get_level_values("group"))))
    cov = pd.read_csv(OUT / "coverage.csv")
    cov["coverage_strict"], cov["coverage_lenient"] = cov.on_list_strict / cov.hidden, cov.on_list_lenient / cov.hidden
    cov["ceiling_strict"], cov["ceiling_lenient"] = cov.on_list_strict.clip(upper=20) / cov.hidden, cov.on_list_lenient.clip(upper=20) / cov.hidden
    per = cov.groupby(["path", "group"])[["coverage_strict", "coverage_lenient", "ceiling_strict", "ceiling_lenient"]].mean()
    groups = per.index.get_level_values("group")
    for name in ("coverage", "ceiling"):
        policy.append(dict(quantity=f"candidate-list {name}", kind="list", **interval(per[f"{name}_strict"] - per[f"{name}_lenient"], groups)))
    pd.DataFrame(policy).to_csv(OUT / "policy_comparison.csv", index=False)

    prim = con.iloc[0]
    by_seed = {int(s): float(S("motif_rules")[S("motif_rules").seed == s].groupby("path").recall.mean().mean() - S("rules_only")[S("rules_only").seed == s].groupby("path").recall.mean().mean()) for s in SEEDS}
    verdict = "the graph network adds value" if prim.difference >= 0.01 and prim.low > 0 else ("equivalent within half a point" if prim.low > -0.005 and prim.high < 0.005 else "unresolved")
    rows = pd.read_csv(OUT / "rows_built.csv.gz")
    result = dict(policy=POLICY,
                  primary=dict(contrast="MOTIF plus rules minus learned rules alone, strict evidence policy", difference=float(prim.difference), low=float(prim.low), high=float(prim.high), by_seed=by_seed,
                               rule="Unchanged from P26. Difference: at least 1.0 point with the 95% interval above zero. Equivalence: the whole interval within 0.5 points. Otherwise unresolved.", verdict=verdict,
                               lenient=dict(difference=float(prim.lenient_difference))),
                  change_in_primary_strict_minus_lenient={k: float(v) for k, v in pd.DataFrame(policy).set_index("quantity").loc["motif_rules minus rules_only", ["difference", "low", "high"]].items()},
                  candidate_list=dict(coverage_strict=float(per.coverage_strict.mean()), coverage_lenient=float(per.coverage_lenient.mean()), ceiling_strict=float(per.ceiling_strict.mean()),
                                      ceiling_lenient=float(per.ceiling_lenient.mean()), outer_queries_with_identical_list=int(cov.same_list.sum()), outer_queries=int(len(cov))),
                  rows_built=dict(total=int(len(rows)), held_out_sets=int(rows.held.nunique()), mean_deleted_pathway_records_single_fold=float(rows[~rows.held.str.contains("-")].deleted_rows.mean()),
                                  mean_deleted_pathway_records_two_folds=float(rows[rows.held.str.contains("-")].deleted_rows.mean())),
                  note="Training pathways only, nested group folds, strict evidence policy. No development or reserved pathway was read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    pct = lambda t, cols: t.assign(**{c_: t[c_] * 100 for c_ in cols}).round(2)  # noqa: E731
    print(pct(summary, ["recall", "recall_lenient"]).to_string(index=False))
    print(pct(con, ["difference", "low", "high", "lenient_difference"])[["left", "right", "difference", "low", "high", "lenient_difference"]].to_string(index=False))
    print(pct(pd.DataFrame(policy), ["difference", "low", "high"]).to_string(index=False))
    print(json.dumps(result, indent=2))


# ----------------------------------------------------------------------------
# selftest: evidence policy, and parity in scores, rankings and gradients
# ----------------------------------------------------------------------------
def edge_messages(edge_index, edge_type, h, relations):
    """Reference without sparse matrices: one message per edge, added to the node the edge points to."""
    out = torch.zeros_like(h)
    out.index_add_(0, edge_index[0], h[edge_index[1]] * relations[edge_type])
    return out


def reference_forward(model, graph, rel, npool):
    """Independent reference for the whole entity network, built from explicit per-edge messages."""
    query = rel[0, 0]
    boundary = torch.zeros(graph.num_nodes, 64)
    boundary[0] = query
    h, states = boundary, []
    for layer in model.entity_model.layers:
        update = boundary + edge_messages(graph.edge_index, graph.edge_type, h, layer.relation_projection(rel)[0])
        out = layer.linear(torch.cat([h, update], -1))
        if layer.layer_norm is not None:
            out = layer.layer_norm(out)
        if layer.activation is not None:
            out = layer.activation(out)
        h = h + out
        states.append(h)
    return model.entity_model.mlp(torch.cat([h[6:6 + npool], query.expand(npool, -1)], -1)).squeeze(-1), states


def our_forward(model, graph, rel, npool):
    """The project's implementation (sparse matrix products), all six layers."""
    query = rel[0, 0]
    boundary = torch.zeros(graph.num_nodes, 64)
    boundary[0] = query
    adj = c.relational_adjacencies(graph)
    h, states = boundary, []
    for layer in model.entity_model.layers:
        h = c.step(layer, h, boundary, rel, adj)
        states.append(h)
    return model.entity_model.mlp(torch.cat([h[6:6 + npool], query.expand(npool, -1)], -1)).squeeze(-1), states


def padded(graph):
    """One isolated node with a self-loop, appended after every real node. The released CPU routine drops the
    incoming messages of the final node (see CPU_IMPLEMENTATION_NOTE.md); with the padding that node is the dummy."""
    count = graph.num_nodes
    pad = copy.copy(graph)
    pad.edge_index = torch.cat([graph.edge_index, torch.tensor([[count], [count]])], 1)
    pad.edge_type = torch.cat([graph.edge_type, torch.tensor([0])])
    pad.num_nodes = count + 1
    return pad


def relations_of(name, model, graph):
    source = graph.relation_hypergraph if name == "motif" else graph.relation_graph
    return model.relation_model(source, torch.zeros(1, dtype=torch.long))


def batch_of(npool):
    return torch.stack([torch.zeros(npool, dtype=torch.long), torch.arange(6, 6 + npool), torch.zeros(npool, dtype=torch.long)], -1).unsqueeze(0)


def selftest():
    torch.set_num_threads(1)
    from motif.rspmm import generalized_rspmm
    _init()
    rules, motif, ultra = _CTX["rules"], _CTX["motif"], _CTX["ultra"]
    picks = [int(i) for i in np.random.default_rng(0).choice(len(rules), 40, replace=False)]
    out = dict(policy=POLICY)

    # 1. Evidence policy
    off = dict(queries=0, same_list=0, same_labels=0, same_rule_scores=0, same_motif_states=0, same_ultra_states=0)
    for i in picks:
        q = rules[i]
        new, cached = build_row(q, ()), p24.load_condition_row("four_plus_x", q["u"], q["draw"])
        saved = torch.load(p26.view_file(q["path"], q["draw"]), map_location="cpu", weights_only=True)
        off["queries"] += 1
        off["same_list"] += int(np.array_equal(new["pool"], cached["pool"]))
        off["same_labels"] += int(np.array_equal(new["visible"], cached["visible"]) and np.array_equal(new["target"], cached["target"]) and new["den"] == cached["den"])
        off["same_rule_scores"] += int(np.allclose(new["vote"], cached["vote"]) and np.allclose(new["walk"], cached["walk"]))
        off["same_motif_states"] += int(torch.equal(new["views"][0]["h"], cached["views"][0]["h"]))
        off["same_ultra_states"] += int(torch.equal(new["ultra"]["h"], saved["h"]))
    out["deletion_off_reproduces_cached_rows"] = off
    deleted = dict(checks=0, held_out_records_left=0, own_group_records_left=0, kept_records_changed=0, held_out_pathway_nodes_in_graph=0,
                   interaction_and_function_edges_changed=0, membership_edges_removed=0, lists_changed=0, mean_records_deleted=[])
    for held in [(0,), (1, 3), (2, 4)]:
        gone = IN_FOLD[list(held)].any(0)
        for i in picks:
            q = rules[i]
            m, keep = strict_membership(q["u"], held)
            lenient, _ = c.masked_membership(q["u"], "train")
            deleted["checks"] += 1
            deleted["held_out_records_left"] += int(m[gone].nnz)
            deleted["own_group_records_left"] += int(m[pk.groups[pk.train] == pk.groups[q["u"]]].nnz)
            deleted["kept_records_changed"] += int((m[keep] != pk.mem_train[keep]).nnz)
            deleted["mean_records_deleted"].append(int((~keep).sum()))
            pool = n.old.fixed_scores(q["context"], m, "hard")["pool"]
            deleted["lists_changed"] += int(not np.array_equal(pool, q["pool_hard"]))
            proteins = np.r_[q["context"], pool]
            deleted["held_out_pathway_nodes_in_graph"] += int(m[gone][:, proteins].nnz)
            g_new, g_old = p24.local_graph(proteins, list(range(5)), m), p24.local_graph(proteins, list(range(5)), lenient)
            for kind in (1, 2, 4, 5):  # interactions, functions and their reverses must be untouched
                deleted["interaction_and_function_edges_changed"] += int((g_new.edge_type == kind).sum() != (g_old.edge_type == kind).sum())
            deleted["membership_edges_removed"] += int((g_old.edge_type == 0).sum() - (g_new.edge_type == 0).sum())
    deleted["mean_records_deleted"] = float(np.mean(deleted["mean_records_deleted"]))
    out["deletion_on"] = deleted

    # 2. The released CPU routine on a four-node graph whose final node has a connection
    torch.manual_seed(0)
    ei, et, x, rel = torch.tensor([[0, 0, 1, 2, 3], [1, 2, 2, 0, 1]]), torch.tensor([0, 1, 0, 1, 0]), torch.randn(4, 3), torch.randn(6, 3)
    loop = torch.zeros(4, 3)
    for e in range(ei.shape[1]):  # plain Python loop over the five edges
        loop[ei[0, e]] += x[ei[1, e]] * rel[et[e]]
    ours = sum(torch.sparse.mm(a, x) * rel[r] for r, a in enumerate(c.relational_adjacencies(SimpleNamespace(edge_index=ei, edge_type=et, num_nodes=4))))
    kernel = generalized_rspmm(ei, et, torch.ones(5), rel, x, sum="add", mul="mul")
    ei5, et5, x5 = torch.cat([ei, torch.tensor([[4], [4]])], 1), torch.cat([et, torch.tensor([0])]), torch.cat([x, torch.zeros(1, 3)])
    kernel_padded = generalized_rspmm(ei5, et5, torch.ones(6), rel, x5, sum="add", mul="mul")[:4]
    rows_off = lambda a: torch.nonzero((a - loop).abs().max(1).values > 1e-5).flatten().tolist()  # noqa: E731
    out["four_node_graph"] = dict(final_node_has_connection=True, rows_where_project_code_differs_from_loop=rows_off(ours), rows_where_index_add_reference_differs_from_loop=rows_off(edge_messages(ei, et, x, rel)),
                                  rows_where_released_routine_differs_from_loop=rows_off(kernel), rows_where_padded_released_routine_differs_from_loop=rows_off(kernel_padded))

    # 3. Whole networks on real query graphs, full size and small
    def compare(graphs):
        res = {name: dict(graphs=0, final_node_connected=0, max_score_diff_vs_reference=0.0, max_layer_state_diff_vs_reference=0.0, max_score_diff_vs_padded_release=0.0,
                          same_top20_order_vs_reference=0, same_top20_order_vs_padded_release=0, same_full_ranking_vs_reference=0, same_full_ranking_vs_padded_release=0,
                          earliest_rank_where_full_rankings_differ=None, largest_score_gap_between_reordered_candidates=0.0, unpadded_release_differs=0) for name in BACKBONES}
        with torch.no_grad():
            for graph, npool, tie in graphs:
                order = lambda v: np.lexsort((tie, -v.numpy().astype(np.float64)))  # noqa: E731
                for name, model in (("motif", motif), ("ultra", ultra)):
                    rel_ = relations_of(name, model, graph)
                    mine, mine_states = our_forward(model, graph, rel_, npool)
                    ref, ref_states = reference_forward(model, graph, rel_, npool)
                    release, raw = model(padded(graph), batch_of(npool)).squeeze(0), model(graph, batch_of(npool)).squeeze(0)
                    r = res[name]
                    r["graphs"] += 1
                    r["final_node_connected"] += int((graph.edge_index[0] == graph.num_nodes - 1).any())
                    r["max_score_diff_vs_reference"] = max(r["max_score_diff_vs_reference"], float((mine - ref).abs().max()))
                    r["max_layer_state_diff_vs_reference"] = max(r["max_layer_state_diff_vs_reference"], max(float((a - b).abs().max()) for a, b in zip(mine_states, ref_states)))
                    r["max_score_diff_vs_padded_release"] = max(r["max_score_diff_vs_padded_release"], float((mine - release).abs().max()))
                    for label, other in (("reference", ref), ("padded_release", release)):
                        a, b = order(mine), order(other)
                        r["same_top20_order_vs_" + label] += int(np.array_equal(a[:20], b[:20]))
                        r["same_full_ranking_vs_" + label] += int(np.array_equal(a, b))
                        moved = np.flatnonzero(a != b)
                        if len(moved):  # where two orders disagree, how far apart are the scores of the candidates that swapped?
                            first = int(moved[0]) + 1
                            r["earliest_rank_where_full_rankings_differ"] = first if r["earliest_rank_where_full_rankings_differ"] is None else min(first, r["earliest_rank_where_full_rankings_differ"])
                            r["largest_score_gap_between_reordered_candidates"] = max(r["largest_score_gap_between_reordered_candidates"], float((mine[a[moved]] - mine[b[moved]]).abs().max()))
                    r["unpadded_release_differs"] += int(float((mine - raw).abs().max()) > 1e-3)
        return res

    full, small, grad_cases = [], [], []
    for i in picks:
        q = rules[i]
        m, _ = c.masked_membership(q["u"], "train")
        full.append((tasks.build_relation_graph(p24.local_graph(np.r_[q["context"], q["pool_hard"]], list(range(5)), m)), len(q["pool_hard"]), pk.tie[q["pool_hard"]]))
        few = q["pool_hard"][:8]
        small.append((tasks.build_relation_graph(p24.local_graph(np.r_[q["context"], few], list(range(5)), m)), len(few), pk.tie[few]))
        if len(grad_cases) < 10 and p23.load_row("train", q["u"], q["draw"], "hard")["target"].any():
            grad_cases.append((q, full[-1][0]))
    out["query_graphs_full_size"], out["query_graphs_small"] = compare(full), compare(small)
    out["small_graph_nodes"] = dict(smallest=int(min(g.num_nodes for g, _, _ in small)), largest=int(max(g.num_nodes for g, _, _ in small)))

    # 4. Gradients of the parameters that are trained: project code against the per-edge reference and the padded release
    grads = {name: dict(queries=0, trained_tensors=0, frozen_tensors_with_gradient=0, max_abs_gradient=0.0, max_diff_vs_reference=0.0, max_diff_vs_padded_release=0.0) for name in BACKBONES}
    for q, graph in grad_cases:
        row = p23.load_row("train", q["u"], q["draw"], "hard")
        npool = len(q["pool_hard"])
        for name in BACKBONES:
            net = p26.make_net(name, 11)
            trained = [p for p in net.parameters() if p.requires_grad]

            def gradient(scores):
                for p in net.parameters():
                    p.grad = None
                c.loss_fn(scores, row).backward()
                return [p.grad.clone() for p in trained]

            view = c.prefix(net.model, graph) if name == "motif" else p26.ultra_prefix(net.model, graph)
            g_mine = gradient(net.model.entity_model.mlp(c.suffix(net.model, view, npool)).squeeze(-1))
            frozen = sum(1 for p in net.parameters() if not p.requires_grad and p.grad is not None)
            g_ref = gradient(reference_forward(net.model, graph, relations_of(name, net.model, graph), npool)[0])
            g_rel = gradient(net.model(padded(graph), batch_of(npool)).squeeze(0))
            r = grads[name]
            r["queries"] += 1
            r["trained_tensors"] = len(trained)
            r["frozen_tensors_with_gradient"] += frozen
            r["max_abs_gradient"] = max(r["max_abs_gradient"], max(float(g.abs().max()) for g in g_mine))
            r["max_diff_vs_reference"] = max(r["max_diff_vs_reference"], max(float((a - b).abs().max()) for a, b in zip(g_mine, g_ref)))
            r["max_diff_vs_padded_release"] = max(r["max_diff_vs_padded_release"], max(float((a - b).abs().max()) for a, b in zip(g_mine, g_rel)))
    out["gradients_of_trained_parameters"] = grads

    tol = 1e-4
    good_policy = (all(off[k] == off["queries"] for k in off if k != "queries") and deleted["held_out_records_left"] == 0 and deleted["own_group_records_left"] == 0
                   and deleted["kept_records_changed"] == 0 and deleted["held_out_pathway_nodes_in_graph"] == 0 and deleted["interaction_and_function_edges_changed"] == 0)
    four = out["four_node_graph"]
    good_tiny = four["rows_where_project_code_differs_from_loop"] == [] and four["rows_where_index_add_reference_differs_from_loop"] == [] and four["rows_where_padded_released_routine_differs_from_loop"] == []
    good_nets = all(r["max_score_diff_vs_reference"] < tol and r["max_layer_state_diff_vs_reference"] < tol and r["max_score_diff_vs_padded_release"] < tol
                    and r["same_top20_order_vs_reference"] == r["graphs"] and r["same_top20_order_vs_padded_release"] == r["graphs"]
                    and r["largest_score_gap_between_reordered_candidates"] < tol
                    for part in (out["query_graphs_full_size"], out["query_graphs_small"]) for r in part.values())
    good_grads = all(r["frozen_tensors_with_gradient"] == 0 and r["max_diff_vs_reference"] < tol and r["max_diff_vs_padded_release"] < tol for r in grads.values())
    out["tolerance"] = tol
    out["criteria"] = ("Scores, layer states and gradients within the tolerance; the top 20 identical and in the same order; any difference in the full ranking "
                       "confined to candidates whose scores differ by less than the tolerance. The count of identical full rankings is reported, not gated: "
                       "two correct implementations that add the same numbers in a different order differ by rounding, which can reorder near-ties.")
    out["passed"] = bool(good_policy and good_tiny and good_nets and good_grads)
    out["passed_parts"] = dict(evidence_policy=bool(good_policy), four_node_graph=bool(good_tiny), networks=bool(good_nets), gradients=bool(good_grads))
    OUT.mkdir(exist_ok=True)
    (OUT / "selftest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("Amendment self-test FAILED. Per protocol, nothing is fitted until it passes.")


# ----------------------------------------------------------------------------
# equivalence: the new pipeline with the deletion switched off must reproduce the committed P26 result
# ----------------------------------------------------------------------------
def equivalence():
    """Rows are built by the new builder with nothing but the query's own group deleted, MOTIF is fitted with fold 0
    held out by the new fit-and-score code, and the hits are compared with results/scores.csv.gz. This replaces the
    old requirement that MOTIF alone equal P24: under the strict policy the answers may legitimately differ, so the
    software is checked with the policy off and the policy is checked separately in selftest."""
    OUT.mkdir(exist_ok=True)
    key, start = "rows_deletion_off", time.monotonic()
    build_rows(key, ())
    with ProcessPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(_fit_score, [("motif", (0,), s, key, False) for s in SEEDS]))
    old = pd.read_csv(LENIENT / "scores.csv.gz")
    old = old[(old.arm == "motif_alone") & (old.fold == 0)].set_index(["seed", "path", "draw"]).hits
    rows_, mismatches = 0, 0
    for (log, scores), seed in zip(results, SEEDS):
        for (u, draw), s in scores.items():
            row = load_row("motif", key, u, draw)
            rows_ += 1
            mismatches += int(c.evaluate_scores(row, s)[0] != old.loc[(seed, int(pk.ids[u]), draw)])
    out = dict(deletion="off", backbone="motif", held_out_fold=0, seeds=SEEDS, rows_compared=rows_, hit_mismatches=mismatches,
               final_losses=[r[0]["final_loss"] for r in results], passed=bool(rows_ == len(old) and mismatches == 0), seconds=round(time.monotonic() - start))
    (OUT / "pipeline_equivalence.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    shutil.rmtree(WORK / key)
    if not out["passed"]:
        raise SystemExit("Pipeline equivalence FAILED. Per protocol, nothing further runs until it passes.")


if __name__ == "__main__":
    steps = {"selftest": selftest, "equivalence": equivalence, "run": run, "combine": combine, "analyze": analyze}
    for name in (list(steps) if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
