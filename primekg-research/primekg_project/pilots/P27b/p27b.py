"""P27b: does path evidence help more inside the graph network than added at the end?

Training pathways only, strict evidence policy (strict-v1), the five outer folds. Every trained arm starts from the
pretrained MOTIF checkpoint and receives the same fine-tuning of the network: the last two entity layers and the
scoring head, with the P18 recipe. The arms differ only in what is added. See EXPERIMENT_PLAN.md and protocol.json.

  plain            nothing added. Software gate: must reproduce the committed strict MOTIF hits (fold 0)
  joint_none       a rule scorer trained together with the network
  joint_late       the rule scorer also reads the pooled path evidence            (comparator)
  joint_inside     the pooled path evidence enters each candidate's node before the two trainable layers  (PRIMARY)
  joint_scrambled  joint_inside with each candidate given another candidate's evidence
Reference systems, read from P27a's committed results: baseline (frozen MOTIF + rules) and evidence_by_clue.

Commands (in this order, or `all`): selftest, gate, run, analyze.
Usage: python p27b.py --base /path/to/motif_stage3 COMMAND
No development or reserved pathway is read by any command.
"""
from pathlib import Path
import argparse
import json
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
_parser.add_argument("command", choices=["selftest", "gate", "run", "analyze", "all"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
_argv, sys.argv = sys.argv, ["p27a.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P.parent / "P27a"))
import p27a as A  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402

S, p26, p25, p24, n, c, pk, interval = A.S, A.p26, A.p25, A.p24, A.n, A.c, A.pk, A.interval
WORK, OUT = BASE / "p27b_cache", P / "results"
SEEDS, FOLD, TRAIN, QUERIES, DRAWS = S.SEEDS, S.FOLD, S.TRAIN, S.QUERIES, S.DRAWS
ARMS = ["joint_none", "joint_late", "joint_inside", "joint_scrambled"]
WIDTH, HIDDEN, NEW_LR, NET_LR, DECAY = 8, 16, 1e-3, 1e-4, 1e-4


# ----------------------------------------------------------------------------
# rows: one per query and held-out fold, everything computed from the reduced membership records
# ----------------------------------------------------------------------------
_CTX = {}


def _init():
    torch.set_num_threads(1)
    _CTX.update(rules=p24.load_rules(), motif=c.load_model())


def build_row(q, o, kind):
    clues = q["context"] if kind == "hard" else q["clean"]
    m, _ = S.strict_membership(q["u"], (o,))
    base = n.old.fixed_scores(clues, m, "hard")
    pool = base["pool"]
    visible = ~np.isin(pool, q["excluded"])
    vis = np.flatnonzero(visible)
    tie, vote, walk = pk.tie[pool[vis]], base["vote"][pool][vis], base["walk"][pool][vis]
    return dict(u=q["u"], path=q["path"], group=q["group"], draw=q["draw"], fold=FOLD[q["u"]], input=kind, pool=pool, visible=visible, target=np.isin(pool, q["truth"]) & visible,
                den=len(q["truth"]) - 5, views=[c.prefix(_CTX["motif"], p24.local_graph(np.r_[clues, pool], list(range(5)), m))],
                rules=np.column_stack([p25.zscore(vote), p25.rank_fraction(vote, tie), p25.zscore(walk), p25.rank_fraction(walk, tie)]).astype(np.float32),
                evidence=A.scale(A.evidence(clues, pool[vis], m)), donor=A.donors(pool[vis]))


def row_file(o, kind, path, draw):
    return WORK / f"rows_strict-v1_held{o}" / f"{kind}_{path}_{draw}.pt"


def _build_one(job):
    o, kind, index = job
    q = _CTX["rules"][index]
    file = row_file(o, kind, q["path"], q["draw"])
    if not file.exists():
        tmp = file.with_suffix(".tmp")
        torch.save(build_row(q, o, kind), tmp)
        tmp.rename(file)
    return index


def build_rows(o):
    (WORK / f"rows_strict-v1_held{o}").mkdir(parents=True, exist_ok=True)
    jobs = [(o, "hard", i) for i in range(len(QUERIES))] + [(o, "clean", i) for i, (u, _) in enumerate(QUERIES) if FOLD[u] == o]
    with ProcessPoolExecutor(max_workers=2, initializer=_init) as ex:
        list(ex.map(_build_one, jobs, chunksize=8))


def load_row(o, kind, u, draw):
    return torch.load(row_file(o, kind, int(pk.ids[u]), draw), map_location="cpu", weights_only=False)


# ----------------------------------------------------------------------------
# the model
# ----------------------------------------------------------------------------
class JointRanker(nn.Module):
    """Pretrained MOTIF with its last two entity layers and scoring head trainable (the P18 recipe), plus:
    rho    a small scorer of the four rule features, added to the network's score (all arms but `plain`)
    phi    reads each (candidate, supplied protein) row of path evidence; pooled over the five by mean and maximum
    enter  maps the pooled evidence to the width of a node state; added to the candidate's node as a standing input
           to both trainable layers (inside arms). Its weights start at zero, and so does rho's last layer, so at
           initialisation every arm gives exactly the pretrained network's scores."""
    def __init__(self, arm, seed):
        super().__init__()
        self.arm = arm
        self.net = p26.make_net("motif", seed)
        self.inside, self.late = arm in ("joint_inside", "joint_scrambled"), arm == "joint_late"
        torch.manual_seed(seed)
        if arm != "plain":
            self.rho = nn.Sequential(nn.Linear(4 + (2 * WIDTH if self.late else 0), HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, 1))
            nn.init.zeros_(self.rho[-1].weight)
            nn.init.zeros_(self.rho[-1].bias)
        if self.inside or self.late:
            self.phi = nn.Sequential(nn.Linear(len(A.TYPES), WIDTH), nn.ReLU())
            self.register_buffer("e_mean", torch.zeros(len(A.TYPES)))
            self.register_buffer("e_scale", torch.ones(len(A.TYPES)))
        if self.inside:
            self.enter = nn.Linear(2 * WIDTH, 64, bias=False)
            nn.init.zeros_(self.enter.weight)

    def new_parameters(self):
        return [p for name, p in self.named_parameters() if not name.startswith("net.")]

    def network_parameters(self):
        return [p for p in self.net.parameters() if p.requires_grad]

    def pooled(self, row):
        ev = torch.as_tensor(row["evidence"])
        if self.arm == "joint_scrambled":
            ev = ev[torch.as_tensor(row["donor"])]
        h = self.phi((ev - self.e_mean) / self.e_scale)
        return torch.cat([h.mean(1), h.max(1).values], -1)

    def forward(self, row):
        if self.arm == "plain":
            return self.net(row)
        view, npool = row["views"][0], len(row["pool"])
        vis = torch.as_tensor(np.flatnonzero(row["visible"]))
        boundary = view["boundary"]
        if self.inside:
            boundary = boundary.index_add(0, 6 + vis, self.enter(self.pooled(row)))
        h = view["h"]
        for layer in self.net.model.entity_model.layers[4:]:
            h = c.step(layer, h, boundary, view["rel"], view["adj"])
        model = self.net.model.entity_model
        score = model.mlp(torch.cat([h[6:6 + npool], view["rel"][0, 0].expand(npool, -1)], -1)).squeeze(-1)
        rules = torch.as_tensor(row["rules"])
        return score.index_add(0, vis, self.rho(torch.cat([rules, self.pooled(row)], -1) if self.late else rules).squeeze(-1))


def _fit_job(job):
    arm, o, seed, with_clean = job
    torch.set_num_threads(1)
    train_paths = [int(u) for u in TRAIN if FOLD[int(u)] != o]
    held_paths = [int(u) for u in TRAIN if FOLD[int(u)] == o]
    assert not {int(pk.groups[u]) for u in train_paths} & {int(pk.groups[u]) for u in held_paths}
    model = JointRanker(arm, seed)
    net_params, new_params = model.network_parameters(), model.new_parameters()
    groups = [dict(params=net_params, lr=NET_LR)] + ([dict(params=new_params, lr=NEW_LR)] if new_params else [])
    opt = torch.optim.AdamW(groups, lr=NET_LR, weight_decay=DECAY)
    rng = np.random.default_rng(seed)
    start, last = time.monotonic(), None
    for draw in DRAWS:
        rows_ = [load_row(o, "hard", u, draw) for u in train_paths]
        if draw == DRAWS[0] and hasattr(model, "e_mean"):  # evidence is centred and scaled with training rows only
            flat = np.concatenate([r["evidence"].reshape(-1, len(A.TYPES)) for r in rows_])
            model.e_mean.copy_(torch.as_tensor(flat.mean(0)))
            model.e_scale.copy_(torch.as_tensor(flat.std(0) + 1e-8))
        losses = []
        for i in rng.permutation(len(rows_)):
            row = rows_[i]
            if not row["target"].any():
                continue
            opt.zero_grad()
            loss = c.loss_fn(model(row), row)
            if loss is None:
                continue
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net_params, 1.0)
            if new_params:
                torch.nn.utils.clip_grad_norm_(new_params, 1.0)
            opt.step()
            losses.append(float(loss.detach()))
        last = float(np.mean(losses))
        del rows_
    model.eval()
    records, saved = [], {}
    with torch.no_grad():
        for kind in (("hard", "clean") if with_clean else ("hard",)):
            for u in held_paths:
                for draw in DRAWS:
                    row = load_row(o, kind, u, draw)
                    vis = np.flatnonzero(row["visible"])
                    score = model(row).numpy().astype(np.float32)[vis]
                    hits, recall = p25.recall20(score, pk.tie[row["pool"][vis]], row["target"][vis], row["den"])
                    records.append(dict(arm=arm, input=kind, seed=seed, fold=o, path=row["path"], group=row["group"], draw=draw, hits=hits, hidden=row["den"], recall=recall))
                    saved[(kind, row["path"], draw)] = score
    log = dict(arm=arm, fold=o, seed=seed, final_loss=last, training_pathways=len(train_paths), new_parameters=int(sum(p.numel() for p in new_params)),
               network_parameters=int(sum(p.numel() for p in net_params)), seconds=time.monotonic() - start)
    return records, log, saved


def fit_fold(o, arms, with_clean=True):
    jobs = [(arm, o, seed, with_clean) for arm in arms for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=2) as ex:
        return list(ex.map(_fit_job, jobs))


# ----------------------------------------------------------------------------
# gate: the new rows and training loop, with nothing added, must reproduce the committed strict MOTIF result
# ----------------------------------------------------------------------------
def gate():
    OUT.mkdir(exist_ok=True)
    start = time.monotonic()
    build_rows(0)
    results = fit_fold(0, ["plain"], with_clean=False)
    old = pd.read_csv(A.STRICT / "scores.csv.gz")
    old = old[(old.arm == "motif_alone") & (old.fold == 0)].set_index(["seed", "path", "draw"]).hits
    rows = [r for records, _, _ in results for r in records]
    committed = pd.read_csv(A.STRICT / "backbone_training.csv")
    committed = committed[(committed.backbone == "motif") & (committed.held.astype(str) == "0")].set_index("seed").final_loss
    out = dict(arm="plain", held_out_fold=0, rows_compared=len(rows), hit_mismatches=int(sum(int(old[(r["seed"], r["path"], r["draw"])]) != r["hits"] for r in rows)),
               final_losses=[log["final_loss"] for _, log, _ in results], committed_final_losses=[float(committed[s]) for s in SEEDS], seconds=round(time.monotonic() - start))
    out["passed"] = bool(out["rows_compared"] == len(old) and out["hit_mismatches"] == 0)
    (OUT / "pipeline_gate.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("Pipeline gate FAILED. Per protocol, no arm is fitted until it passes.")


def run():
    assert json.loads((OUT / "selftest.json").read_text())["passed"] and json.loads((OUT / "pipeline_gate.json").read_text())["passed"]
    (WORK / "scores").mkdir(parents=True, exist_ok=True)
    for o in range(5):
        done = WORK / f"results_held{o}.pt"
        if done.exists():
            continue
        start = time.monotonic()
        build_rows(o)
        built = time.monotonic()
        results = fit_fold(o, ARMS)
        torch.save(dict(records=[r for records, _, _ in results for r in records], logs=[log for _, log, _ in results]), done)
        for (arm, _, seed, _), (_, _, saved) in zip([(arm, o, seed, True) for arm in ARMS for seed in SEEDS], results):
            torch.save(saved, WORK / "scores" / f"{arm}_held{o}_seed{seed}.pt")
        shutil.rmtree(WORK / f"rows_strict-v1_held{o}")
        print("fold", o, "| rows", round(built - start), "s | fits", round(time.monotonic() - built), "s", flush=True)
    saved = [torch.load(WORK / f"results_held{o}.pt", weights_only=False) for o in range(5)]
    pd.DataFrame([r for s in saved for r in s["records"]]).to_csv(OUT / "joint_scores.csv.gz", index=False)
    pd.DataFrame([log for s in saved for log in s["logs"]]).to_csv(OUT / "training.csv", index=False)


# ----------------------------------------------------------------------------
# analyze
# ----------------------------------------------------------------------------
PAIRS = [("joint_inside", "joint_late", "PRIMARY: evidence inside the network against evidence added at the end, same training"),
         ("joint_inside", "joint_scrambled", "CONTROL: inside, own evidence against another candidate's"),
         ("joint_late", "joint_none", "late evidence against no evidence, same training"),
         ("joint_inside", "joint_none", "inside evidence against no evidence, same training"),
         ("joint_scrambled", "joint_none", "scrambled inside evidence against no evidence"),
         ("joint_none", "baseline", "joint training of network and rule scorer against the frozen cross-fitted baseline"),
         ("joint_late", "evidence_by_clue", "jointly trained late evidence against frozen P27a"),
         ("joint_inside", "evidence_by_clue", "jointly trained inside evidence against frozen P27a")]


def analyze():
    ref = pd.read_csv(P.parent / "P27a" / "results" / "scores.csv.gz")
    d = pd.concat([pd.read_csv(OUT / "joint_scores.csv.gz"), ref[ref.arm.isin(["baseline", "evidence_by_clue"])]])
    assert d.path.nunique() == 746 and not set(d.path) & (set(pk.ids[pk.valid]) | set(pk.ids[pk.test])) and not d.duplicated(["arm", "input", "seed", "path", "draw"]).any()
    assert set(d.groupby(["arm", "input"]).size()) == {8952}
    d.to_csv(OUT / "scores.csv.gz", index=False)
    estimate, contrast = p24.estimate, p24.contrast
    pick = lambda arm, kind: d[(d.arm == arm) & (d.input == kind)]  # noqa: E731
    arms = ["baseline", "evidence_by_clue", *ARMS]
    pd.DataFrame([dict(arm=a, input=kind, recall=estimate(pick(a, kind))["difference"], hits=int(pick(a, kind).hits.sum())) for kind in ("hard", "clean") for a in arms]).to_csv(OUT / "summary.csv", index=False)
    con = pd.DataFrame([dict(input=kind, left=a, right=b, question=q_, **contrast(pick(a, kind), pick(b, kind))) for kind in ("hard", "clean") for a, b, q_ in PAIRS])
    con.to_csv(OUT / "contrasts.csv", index=False)
    get = lambda kind, a, b: con[(con.input == kind) & (con.left == a) & (con.right == b)].iloc[0]  # noqa: E731
    prim, ctrl, safe = get("hard", "joint_inside", "joint_late"), get("hard", "joint_inside", "joint_scrambled"), get("clean", "joint_inside", "joint_late")
    clean_ok = bool(safe.low > -0.005)
    if prim.low > 0:
        if not ctrl.low > 0:
            verdict = "inside beats late, but not shown to depend on correctly assigned evidence: no claim for integration"
        elif not clean_ok:
            verdict = "inside beats late on hard input only: the clean-input safeguard failed; do not advance"
        else:
            verdict = "integration inside the network adds value: proceed to the evidence-deletion test and confirmation planning"
    elif prim.high < 0:
        verdict = "late evidence is better than inside evidence: keep the late form"
    elif prim.low > -0.005 and prim.high < 0.005:
        verdict = "no advantage for inside evidence within half a point: keep the simpler late form"
    else:
        verdict = "unresolved: run the predefined extension once"
    replace = {a: bool(get("hard", a, "evidence_by_clue").low > 0) for a in ("joint_late", "joint_inside")}
    carried = "joint_inside" if replace["joint_inside"] and prim.low > 0 else ("joint_late" if replace["joint_late"] else "evidence_by_clue (frozen P27a)")
    by_seed = {int(s): float(pick("joint_inside", "hard")[pick("joint_inside", "hard").seed == s].groupby("path").recall.mean().mean() - pick("joint_late", "hard")[pick("joint_late", "hard").seed == s].groupby("path").recall.mean().mean()) for s in SEEDS}
    num = lambda r: dict(difference=float(r.difference), low=float(r.low), high=float(r.high))  # noqa: E731
    result = dict(policy=S.POLICY, primary=dict(contrast="joint_inside minus joint_late, hard input", **num(prim), by_seed=by_seed, screen="95% interval above zero", passed=bool(prim.low > 0)),
                  control=dict(contrast="joint_inside minus joint_scrambled, hard input", **num(ctrl), passed=bool(ctrl.low > 0)),
                  clean_input_safeguard=dict(contrast="joint_inside minus joint_late, clean input", **num(safe), rule="lower end above -0.5 points", passed=clean_ok),
                  verdict=verdict, system_carried_forward=dict(rule="a jointly trained system replaces frozen P27a only if its paired interval against frozen P27a is above zero on hard input", beats_frozen_p27a=replace, system=carried),
                  note="Training pathways only, outer group folds, strict evidence policy. No development or reserved pathway was read.")
    (OUT / "decision.json").write_text(json.dumps(result, indent=2))
    pct = lambda t, cols: t.assign(**{c_: t[c_] * 100 for c_ in cols}).round(2)  # noqa: E731
    print(pct(pd.read_csv(OUT / "summary.csv"), ["recall"]).to_string(index=False))
    print(pct(con, ["difference", "low", "high"])[["input", "left", "right", "difference", "low", "high"]].to_string(index=False))
    print(json.dumps(result, indent=2))


# ----------------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------------
def selftest():
    _init()
    rules = _CTX["rules"]
    rng = np.random.default_rng(72)
    out = {}
    saved = {(int(r["u"]), int(r["draw"])): r for r in torch.load(S.records_file((0,)), weights_only=False)["records"]}
    cached = dict(zip([(int(r["u"]), int(r["draw"])) for r in torch.load(S.records_file((0,)), weights_only=False)["records"]], torch.load(A.WORK / "evidence_held0.pt", weights_only=False)))
    picks = [i for i in rng.permutation(len(rules)) if FOLD[rules[int(i)]["u"]] == 0][:16]
    same, rows_ = dict(queries=0, same_list_and_labels=0, same_rule_features=0, same_evidence=0), []
    for i in picks:
        q = rules[int(i)]
        row, rec = build_row(q, 0, "hard"), saved[(int(q["u"]), int(q["draw"]))]
        rows_.append(row)
        feats = S.features(rec, ("vote", "walk"), False, 0)[0]
        same["queries"] += 1
        same["same_list_and_labels"] += int(np.array_equal(row["pool"], rec["pool"]) and np.array_equal(row["visible"], rec["visible"]) and np.array_equal(row["target"], rec["target"]) and row["den"] == rec["den"])
        same["same_rule_features"] += int(np.allclose(row["rules"], feats, atol=1e-6))
        same["same_evidence"] += int(np.allclose(row["evidence"], A.scale(cached[(int(q["u"]), int(q["draw"]))].astype(np.float64)), atol=1e-6))
    out["rows_match_saved_strict_records"] = same

    rows_ = [r for r in rows_ if r["target"].any()]
    assert len(rows_) >= 8
    models = {arm: JointRanker(arm, 11) for arm in ["plain", *ARMS]}
    with torch.no_grad():
        start = {arm: max(float((models[arm](r) - models["plain"](r)).abs().max()) for r in rows_) for arm in ARMS}
    out["largest_score_difference_from_plain_at_initialisation"] = start
    count = lambda ps: int(sum(p.numel() for p in ps))  # noqa: E731
    out["parameters"] = {arm: dict(network=count(models[arm].network_parameters()), new=count(models[arm].new_parameters())) for arm in ["plain", *ARMS]}

    # every new tensor must receive gradient within a few steps, and the two trained layers always do
    reached = {}
    for arm in ARMS:
        model = JointRanker(arm, 11)
        opt = torch.optim.AdamW([dict(params=model.network_parameters(), lr=NET_LR), dict(params=model.new_parameters(), lr=NEW_LR)], weight_decay=DECAY)
        for step in range(4):
            opt.zero_grad()
            c.loss_fn(model(rows_[step]), rows_[step]).backward()
            opt.step()
        opt.zero_grad()
        c.loss_fn(model(rows_[5]), rows_[5]).backward()
        # A ranking loss ignores a constant added to every compared score. Two tensors add such a constant: the final
        # bias of the scoring head and the final bias of the rule scorer. Neither is required to receive gradient.
        head_bias, rule_bias = list(model.net.model.entity_model.mlp.parameters())[-1], model.rho[-1].bias
        others = [p for p in model.network_parameters() if p is not head_bias]
        new = [p for p in model.new_parameters() if p is not rule_bias]
        reached[arm] = dict(new_tensors=len(new), new_tensors_with_gradient=int(sum(p.grad is not None and float(p.grad.abs().max()) > 0 for p in new)),
                            network_tensors_with_gradient=int(sum(p.grad is not None and float(p.grad.abs().max()) > 0 for p in others)), network_tensors=len(others),
                            largest_gradient_of_final_score_bias=float(head_bias.grad.abs().max()), largest_gradient_of_final_rule_scorer_bias=float(rule_bias.grad.abs().max()),
                            smallest_largest_gradient_of_required_new_tensors=float(min(p.grad.abs().max() for p in new)))
    out["gradient_reaches"] = reached

    # what "inside" can do that "late" cannot: one candidate's evidence moves other candidates' scores
    spread = {}
    for arm in ("joint_late", "joint_inside"):
        torch.manual_seed(5)
        model = JointRanker(arm, 11)
        with torch.no_grad():
            for p in model.new_parameters():
                p.copy_(torch.randn_like(p) * 0.3)
            row = rows_[0]
            changed = dict(row, evidence=row["evidence"].copy())
            vis = np.flatnonzero(row["visible"])
            j = int(np.argmax(A.PDEG[row["pool"][vis]]))  # alter the evidence of one candidate only: the best-connected one
            changed["evidence"][j] += 1.0
            moved = (model(changed) - model(row)).abs().numpy()[vis] > 1e-7
        spread[arm] = dict(own_score_moves=bool(moved[j]), other_candidates_whose_score_moves=int(moved.sum() - moved[j]), candidates=int(len(vis)))
    out["one_candidates_evidence_changed"] = spread

    out["passed"] = bool(all(same[k] == same["queries"] for k in same if k != "queries") and all(v == 0.0 for v in start.values())
                         and all(v["new_tensors_with_gradient"] == v["new_tensors"] and v["network_tensors_with_gradient"] == v["network_tensors"] for v in reached.values())
                         and spread["joint_late"]["own_score_moves"] and spread["joint_late"]["other_candidates_whose_score_moves"] == 0
                         and spread["joint_inside"]["own_score_moves"] and spread["joint_inside"]["other_candidates_whose_score_moves"] > 0)
    OUT.mkdir(exist_ok=True)
    (OUT / "selftest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2), flush=True)
    if not out["passed"]:
        raise SystemExit("P27b self-test FAILED. Per protocol, nothing is fitted until it passes.")


if __name__ == "__main__":
    steps = {"selftest": selftest, "gate": gate, "run": run, "analyze": analyze}
    for name in (list(steps) if ARGS.command == "all" else [ARGS.command]):
        print("=== step", name, "===", flush=True)
        steps[name]()
