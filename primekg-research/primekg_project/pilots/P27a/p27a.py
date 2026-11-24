"""P27a: does path evidence, kept separate for each supplied protein, add to the network-plus-rules system?

Training pathways only, nested group folds, strict evidence policy (strict-v1). The graph networks are frozen:
the scores and checkpoints saved by P26 amendment 1 are used as they are. See EXPERIMENT_PLAN.md and protocol.json.

Commands (in this order, or `all`):
  selftest   path counts against brute-force enumeration of simple paths; scrambling; invariance; sizes; timing
  clean      clean-input queries (five genuine clues) for the outer folds, scored by the saved strict MOTIF models
  evidence   path-evidence tables for every saved hard-input record, from the reduced membership records only
  baseline   refit the two comparators; they must reproduce the committed strict hits on every row
  fit        the three evidence arms, with the same nesting as the comparators
  analyze    declared primary screen, mechanism contrasts, clean-input safeguard, decision

Usage: python p27a.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["selftest", "clean", "evidence", "baseline", "fit", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p26_strict.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P26"))
import p26_strict as S  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from scipy import sparse  # noqa: E402
from torch import nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402

p26, p25, p24, n, c, pk, interval = S.p26, S.p25, S.p24, S.n, S.c, S.pk, S.interval
WORK, OUT, STRICT = BASE / "p27a_cache", P / "results", P.parent / "P26" / "results_strict"
SEEDS, FOLD, HELD, tag = S.SEEDS, S.FOLD, S.HELD, S.tag
DAMPING = 0.5
TYPES = ["P", "PP", "F", "M", "PF", "FP", "PM", "MP"]
BASE_SOURCES = ("motif", "vote", "walk")
EVIDENCE_ARMS = ("evidence_by_clue", "evidence_summed", "evidence_scrambled")
COMPARATORS = {"baseline": ("motif_rules", False), "baseline_desc": ("motif_rules_desc", True)}
WIDTH, HIDDEN, LR, PASSES, BATCH, DECAY = 8, 16, 0.003, 15, 64, 1e-4


# ----------------------------------------------------------------------------
# path evidence: degree-weighted counts of simple paths from one supplied protein to one candidate
# ----------------------------------------------------------------------------
def weighted(a):
    """Every edge is weighted by (degree of one end * degree of the other end) ** -DAMPING, with degrees counted
    inside this edge type. The weight of a path is then the product of its edge weights (Himmelstein et al. 2017)."""
    a = sparse.csr_matrix(a, dtype=np.float64)
    rows, cols = np.asarray(a.sum(1)).ravel(), np.asarray(a.sum(0)).ravel()
    return (sparse.diags(np.where(rows > 0, np.maximum(rows, 1) ** -DAMPING, 0.0)) @ a @ sparse.diags(np.where(cols > 0, np.maximum(cols, 1) ** -DAMPING, 0.0))).tocsr()


PN, GN = weighted(pk.P > 0), weighted(pk.G > 0)  # protein-protein interactions; protein-function annotations
GG_SELF = np.asarray(GN.multiply(GN).sum(1)).ravel()
PDEG = np.asarray((pk.P > 0).sum(1)).ravel()
assert (pk.P != pk.P.T).nnz == 0 and pk.P.diagonal().sum() == 0  # the corrections below assume no self-interactions


def evidence(clues, cands, m):
    """Array [candidate, supplied protein, path type]. `m` is the reduced membership matrix: the only source of
    pathway information. Path types, written from the supplied protein to the candidate:
      P   they interact                         PP  they share an interaction partner
      F   they share a function term            M   they share a visible training pathway
      PF  a partner of the supplied protein shares a function term with the candidate, and FP the reverse
      PM  a partner of the supplied protein shares a visible pathway with the candidate, and MP the reverse
    Only simple paths count: the three-step types subtract the walks that revisit an end protein."""
    mn = weighted((m > 0).T)  # protein x pathway
    mm_self = np.asarray(mn.multiply(mn).sum(1)).ravel()
    p, f, mm = PN[clues], GN[clues] @ GN.T, mn[clues] @ mn.T
    take = lambda a: np.asarray(a[:, cands].todense())  # noqa: E731
    direct = take(p)
    out = np.stack([direct, take(p @ PN), take(f), take(mm),
                    take(p @ GN @ GN.T) - direct * GG_SELF[cands][None, :],
                    take(f @ PN) - GG_SELF[clues][:, None] * direct,
                    take(p @ mn @ mn.T) - direct * mm_self[cands][None, :],
                    take(mm @ PN) - mm_self[clues][:, None] * direct], -1)
    return np.clip(np.transpose(out, (1, 0, 2)), 0.0, None)


_PB, _GB = (pk.P > 0).tocsr(), (pk.G > 0).tocsr()
_GC = _GB.tocsc()


def brute_force(clue, cand, m):
    """The same eight quantities by explicit enumeration of simple paths. Written without matrix products."""
    P_, G_, Gt, M_, Mt = _PB, _GB, _GC, (m > 0).tocsc(), (m > 0).tocsr()
    partners = lambda x: P_[x].indices  # noqa: E731
    terms, annotated = (lambda x: G_[x].indices), (lambda g: Gt[:, g].indices)  # noqa: E731
    pathways, members = (lambda x: M_[:, x].indices), (lambda q: Mt[q].indices)  # noqa: E731
    w = lambda *degrees: float(np.prod([d ** -DAMPING for d in degrees]))  # noqa: E731
    dp, dg, dt, dm, ds = (lambda x: len(partners(x))), (lambda x: len(terms(x))), (lambda g: len(annotated(g))), (lambda x: len(pathways(x))), (lambda q: len(members(q)))  # noqa: E731
    out = dict.fromkeys(TYPES, 0.0)
    if cand in partners(clue):
        out["P"] = w(dp(clue), dp(cand))
    for a in partners(clue):
        if a in (clue, cand):
            continue
        if cand in partners(a):
            out["PP"] += w(dp(clue), dp(a), dp(a), dp(cand))
        for g in np.intersect1d(terms(a), terms(cand)):
            out["PF"] += w(dp(clue), dp(a), dg(a), dt(g), dt(g), dg(cand))
        for q in np.intersect1d(pathways(a), pathways(cand)):
            out["PM"] += w(dp(clue), dp(a), dm(a), ds(q), ds(q), dm(cand))
    for g in terms(clue):
        if g in terms(cand):
            out["F"] += w(dg(clue), dt(g), dt(g), dg(cand))
        for a in annotated(g):
            if a not in (clue, cand) and cand in partners(a):
                out["FP"] += w(dg(clue), dt(g), dt(g), dg(a), dp(a), dp(cand))
    for q in pathways(clue):
        if q in pathways(cand):
            out["M"] += w(dm(clue), ds(q), ds(q), dm(cand))
        for a in members(q):
            if a not in (clue, cand) and cand in partners(a):
                out["MP"] += w(dm(clue), ds(q), ds(q), dm(a), dp(a), dp(cand))
    return np.array([out[t] for t in TYPES])


def scale(x):
    """Per query and path type: inverse hyperbolic sine of the value divided by the query's mean (Himmelstein et al.)."""
    mean = x.reshape(-1, x.shape[-1]).mean(0)
    return np.arcsinh(x / np.where(mean > 0, mean, 1.0)).astype(np.float32)


