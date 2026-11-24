"""Independent recheck of P27a. Written separately from p27a.py and importing nothing from it.

(1) Recomputes every declared contrast from the saved per-row file with its own averaging and its own bootstrap
    (different seed, 20,000 resamples) and re-derives the verdict from the decision table.
(2) Recomputes the saved path-evidence tables for a random sample of hard and clean records with separately written
    masking and a different arrangement of the arithmetic (degrees factored out of unweighted matrices).
(3) Refits the baseline and the three evidence arms for one outer fold and seed with separately written scaling,
    scrambling, module and training loop, and compares hits row by row on hard and clean input.

Usage: python recheck.py --base /path/to/motif_stage3
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy import sparse
from torch import nn
import torch.nn.functional as F

BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
HERE = Path(__file__).resolve().parent
_argv, sys.argv = sys.argv, ["p24.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(HERE.parent / "P24"))
import p24  # noqa: E402  (used only for the graph data and the saved clue draws)
sys.argv = _argv
pk = p24.pk
RES, STRICT, CACHE = HERE / "results", BASE / "p26_cache" / "strict", BASE / "p27a_cache"
SEEDS = (11, 17, 31)
d = pd.read_csv(RES / "scores.csv.gz")
out = {}
train, dev, reserved = (set(int(i) for i in pk.ids[s]) for s in (pk.train, pk.valid, pk.test))
out["pathways"] = dict(n=int(d.path.nunique()), all_training=set(d.path) <= train, any_development_or_reserved=bool(set(d.path) & (dev | reserved)),
                       rows_per_arm_and_input=sorted(set(int(v) for v in d.groupby(["arm", "input"]).size())))


# ---------------------------------------------------------------- (1) contrasts and verdict
def per_path(arm, kind):
    g = d[(d.arm == arm) & (d.input == kind)]
    return g.groupby("path").recall.mean(), g.groupby("path").group.first()


def boot(a, b, kind, n=20000, seed=6262):
    (x, groups), (y, _) = per_path(a, kind), per_path(b, kind)
    diff, g = (x - y).values, groups.values
    ids = np.unique(g)
    sums = np.array([diff[g == i].sum() for i in ids])
    counts = np.array([(g == i).sum() for i in ids])
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return [round(100 * float(diff.mean()), 3), round(100 * float(np.quantile(means, 0.025)), 3), round(100 * float(np.quantile(means, 0.975)), 3)]


saved = pd.read_csv(RES / "contrasts.csv").set_index(["input", "left", "right"])
pairs = [("evidence_by_clue", "baseline"), ("evidence_by_clue", "evidence_summed"), ("evidence_by_clue", "evidence_scrambled"), ("evidence_summed", "baseline"), ("evidence_scrambled", "baseline"), ("evidence_by_clue", "baseline_desc")]
agree = {}
for kind in ("hard", "clean"):
    for a, b in pairs:
        mine = boot(a, b, kind)
        theirs = [round(100 * float(saved.loc[(kind, a, b), k]), 3) for k in ("difference", "low", "high")]
        agree[f"{kind}: {a} minus {b}"] = dict(recheck=mine, analysis=theirs, estimate_matches=abs(mine[0] - theirs[0]) < 0.002, interval_within_a_tenth=bool(abs(mine[1] - theirs[1]) < 0.1 and abs(mine[2] - theirs[2]) < 0.1))
out["contrasts"] = agree
prim, sep, scr, safe = (agree[k]["recheck"] for k in ("hard: evidence_by_clue minus baseline", "hard: evidence_by_clue minus evidence_summed", "hard: evidence_by_clue minus evidence_scrambled", "clean: evidence_by_clue minus baseline"))
if not prim[1] > 0:
    row = 1 if prim[2] < 0.5 else 2
elif not safe[1] > -0.5:
    row = 3
elif not scr[1] > 0:
    row = 4
elif not sep[1] > 0:
    row = 5
else:
    row = 6
decision = json.loads((RES / "decision.json").read_text())
words = {1: "no useful gain", 2: "unresolved", 3: "safeguard failed", 4: "correctly assigned evidence", 5: "summed form", 6: "advance"}
out["verdict"] = dict(decision_table_row_from_recheck=row, analysis_verdict=decision["verdict"], consistent=words[row] in decision["verdict"])
out["recall"] = {f"{kind}: {a}": round(100 * float(per_path(a, kind)[0].mean()), 3) for kind in ("hard", "clean") for a in sorted(d.arm.unique())}

# ---------------------------------------------------------------- saved records and evidence
order = sorted(np.unique(pk.groups[pk.train]), key=lambda g: hashlib.sha256(f"P24-fold:{int(g)}".encode()).hexdigest())
fold_of_group = {int(g): i % 5 for i, g in enumerate(order)}
train_folds = np.array([fold_of_group[int(pk.groups[u])] for u in pk.train])
train_groups = pk.groups[pk.train]
rules = {(int(q["u"]), int(q["draw"])): q for q in p24.load_rules()}
hard, clean = {}, {}
for f in sorted(STRICT.glob("records_strict-v1_held*.pt")):
    held = tuple(int(v) for v in f.stem.split("held")[1].split("-"))
    recs = torch.load(f, weights_only=False)["records"]
    for rec, ev in zip(recs, torch.load(CACHE / f"evidence_held{'-'.join(map(str, held))}.pt", weights_only=False)):
        rec["evidence"], rec["clues"], rec["held_set"] = ev, rules[(int(rec["u"]), int(rec["draw"]))]["context"], held
    hard[held] = recs
for o in range(5):
    clean[o] = torch.load(CACHE / f"clean_held{o}.pt", weights_only=False)
    for rec in clean[o]:
        rec["clues"], rec["held_set"] = rules[(int(rec["u"]), int(rec["draw"]))]["clean"], (o,)

# ---------------------------------------------------------------- (2) evidence recomputed with degrees factored out
Pb, Gb = sparse.csr_matrix(pk.P > 0, dtype=np.float64), sparse.csr_matrix(pk.G > 0, dtype=np.float64)
dp, dg, dt = np.asarray(Pb.sum(1)).ravel(), np.asarray(Gb.sum(1)).ravel(), np.asarray(Gb.sum(0)).ravel()
inv = lambda v, power: np.where(v > 0, np.maximum(v, 1) ** -power, 0.0)  # noqa: E731


def recompute(clues, cands, u, held):
    drop = (train_groups == pk.groups[u]) | np.isin(train_folds, held)
    Mb = sparse.csr_matrix((sparse.diags((~drop).astype(float)) @ pk.mem_train > 0).T, dtype=np.float64)  # protein x pathway
    dm, ds = np.asarray(Mb.sum(1)).ravel(), np.asarray(Mb.sum(0)).ravel()
    dense = lambda a: np.asarray(a[:, cands].todense())  # noqa: E731
    end = lambda a, b: np.outer(inv(a[clues], 0.5), inv(b[cands], 0.5))  # noqa: E731
    p = Pb[clues]
    direct = dense(p)
    g_self, m_self = np.asarray(Gb @ inv(dt, 1.0)).ravel() * inv(dg, 1.0), np.asarray(Mb @ inv(ds, 1.0)).ravel() * inv(dm, 1.0)  # weight of a protein's function (pathway) loop
    out_ = [direct * end(dp, dp),
            dense(p @ sparse.diags(inv(dp, 1.0)) @ Pb) * end(dp, dp),
            dense(Gb[clues] @ sparse.diags(inv(dt, 1.0)) @ Gb.T) * end(dg, dg),
            dense(Mb[clues] @ sparse.diags(inv(ds, 1.0)) @ Mb.T) * end(dm, dm),
            dense(p @ sparse.diags(inv(dp, 0.5) * inv(dg, 0.5)) @ Gb @ sparse.diags(inv(dt, 1.0)) @ Gb.T) * end(dp, dg) - direct * end(dp, dp) * g_self[cands][None, :],
            dense(Gb[clues] @ sparse.diags(inv(dt, 1.0)) @ Gb.T @ sparse.diags(inv(dg, 0.5) * inv(dp, 0.5)) @ Pb) * end(dg, dp) - g_self[clues][:, None] * direct * end(dp, dp),
            dense(p @ sparse.diags(inv(dp, 0.5) * inv(dm, 0.5)) @ Mb @ sparse.diags(inv(ds, 1.0)) @ Mb.T) * end(dp, dm) - direct * end(dp, dp) * m_self[cands][None, :],
            dense(Mb[clues] @ sparse.diags(inv(ds, 1.0)) @ Mb.T @ sparse.diags(inv(dm, 0.5) * inv(dp, 0.5)) @ Pb) * end(dm, dp) - m_self[clues][:, None] * direct * end(dp, dp)]
    return np.transpose(np.stack(out_, -1), (1, 0, 2))


flat = [rec for recs in hard.values() for rec in recs] + [rec for recs in clean.values() for rec in recs]
rng = np.random.default_rng(99)
worst, sampled = 0.0, [flat[i] for i in rng.choice(len(flat), 80, replace=False)]
for rec in sampled:
    cands = rec["pool"][np.flatnonzero(rec["visible"])]
    worst = max(worst, float(np.abs(recompute(rec["clues"], cands, rec["u"], rec["held_set"]) - rec["evidence"]).max()))
out["evidence_tables_recomputed"] = dict(records=len(sampled), of_which_clean=int(sum("input" in r for r in sampled)), max_abs_difference=worst, largest_saved_value=float(max(r["evidence"].max() for r in sampled)))


# ---------------------------------------------------------------- (3) independent refit, outer fold 0, seed 11
def z(v):
    v = np.asarray(v, float); s = v.std()
    return (v - v.mean()) / s if s > 0 else v * 0


def rankfrac(v, tie):
    ordering = sorted(range(len(v)), key=lambda i: (-float(v[i]), float(tie[i])))
    r = np.empty(len(v)); r[ordering] = np.arange(len(v)); return r / len(v)


def base_table(rec):
    vis = np.flatnonzero(rec["visible"]); tie = pk.tie[rec["pool"][vis]]
    cols = []
    for s in (rec["motif"][0], rec["vote"], rec["walk"]):
        cols += [z(s[vis]), rankfrac(s[vis], tie)]
    return np.column_stack(cols), rec["target"][vis], tie


def squash(x):
    flat_ = x.reshape(-1, x.shape[-1])
    mean = flat_.mean(0)
    return np.arcsinh(x / np.where(mean > 0, mean, 1.0)).astype(np.float32)


def evidence_for(rec, arm):
    raw = rec["evidence"].astype(np.float64)
    if arm == "evidence_summed":
        total = squash(raw.sum(1, keepdims=True))
        return np.concatenate([total] * 5, axis=1)
    scaled = squash(raw)
    if arm == "evidence_by_clue":
        return scaled
    cands = rec["pool"][np.flatnonzero(rec["visible"])]  # scrambled: degree-sorted blocks of four, each takes the next one's table
    ranked = sorted(range(len(cands)), key=lambda i: (float(dp[cands[i]]), float(pk.tie[cands[i]])))
    giver = list(range(len(cands)))
    blocks = [ranked[i:i + 4] for i in range(0, len(ranked), 4)]
    if len(blocks) > 1 and len(blocks[-1]) == 1:
        blocks[-2] = blocks[-2] + blocks[-1]
        blocks = blocks[:-1]
    for block in blocks:
        for position, member in enumerate(block):
            giver[member] = block[(position + 1) % len(block)]
    return scaled[giver]


def training(o):
    for j in range(5):
        if j != o:
            for rec in hard[tuple(sorted((j, o)))]:
                if rec["fold"] == j:
                    yield rec


def refit(arm, o=0, seed=11):
    recs = list(training(o))
    tables = [base_table(r) for r in recs]
    xtr, ytr = np.vstack([t[0] for t in tables]), np.concatenate([t[1] for t in tables])
    spans, a = [], 0
    for t in tables:
        spans.append((a, a + len(t[1]))); a += len(t[1])
    torch.manual_seed(seed)
    mu, sd = xtr.mean(0), xtr.std(0) + 1e-8
    X, Y = torch.tensor((xtr - mu) / sd, dtype=torch.float32), torch.tensor(ytr, dtype=torch.bool)
    if arm == "baseline":
        l1, l2 = nn.Linear(6, 16), nn.Linear(16, 1)
        params = [*l1.parameters(), *l2.parameters()]
        score = lambda x, e: l2(torch.relu(l1(x))).squeeze(-1)  # noqa: E731
        E, emu, esd = None, None, None
    else:
        etr = np.concatenate([evidence_for(r, arm) for r in recs])
        emu, esd = etr.reshape(-1, 8).mean(0), etr.reshape(-1, 8).std(0) + 1e-8
        E = torch.tensor((etr - emu) / esd, dtype=torch.float32)
        phi, r1, r2 = nn.Linear(8, 8), nn.Linear(22, 16), nn.Linear(16, 1)
        params = [*phi.parameters(), *r1.parameters(), *r2.parameters()]

        def score(x, e):
            h = torch.relu(phi(e))
            return r2(torch.relu(r1(torch.cat([x, h.mean(1), h.max(1).values], -1)))).squeeze(-1)
    opt = torch.optim.AdamW(params, lr=0.003, weight_decay=1e-4)
    usable = [(i, j) for i, j in spans if Y[i:j].any() and (~Y[i:j]).any()]
    gen = np.random.default_rng(seed)
    for _ in range(15):
        ordering = gen.permutation(len(usable))
        for start in range(0, len(ordering), 64):
            chunk, total = ordering[start:start + 64], 0.0
            for q in chunk:
                i, j = usable[q]
                s = score(X[i:j], None if E is None else E[i:j])
                total = total + F.softplus(s[~Y[i:j]][None, :] - s[Y[i:j]][:, None]).mean()
            opt.zero_grad(); (total / len(chunk)).backward(); opt.step()
    hits = {}
    for kind, group in (("hard", hard[(o,)]), ("clean", clean[o])):
        for rec in group:
            x, y, tie = base_table(rec)
            e = None if arm == "baseline" else torch.tensor((evidence_for(rec, arm) - emu) / esd, dtype=torch.float32)
            s = score(torch.tensor((x - mu) / sd, dtype=torch.float32), e).detach().numpy()
            best = sorted(range(len(s)), key=lambda i: (-float(s[i]), float(tie[i])))[:20]
            hits[(kind, rec["path"], rec["draw"])] = int(sum(bool(y[i]) for i in best))
    return hits


ref = d[(d.fold == 0) & (d.seed == 11)].set_index(["arm", "input", "path", "draw"]).hits
refits = {}
for arm in ("baseline", "evidence_by_clue", "evidence_summed", "evidence_scrambled"):
    mine = refit(arm)
    wrong = [k for k in mine if mine[k] != int(ref[(arm, *k)])]
    refits[arm] = dict(rows=len(mine), hit_mismatches=len(wrong), total_hits_recheck=int(sum(mine.values())), total_hits_analysis=int(sum(int(ref[(arm, *k)]) for k in mine)))
out["independent_refit_outer_fold_0_seed_11"] = refits

out["passed"] = bool(out["pathways"]["all_training"] and not out["pathways"]["any_development_or_reserved"] and all(v["estimate_matches"] and v["interval_within_a_tenth"] for v in agree.values())
                     and out["verdict"]["consistent"] and worst < 1e-6 and all(v["hit_mismatches"] == 0 for v in refits.values()))
(RES / "independent_recheck.json").write_text(json.dumps(out, indent=2, default=str))
print(json.dumps(out, indent=2, default=str))