def donors(cands):
    """Predefined scrambling of evidence among the candidates of one query. Candidates are sorted by number of
    interaction partners and cut into consecutive blocks of four; inside a block each candidate receives the
    evidence table of the next one. Nobody keeps their own table, donors have similar connectivity, and the set
    of evidence tables in the query is unchanged. No random numbers: the same at training and at evaluation."""
    order = np.lexsort((pk.tie[cands], PDEG[cands]))
    blocks = [order[i:i + 4] for i in range(0, len(order), 4)]
    if len(blocks) > 1 and len(blocks[-1]) == 1:  # a lone last candidate joins the block before it
        last = blocks.pop()
        blocks[-1] = np.r_[blocks[-1], last]
    donor = np.arange(len(cands))
    for block in blocks:
        donor[block] = np.roll(block, -1)
    return donor


def table(rec, arm):
    """Evidence tensor [candidate, 5, type] for one arm, built from the raw by-clue counts saved with the record."""
    raw = rec["evidence"].astype(np.float64)
    if arm == "evidence_by_clue":
        return scale(raw)
    if arm == "evidence_summed":  # contributions of the five supplied proteins added together, then repeated in every slot
        return np.repeat(scale(raw.sum(1, keepdims=True)), 5, axis=1)
    if arm == "evidence_scrambled":
        return scale(raw)[donors(rec["pool"][np.flatnonzero(rec["visible"])])]
    raise KeyError(arm)


# ----------------------------------------------------------------------------
# the evidence module
# ----------------------------------------------------------------------------
class EvidenceRanker(nn.Module):
    """phi reads one (candidate, supplied protein) row of path evidence. Its outputs are pooled over the five supplied
    proteins by mean and maximum, so their order cannot matter. rho reads the pooled evidence beside the baseline's
    six inputs and returns one score per candidate."""
    def __init__(self, n_base=6, n_types=len(TYPES)):
        super().__init__()
        self.phi = nn.Sequential(nn.Linear(n_types, WIDTH), nn.ReLU())
        self.rho = nn.Sequential(nn.Linear(n_base + 2 * WIDTH, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, 1))

    def forward(self, base, ev):
        h = self.phi(ev)
        return self.rho(torch.cat([base, h.mean(1), h.max(1).values], -1)).squeeze(-1)


def fit_evidence(xs, es, ys, seed):
    """The comparator's recipe (p25.fit_pairwise) with the module above: same optimiser, passes, batch and loss."""
    torch.manual_seed(seed)
    spans, a = [], 0
    for y in ys:
        spans.append((a, a + len(y)))
        a += len(y)
    xtr, etr, ytr = np.vstack(xs), np.concatenate(es), np.concatenate(ys)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    emu, esd = etr.reshape(-1, etr.shape[-1]).mean(0), etr.reshape(-1, etr.shape[-1]).std(0) + 1e-8
    x, e, y = torch.tensor((xtr - mu) / sd, dtype=torch.float32), torch.tensor((etr - emu) / esd, dtype=torch.float32), torch.tensor(ytr, dtype=torch.bool)
    model = EvidenceRanker(x.shape[1], e.shape[-1])
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=DECAY)
    usable = [(i, j) for i, j in spans if y[i:j].any() and (~y[i:j]).any()]
    rng = np.random.default_rng(seed)
    for _ in range(PASSES):
        order = rng.permutation(len(usable))
        for i in range(0, len(order), BATCH):
            loss, batch = 0.0, order[i:i + BATCH]
            for j in batch:
                lo, hi = usable[j]
                s = model(x[lo:hi], e[lo:hi])
                loss = loss + F.softplus(s[~y[lo:hi]][None, :] - s[y[lo:hi]][:, None]).mean()
            opt.zero_grad()
            (loss / len(batch)).backward()
            opt.step()
    model.eval()
    return lambda xte, ete: model(torch.tensor((xte - mu) / sd, dtype=torch.float32), torch.tensor((ete - emu) / esd, dtype=torch.float32)).detach().numpy()


# ----------------------------------------------------------------------------
# clean: five genuine clues, outer folds, saved strict MOTIF models
# ----------------------------------------------------------------------------
def _clean_fold(o):
    torch.set_num_threads(1)
    rules, motif, nets = p24.load_rules(), c.load_model(), []
    for seed in SEEDS:
        net = p26.make_net("motif", seed)
        net.load_state_dict(torch.load(S.model_file("motif", (o,), seed), map_location="cpu", weights_only=True), strict=True)
        nets.append(net.eval())
    out = []
    with torch.no_grad():
        for q in rules:
            if FOLD[q["u"]] != o:
                continue
            m, keep = S.strict_membership(q["u"], (o,))
            base = n.old.fixed_scores(q["clean"], m, "hard")
            pool = base["pool"]
            visible = ~np.isin(pool, q["excluded"])
            row = dict(pool=pool, visible=visible, target=np.isin(pool, q["truth"]) & visible, views=[c.prefix(motif, p24.local_graph(np.r_[q["clean"], pool], list(range(5)), m))])
            out.append(dict(u=q["u"], path=q["path"], group=q["group"], draw=q["draw"], fold=o, held=str(o), input="clean", pool=pool, visible=visible, target=row["target"],
                            den=len(q["truth"]) - 5, vote=base["vote"][pool].astype(np.float32), walk=base["walk"][pool].astype(np.float32),
                            motif=np.stack([net(row).numpy() for net in nets]).astype(np.float32), deleted_rows=int((~keep).sum()),
                            evidence=evidence(q["clean"], pool[np.flatnonzero(visible)], m).astype(np.float32)))
    return o, out


def clean():
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for o, out in ex.map(_clean_fold, range(5)):
            torch.save(out, WORK / f"clean_held{o}.pt")
            print("clean rows, fold", o, len(out), "queries", round(time.monotonic() - start), "s", flush=True)


# ----------------------------------------------------------------------------
# evidence: tables for the saved hard-input records
# ----------------------------------------------------------------------------
def _evidence_held(held):
    torch.set_num_threads(1)
    clues = {(int(q["u"]), int(q["draw"])): q["context"] for q in p24.load_rules()}
    out = []
    for rec in torch.load(S.records_file(held), weights_only=False)["records"]:
        m, _ = S.strict_membership(rec["u"], held)
        out.append(evidence(clues[(int(rec["u"]), int(rec["draw"]))], rec["pool"][np.flatnonzero(rec["visible"])], m).astype(np.float32))
    return held, out


def evidence_tables():
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for held, out in ex.map(_evidence_held, [h for h in HELD if not (WORK / f"evidence_held{tag(h)}.pt").exists()]):
            torch.save(out, WORK / f"evidence_held{tag(held)}.pt")
            print("evidence, held", tag(held), len(out), "records", round(time.monotonic() - start), "s", flush=True)


# ----------------------------------------------------------------------------
# nested fits
# ----------------------------------------------------------------------------
_REC, _CLEAN = {}, {}


def load_all():
    for held in HELD:
        recs = torch.load(S.records_file(held), weights_only=False)["records"]
        for rec, ev in zip(recs, torch.load(WORK / f"evidence_held{tag(held)}.pt", weights_only=False)):
            assert ev.shape == (int(rec["visible"].sum()), 5, len(TYPES))
            rec["evidence"] = ev
        _REC[held] = recs
    for o in range(5):
        _CLEAN[o] = torch.load(WORK / f"clean_held{o}.pt", weights_only=False)


def training_records(o):
    """Exactly the order used by p26_strict._combine_one: fold j scored with folds j and o both held out and deleted."""
    for j in range(5):
        if j != o:
            for rec in _REC[tuple(sorted((j, o)))]:
                if rec["fold"] == j:
                    yield rec


def _row(arm, kind, o, k, rec, score):
    hits, recall = p25.recall20(score, pk.tie[rec["pool"][np.flatnonzero(rec["visible"])]], rec["target"][np.flatnonzero(rec["visible"])], rec["den"])
    return dict(arm=arm, input=kind, seed=SEEDS[k], fold=o, path=rec["path"], group=rec["group"], draw=rec["draw"], hits=hits, hidden=rec["den"], recall=recall)


def _fit_one(job):
    arm, o, k = job
    torch.set_num_threads(1)
    out = []
    if arm in COMPARATORS:
        desc = COMPARATORS[arm][1]
        xs, ys, spans, a = [], [], [], 0
        for rec in training_records(o):
            x, y, _ = S.features(rec, BASE_SOURCES, desc, k)
            xs.append(x)
            ys.append(y)
            spans.append((a, a + len(y)))
            a += len(y)
        predict = p25.fit_pairwise(np.vstack(xs), np.concatenate(ys), spans, HIDDEN, LR, SEEDS[k])[0]
        for kind, recs in (("hard", _REC[(o,)]), ("clean", _CLEAN[o])):
            for rec in recs:
                out.append(_row(arm, kind, o, k, rec, predict(S.features(rec, BASE_SOURCES, desc, k)[0])))
    else:
        xs, es, ys = [], [], []
        for rec in training_records(o):
            x, y, _ = S.features(rec, BASE_SOURCES, False, k)
            xs.append(x)
            es.append(table(rec, arm))
            ys.append(y)
        predict = fit_evidence(xs, es, ys, SEEDS[k])
        for kind, recs in (("hard", _REC[(o,)]), ("clean", _CLEAN[o])):
            for rec in recs:
                out.append(_row(arm, kind, o, k, rec, predict(S.features(rec, BASE_SOURCES, False, k)[0], table(rec, arm))))
    return out


def run_arms(arms, file):
    OUT.mkdir(exist_ok=True)
    load_all()
    jobs, records, start = [(arm, o, k) for arm in arms for o in range(5) for k in range(len(SEEDS))], [], time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, out in enumerate(ex.map(_fit_one, jobs)):
            records += out
            if (i + 1) % 15 == 0:
                print("fits", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(records).to_csv(OUT / file, index=False)
    return pd.DataFrame(records)


def baseline():
    """Gate: the refitted comparators must give the committed strict hits on every hard-input row."""
    d = run_arms(list(COMPARATORS), "comparator_scores.csv.gz")
    old = pd.read_csv(STRICT / "scores.csv.gz").set_index(["arm", "seed", "path", "draw"]).hits
    out = {}
    for arm, (name, _) in COMPARATORS.items():
        hard = d[(d.arm == arm) & (d.input == "hard")]
        out[arm] = dict(committed_arm=name, rows=int(len(hard)), hit_mismatches=int(sum(int(old[(name, r.seed, r.path, r.draw)]) != r.hits for r in hard.itertuples())))
    out["passed"] = all(v["rows"] == 8952 and v["hit_mismatches"] == 0 for v in out.values())
    (OUT / "comparator_gate.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("Comparator gate FAILED. Per protocol, no evidence arm is fitted until it passes.")


def fit():
    assert json.loads((OUT / "selftest.json").read_text())["passed"] and json.loads((OUT / "comparator_gate.json").read_text())["passed"]
    run_arms(list(EVIDENCE_ARMS), "evidence_scores.csv.gz")


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
def analyze():
    d = pd.concat([pd.read_csv(OUT / "comparator_scores.csv.gz"), pd.read_csv(OUT / "evidence_scores.csv.gz")])
    assert d.path.nunique() == 746 and not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test])) and not d.duplicated(["arm", "input", "seed", "path", "draw"]).any()
    d.to_csv(OUT / "scores.csv.gz", index=False)
    estimate, contrast = p24.estimate, p24.contrast
    pick = lambda arm, kind: d[(d.arm == arm) & (d.input == kind)]  # noqa: E731
    arms = [*COMPARATORS, *EVIDENCE_ARMS]
    pd.DataFrame([dict(arm=a, input=kind, recall=estimate(pick(a, kind))["difference"], hits=int(pick(a, kind).hits.sum())) for kind in ("hard", "clean") for a in arms]).to_csv(OUT / "summary.csv", index=False)
    pairs = [("evidence_by_clue", "baseline", "PRIMARY: evidence kept separate by supplied protein, against MOTIF plus rules"),
             ("evidence_by_clue", "evidence_summed", "MECHANISM: does keeping the source of the evidence add to its total?"),
             ("evidence_by_clue", "evidence_scrambled", "MECHANISM: does giving each candidate its own evidence matter?"),
             ("evidence_summed", "baseline", "does path evidence help at all (summed over supplied proteins)?"),
             ("evidence_scrambled", "baseline", "control: the same module with evidence assigned to the wrong candidates"),
             ("evidence_by_clue", "baseline_desc", "secondary comparator: MOTIF plus rules plus descriptors"),
             ("evidence_summed", "evidence_scrambled", "summed evidence against scrambled evidence"),
             ("baseline_desc", "baseline", "reference: what the descriptors add")]
    con = pd.DataFrame([dict(input=kind, left=a, right=b, question=q_, **contrast(pick(a, kind), pick(b, kind))) for kind in ("hard", "clean") for a, b, q_ in pairs])
    con.to_csv(OUT / "contrasts.csv", index=False)
    get = lambda kind, a, b: con[(con.input == kind) & (con.left == a) & (con.right == b)].iloc[0]  # noqa: E731
    prim, sep, scr, tot = get("hard", "evidence_by_clue", "baseline"), get("hard", "evidence_by_clue", "evidence_summed"), get("hard", "evidence_by_clue", "evidence_scrambled"), get("hard", "evidence_summed", "baseline")
    safe = get("clean", "evidence_by_clue", "baseline")
    clean_ok = bool(safe.low > -0.005)
    if not prim.low > 0:
        verdict = "no useful gain: stop this addition" if prim.high < 0.005 else "unresolved: run the predefined extension once"
    elif not clean_ok:
        verdict = "gain on hard input, but the clean-input safeguard failed: do not advance"
    elif not scr.low > 0:
        verdict = "gain not shown to depend on correctly assigned evidence: no path-reasoning claim; examine capacity"
    elif not sep.low > 0:
        verdict = "path evidence helps; keeping its source separate is not shown to add: carry the summed form forward"
    else:
        verdict = "advance: evidence kept separate by supplied protein goes to P27b and the evidence-deletion test"
    by_seed = {int(s): float(pick("evidence_by_clue", "hard")[pick("evidence_by_clue", "hard").seed == s].groupby("path").recall.mean().mean() - pick("baseline", "hard")[pick("baseline", "hard").seed == s].groupby("path").recall.mean().mean()) for s in SEEDS}
    num = lambda r: dict(difference=float(r.difference), low=float(r.low), high=float(r.high))  # noqa: E731
    result = dict(policy=S.POLICY, primary=dict(contrast="evidence_by_clue minus baseline, hard input", **num(prim), by_seed=by_seed, screen="95% interval above zero", passed=bool(prim.low > 0)),
                  clean_input_safeguard=dict(contrast="evidence_by_clue minus baseline, clean input", **num(safe), rule="lower end above -0.5 points", passed=clean_ok),
                  mechanism=dict(source_kept_separate_minus_summed=num(sep), own_evidence_minus_scrambled=num(scr), summed_minus_baseline=num(tot)),
                  verdict=verdict, note="Training pathways only, nested group folds, strict evidence policy, frozen graph networks. No development or reserved pathway was read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    pct = lambda t, cols: t.assign(**{c_: t[c_] * 100 for c_ in cols}).round(2)  # noqa: E731
    print(pct(pd.read_csv(OUT / "summary.csv"), ["recall"]).to_string(index=False))
    print(pct(con, ["difference", "low", "high"])[["input", "left", "right", "difference", "low", "high"]].to_string(index=False))
    print(json.dumps(result, indent=2))


# ----------------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------------
def selftest():
    torch.set_num_threads(1)
    rules = p24.load_rules()
    rng = np.random.default_rng(27)
    picks = [int(i) for i in rng.choice(len(rules), 30, replace=False)]
    helds = [HELD[int(i)] for i in rng.integers(0, len(HELD), 30)]
    out = dict(damping=DAMPING, path_types=TYPES)

    # 1. path counts against brute-force enumeration of simple paths, on the reduced records
    worst, pairs, nonzero, with_direct, m_changes, others_change = 0.0, 0, dict.fromkeys(TYPES, 0), 0, 0, 0
    seconds = []
    for i, held in zip(picks, helds):
        q = rules[i]
        m, _ = S.strict_membership(q["u"], held)
        pool = n.old.fixed_scores(q["context"], m, "hard")["pool"]
        start = time.monotonic()
        full = evidence(q["context"], pool, m)
        seconds.append(time.monotonic() - start)
        linked = np.flatnonzero(full[:, :, 0].max(1) > 0)  # candidates that interact with a supplied protein: the corrections matter here
        chosen = np.unique(np.r_[linked[:3], rng.choice(len(pool), 4, replace=False)])
        for ci in chosen:
            for k in range(5):
                brute = brute_force(int(q["context"][k]), int(pool[ci]), m)
                worst = max(worst, float(np.abs(brute - full[ci, k]).max()))
                pairs += 1
                with_direct += int(brute[0] > 0)
                for t, v in zip(TYPES, brute):
                    nonzero[t] += int(v > 0)
        lenient, _ = c.masked_membership(q["u"], "train")
        other = evidence(q["context"], pool, lenient)
        m_changes += int(not np.allclose(other[:, :, [3, 6, 7]], full[:, :, [3, 6, 7]]))
        others_change += int(not np.allclose(other[:, :, [0, 1, 2, 4, 5]], full[:, :, [0, 1, 2, 4, 5]]))
    out["path_counts"] = dict(queries=len(picks), pairs_checked=pairs, pairs_with_direct_interaction=with_direct, pairs_with_any_path_of_type=nonzero, max_abs_difference_from_enumeration=worst,
                              queries_where_pathway_evidence_differs_from_lenient=m_changes, queries_where_interaction_or_function_evidence_differs_from_lenient=others_change)
    out["timing"] = dict(queries=len(seconds), mean_seconds_per_query=float(np.mean(seconds)), max_seconds_per_query=float(np.max(seconds)))

    # 2. scrambling
    fixed, bijective, rank_gap, same_set = 0, 0, [], 0
    for i in picks:
        q = rules[i]
        cands = q["pool_hard"][~np.isin(q["pool_hard"], q["excluded"])]
        donor = donors(cands)
        fixed += int((donor == np.arange(len(cands))).sum())
        bijective += int(len(np.unique(donor)) == len(cands))
        rank = np.empty(len(cands))
        rank[np.lexsort((pk.tie[cands], PDEG[cands]))] = np.arange(len(cands))
        rank_gap.append(np.abs(rank - rank[donor]))
        ev = np.random.default_rng(i).random((len(cands), 5, len(TYPES)))
        same_set += int(np.allclose(np.sort(ev.reshape(len(cands), -1), 0), np.sort(ev[donor].reshape(len(cands), -1), 0)))
    gaps = np.concatenate(rank_gap)
    out["scrambling"] = dict(queries=len(picks), candidates_that_keep_their_own_evidence=fixed, queries_where_assignment_is_one_to_one=bijective, queries_where_set_of_tables_is_unchanged=same_set,
                             largest_gap_in_connectivity_rank=int(gaps.max()), mean_gap_in_connectivity_rank=float(gaps.mean()), repeatable=bool(np.array_equal(donors(cands), donors(cands))))

    # 3. the module: order of supplied proteins cannot matter; candidate assignment does; sizes
    torch.manual_seed(0)
    module = EvidenceRanker()
    base, ev = torch.randn(40, 6), torch.randn(40, 5, len(TYPES))
    perm = torch.tensor([3, 0, 4, 1, 2])
    count = lambda mod: int(sum(p.numel() for p in mod.parameters()))  # noqa: E731
    summed = table(dict(evidence=np.random.default_rng(1).random((12, 5, len(TYPES))).astype(np.float32), pool=np.arange(12), visible=np.ones(12, bool)), "evidence_summed")
    with torch.no_grad():
        reordered, swapped = float((module(base, ev) - module(base, ev[:, perm])).abs().max()), float((module(base, ev) - module(base, ev.flip(0))).abs().max())
    out["module"] = dict(max_change_when_supplied_proteins_are_reordered=reordered, max_change_when_candidates_swap_evidence=swapped,
                         summed_arm_identical_across_the_five_slots=bool(np.allclose(summed, summed[:, :1])),
                         parameters=dict(baseline=count(nn.Sequential(nn.Linear(6, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, 1))), baseline_desc=count(nn.Sequential(nn.Linear(9, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, 1))),
                                         each_evidence_arm=count(module)))
    pc, sc, mo = out["path_counts"], out["scrambling"], out["module"]
    out["passed"] = bool(pc["max_abs_difference_from_enumeration"] < 1e-9 and pc["queries_where_interaction_or_function_evidence_differs_from_lenient"] == 0 and all(v > 0 for v in nonzero.values())
                         and sc["candidates_that_keep_their_own_evidence"] == 0 and sc["queries_where_assignment_is_one_to_one"] == len(picks) and sc["queries_where_set_of_tables_is_unchanged"] == len(picks)
                         and sc["repeatable"] and mo["max_change_when_supplied_proteins_are_reordered"] < 1e-6 and mo["max_change_when_candidates_swap_evidence"] > 1e-3 and mo["summed_arm_identical_across_the_five_slots"])
    OUT.mkdir(exist_ok=True)
    (OUT / "selftest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("P27a self-test FAILED. Per protocol, nothing is fitted until it passes.")


if __name__ == "__main__":
    steps = {"selftest": selftest, "clean": clean, "evidence": evidence_tables, "baseline": baseline, "fit": fit, "analyze": analyze}
    for name in (list(steps) if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
