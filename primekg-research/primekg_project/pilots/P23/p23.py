"""P23: pathway latent prediction. See EXPERIMENT_PLAN.md and protocol.json.

Stages (run in this order; each is a separate command):
  prepare   rebuild the P18-compatible caches needed here (no fitting)
  replay    Stage 0 gate: saved partial_{seed}.pt must reproduce saved hit counts
  bank      16 hard-input draws per training pathway, with candidate lists
  stage_a   inner validation on held-out training overlap groups (no development data)
  stage_b   refit frozen settings on all training pathways; score development once
  analyze   prespecified contrasts, guardrails and decision

Usage: python p23.py --base /path/to/motif_stage3 [--work DIR] COMMAND
Reserved pathways are never scored. Development pathways are scored only by
`replay` (reproducing saved results) and `stage_b`.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import itertools
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, default=P.parents[2] / "motif_stage3")
_parser.add_argument("--work", type=Path, default=None, help="directory for caches and checkpoints (default: BASE/p23_cache)")
_parser.add_argument("command", choices=["prepare", "replay", "bank", "stage_a", "stage_b", "analyze"])
ARGS = _parser.parse_args()
BASE = ARGS.base.resolve()
WORK = (ARGS.work or BASE / "p23_cache").resolve()
sys.path.insert(0, str(BASE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
import next_stage as n  # noqa: E402  (project code: caches, NextRanker)
import motif_core as c  # noqa: E402  (project code: episode, loss_fn, evaluate_scores)
from analyze_next import interval  # noqa: E402  (project's paired group bootstrap)

pk = c.pk
CONF = json.loads((P / "protocol.json").read_text())
OUT = P / "results"
SEEDS = CONF["seeds"]
N = len(pk.cand)
DIM = 64
BANK_REPS = list(range(1000, 1016))
TRAIN_DRAWS = [20, 21, 22, 23]
DEV = {"hard": [110, 111, 112], "clean": [110, 111, 112]}
WEIGHTS = CONF["search_space"]["fusion_weight"]
PASSES = CONF["search_space"]["latent"]["passes"]
INDEX_OF = {int(pk.ids[u]): int(u) for u in range(len(pk.ids))}


# ----------------------------------------------------------------------------
# Splits
# ----------------------------------------------------------------------------
def inner_split():
    """Held-out training overlap groups, by the fixed hash rule in protocol.json."""
    train = np.array(sorted(int(u) for u in pk.train))
    groups = pk.groups[train]
    unique = np.unique(groups)
    order = sorted(unique, key=lambda g: hashlib.sha256(f"P23-inner:{int(g)}".encode()).hexdigest())
    held = set(int(g) for g in order[: int(round(0.2 * len(unique)))])
    is_val = np.array([int(g) in held for g in groups])
    inner_val, inner_train = train[is_val], train[~is_val]
    spec = CONF["inner_validation"]
    assert len(held) == spec["held_out"]["groups"] and len(inner_val) == spec["held_out"]["pathways"]
    assert len(unique) - len(held) == spec["inner_training"]["groups"] and len(inner_train) == spec["inner_training"]["pathways"]
    assert set(pk.groups[inner_val]).isdisjoint(set(pk.groups[inner_train]))
    return inner_train, inner_val


# ----------------------------------------------------------------------------
# prepare: P18-compatible cached rows (frozen MOTIF layers only)
# ----------------------------------------------------------------------------
def _prepare_one(job):
    dest = n.file_for(*job)
    if not dest.exists():
        row, _, _, _ = n.prepare_row(n._MODEL, *job)
        torch.save(row, dest)
    return dest.name


def prepare():
    jobs = [("dev", int(u), d, cond) for cond, draws in n.CONF["evaluation"].items() for d in draws for u in pk.valid]
    jobs += [("train", int(u), d, "hard") for d in TRAIN_DRAWS for u in sorted(pk.train)]
    assert not set(int(pk.ids[j[1]]) for j in jobs) & set(int(x) for x in pk.ids[pk.test])
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=2, initializer=n.init_worker) as ex:
        for i, _ in enumerate(ex.map(_prepare_one, jobs, chunksize=8)):
            if (i + 1) % 500 == 0:
                print("prepared", i + 1, "of", len(jobs), "seconds", round(time.monotonic() - start, 1), flush=True)
    print("prepare complete:", len(jobs), "rows in", round(time.monotonic() - start, 1), "s", flush=True)


def load_row(split, u, draw, condition):
    return torch.load(n.file_for(split, int(u), draw, condition), map_location="cpu", weights_only=False)


# ----------------------------------------------------------------------------
# replay: Stage 0 gate
# ----------------------------------------------------------------------------
def replay():
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    saved = pd.read_csv(BASE / "results" / "partial_predictions.csv")
    records, scores = [], {}
    with torch.no_grad():
        for seed in SEEDS:
            net = n.NextRanker("partial", seed)
            state = torch.load(BASE / "results" / f"partial_{seed}.pt", map_location="cpu", weights_only=True)["state_dict"]
            net.load_state_dict(state, strict=True)
            for cond, draws in n.CONF["evaluation"].items():
                for d in draws:
                    for u in pk.valid:
                        row = load_row("dev", u, d, cond)
                        s = net(row).numpy()
                        hits, recall = c.evaluate_scores(row, s)
                        records.append(dict(seed=seed, path=row["path"], group=row["group"], draw=d, condition=cond, hits=hits, hidden=row["den"], recall=recall))
                        if cond in DEV:
                            scores[(seed, row["path"], d, cond)] = s.astype(np.float32)
    new = pd.DataFrame(records)
    joined = new.merge(saved, on=["seed", "path", "group", "draw", "condition"], suffixes=("_new", "_old"), validate="one_to_one")
    mismatches = int((joined.hits_new != joined.hits_old).sum())
    result = dict(rows=len(joined), expected_rows=3618, hit_mismatches=mismatches,
                  max_recall_error=float(np.max(np.abs(joined.recall_new - joined.recall_old))),
                  hard_recall_new=float(new[new.condition == "hard"].groupby("path").recall.mean().mean()),
                  hard_recall_saved=float(saved[saved.condition == "hard"].groupby("path").recall.mean().mean()),
                  passed=bool(len(joined) == 3618 and mismatches == 0))
    (OUT / "stage0_replay.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2), flush=True)
    if not result["passed"]:
        raise SystemExit("Stage 0 replay FAILED. Per protocol, P23 stops here.")
    torch.save(scores, WORK / "motif_dev_scores.pt")


# ----------------------------------------------------------------------------
# bank: redrawn clue sets for training, shared by every learned arm
# ----------------------------------------------------------------------------
def _bank_one(u):
    m, allowed = c.masked_membership(u, "train")
    out = []
    for rep in BANK_REPS:
        clues, _, excluded, truth = c.episode(pk, u, "hard", rep)
        pool = n.old.fixed_scores(clues, m, "hard")["pool"]
        visible = ~np.isin(pool, excluded)
        target = np.isin(pool, truth) & visible
        hidden = np.setdiff1d(truth, excluded)
        assert len(hidden) == len(truth) - 5 and not set(clues) & set(pool)
        out.append(dict(clues=clues.astype(np.int64), hidden=hidden.astype(np.int64), pool=pool.astype(np.int64), visible=visible, target=target))
    return int(u), out


def bank():
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    result = {}
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, (u, draws) in enumerate(ex.map(_bank_one, [int(u) for u in sorted(pk.train)], chunksize=4)):
            result[u] = draws
            if (i + 1) % 100 == 0:
                print("bank", i + 1, "of", len(pk.train), "seconds", round(time.monotonic() - start, 1), flush=True)
    torch.save(result, WORK / "bank.pt")
    print("bank complete", len(result), "pathways", round(time.monotonic() - start, 1), "s", flush=True)


# ----------------------------------------------------------------------------
# Encoder, predictor, training
# ----------------------------------------------------------------------------
def _row_mean(matrix):
    m = (matrix > 0).astype(np.float32).tocsr()
    scale = 1.0 / np.maximum(np.asarray(m.sum(1)).ravel(), 1.0)
    coo = m.multiply(scale[:, None]).tocoo()
    index = torch.tensor(np.vstack([coo.row, coo.col]), dtype=torch.long)
    return torch.sparse_coo_tensor(index, torch.tensor(coo.data, dtype=torch.float32), coo.shape).coalesce()


def graph_tensors():
    return _row_mean(pk.G), _row_mean(pk.P)


class Encoder(nn.Module):
    """Function annotations, then two rounds of averaging over interaction partners."""

    def __init__(self, n_terms, per_protein):
        super().__init__()
        self.term = nn.Parameter(torch.randn(n_terms, DIM) * 0.1)
        self.protein = nn.Parameter(torch.randn(N, DIM) * 0.1) if per_protein else None
        self.self_lin = nn.ModuleList([nn.Linear(DIM, DIM) for _ in range(2)])
        self.partner_lin = nn.ModuleList([nn.Linear(DIM, DIM, bias=False) for _ in range(2)])
        self.norm = nn.ModuleList([nn.LayerNorm(DIM) for _ in range(2)])

    def forward(self, g_mean, p_mean):
        h = torch.sparse.mm(g_mean, self.term)
        if self.protein is not None:
            h = h + self.protein
        for own, partner, norm in zip(self.self_lin, self.partner_lin, self.norm):
            h = norm(h + torch.relu(own(h) + partner(torch.sparse.mm(p_mean, h))))
        return h


def make_predictor():
    return nn.Sequential(nn.Linear(DIM, DIM), nn.ReLU(), nn.Linear(DIM, DIM))


def regulariser(x):
    """VICReg-form variance and covariance terms on a sample of protein vectors."""
    variance = torch.relu(1 - torch.sqrt(x.var(0) + 1e-4)).mean()
    centred = x - x.mean(0)
    cov = centred.T @ centred / (len(x) - 1)
    off = cov - torch.diag(torch.diag(cov))
    return variance + 0.04 * off.pow(2).sum() / DIM


def diagnostics(x):
    """Same definitions as P22's feature_diagnostics."""
    z = F.normalize(x, dim=-1)
    centred = z - z.mean(0, keepdim=True)
    var = torch.linalg.svdvals(centred).square()
    mass = var / var.sum().clamp_min(1e-12)
    effective = torch.exp(-(mass * torch.log(mass.clamp_min(1e-12))).sum())
    cosine = (z.sum(0).square().sum() - len(z)) / (len(z) * (len(z) - 1))
    return dict(effective_rank=float(effective), mean_pair_cosine=float(cosine), normalized_std=float(z.std(0, unbiased=False).mean()))


def train_encoder(arm, cfg, seed, train_paths, bank_data, graphs, on_snapshot, stop_at=None):
    """Train one encoder. `on_snapshot(passes, snap)` is called at 20, 40 and 60 passes.

    arm: 'latent' | 'shuffled' | 'supervised'. cfg keys: per_protein, and for the
    latent arms target ('copy'|'ema') and weight; for the supervised arm temperature.
    stop_at: stop after this many passes (the state at a snapshot does not depend
    on later passes, so stopping early leaves that snapshot unchanged).
    """
    g_mean, p_mean = graphs
    torch.manual_seed(seed)
    rng = np.random.default_rng([2323, seed])
    enc = Encoder(g_mean.shape[1], cfg["per_protein"])
    pred = make_predictor()
    ema = arm != "supervised" and cfg["target"] == "ema"
    target_enc = copy.deepcopy(enc).requires_grad_(False) if ema else None
    params = list(enc.parameters()) + list(pred.parameters())
    opt = torch.optim.AdamW(params, lr=1e-3, weight_decay=1e-4)
    members = {}
    for u in train_paths:
        members.setdefault(int(pk.groups[u]), []).append(int(u))
    group_ids = np.array(sorted(members))
    steps_per_pass = math.ceil(len(train_paths) / 64)
    log, start = [], time.monotonic()
    for pass_index in range(1, (stop_at or max(PASSES)) + 1):
        main_losses, reg_losses = [], []
        for _ in range(steps_per_pass):
            chosen = rng.choice(group_ids, size=64, replace=False)
            episodes = []
            for g in chosen:
                u = members[int(g)][int(rng.integers(len(members[int(g)])))]
                episodes.append(bank_data[u][int(rng.integers(len(BANK_REPS)))])
            z = enc(g_mean, p_mean)
            if arm == "supervised":
                losses = []
                for e in episodes:
                    pos = torch.from_numpy(e["target"])
                    neg = torch.from_numpy(e["visible"] & ~e["target"])
                    if not pos.any() or not neg.any():
                        continue
                    p = pred(z[torch.from_numpy(e["clues"])].mean(0, keepdim=True))
                    s = F.cosine_similarity(p, z[torch.from_numpy(e["pool"])], dim=-1) / cfg["temperature"]
                    losses.append(F.softplus(s[neg][None, :] - s[pos][:, None]).mean())
                main = torch.stack(losses).mean()
                loss, reg = main, torch.zeros(())
            else:
                with torch.no_grad():
                    zt = target_enc(g_mean, p_mean) if ema else z.detach()
                    target = torch.stack([zt[torch.from_numpy(e["hidden"])].mean(0) for e in episodes])
                    if arm == "shuffled":
                        target = target.roll(1, 0)
                context = torch.stack([z[torch.from_numpy(e["clues"])].mean(0) for e in episodes])
                main = (1 - F.cosine_similarity(pred(context), target, dim=-1)).mean()
                sample = torch.from_numpy(rng.choice(N, size=2048, replace=False))
                reg = regulariser(z[sample])
                loss = main + cfg["weight"] * reg
            assert torch.isfinite(loss)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            if ema:
                with torch.no_grad():
                    for t, s in zip(target_enc.parameters(), enc.parameters()):
                        t.mul_(0.99).add_(s, alpha=0.01)
            main_losses.append(float(main.detach()))
            reg_losses.append(float(reg.detach()))
        log.append(dict(arm=arm, seed=seed, **{k: v for k, v in cfg.items()}, passes=pass_index,
                        main_loss=float(np.mean(main_losses)), regulariser=float(np.mean(reg_losses)),
                        seconds=time.monotonic() - start))
        if pass_index in PASSES:
            with torch.no_grad():
                zc = enc(g_mean, p_mean).detach()
                zs = target_enc(g_mean, p_mean).detach() if ema else zc
                on_snapshot(pass_index, dict(zc=zc, zs=zs, pred=copy.deepcopy(pred).eval()))
    n_params = sum(x.numel() for x in params)
    return log, n_params


@torch.no_grad()
def latent_scores(snap, row):
    """Cosine between the predicted latent and each candidate's target-encoder vector."""
    p = snap["pred"](snap["zc"][torch.as_tensor(np.asarray(row["clues"]), dtype=torch.long)].mean(0, keepdim=True))
    return F.cosine_similarity(p, snap["zs"][torch.as_tensor(np.asarray(row["pool"]), dtype=torch.long)], dim=-1).numpy()


# ----------------------------------------------------------------------------
# Fusion and scoring helpers
# ----------------------------------------------------------------------------
def zscore(score, visible):
    s = np.asarray(score, dtype=np.float64)
    sd = s[visible].std()
    return (s - s[visible].mean()) / sd if sd > 0 else np.zeros_like(s)


def fused(motif, extra, weight, visible):
    return zscore(motif, visible) + weight * zscore(extra, visible)


def macro(records):
    """Average draws within pathway, then pathways."""
    d = pd.DataFrame(records, columns=["path", "recall"])
    return float(d.groupby("path").recall.mean().mean())


def cfg_key(cfg):
    return json.dumps(cfg, sort_keys=True)


def latent_grid():
    s = CONF["search_space"]["latent"]
    return [dict(per_protein=a, target=b, weight=w) for a, b, w in itertools.product(s["per_protein_vector"], s["target_encoder"], s["regulariser_weight"])]


def supervised_grid():
    s = CONF["search_space"]["supervised"]
    return [dict(per_protein=a, temperature=t) for a, t in itertools.product(s["per_protein_vector"], s["temperature"])]


def tie_rank(arm, cfg, passes, weight):
    """Smaller is preferred when the selection metric ties (protocol.json)."""
    third = cfg.get("weight", cfg.get("temperature", 0))
    return (int(cfg.get("per_protein", False)), int(cfg.get("target", "copy") == "ema"), third, passes, weight)


# ----------------------------------------------------------------------------
# stage_a: inner validation (training pathways only)
# ----------------------------------------------------------------------------
def fit_motif_inner(seed, inner_train):
    """P18 partial recipe on the inner-training pathways only."""
    net = n.NextRanker("partial", seed)
    params = [p for p in net.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=1e-4, weight_decay=1e-4)
    rng = np.random.default_rng(seed)
    log = []
    for epoch, draw in enumerate(TRAIN_DRAWS, 1):
        rows = [load_row("train", u, draw, "hard") for u in inner_train]
        losses = []
        for i in rng.permutation(len(rows)):
            row = rows[i]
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
        log.append(dict(seed=seed, epoch=epoch, draw=draw, updates=len(losses), loss=float(np.mean(losses))))
        print("motif inner", log[-1], flush=True)
        del rows
    return net.eval(), log


_CTX = {}  # read by forked worker processes; filled before a pool is created


def _fit_config(job):
    """Worker: one configuration, three seeds, scores on the inner-validation queries."""
    arm, cfg = job
    torch.set_num_threads(1)
    by_pass, logs, started = {p: {} for p in PASSES}, [], time.monotonic()
    for seed in SEEDS:
        def snap_fn(passes, snap, seed=seed):
            by_pass[passes][seed] = {k: latent_scores(snap, _CTX["val_rows"][k]) for k in _CTX["keys"]}
        log, n_params = train_encoder(arm, cfg, seed, _CTX["train_paths"], _CTX["bank"], _CTX["graphs"], snap_fn)
        logs.extend(log)
    return arm, cfg, by_pass, logs, n_params, time.monotonic() - started


def _fit_final(job):
    """Worker: one frozen configuration and seed on all training pathways."""
    arm, seed = job
    torch.set_num_threads(1)
    spec, holder = _CTX["frozen"]["arms"][arm], {}

    def snap_fn(passes, snap):
        if passes == spec["passes"]:
            holder.update(zc=snap["zc"].numpy(), zs=snap["zs"].numpy(), pred={k: v.numpy() for k, v in snap["pred"].state_dict().items()})
    log, n_params = train_encoder(arm, spec["config"], seed, _CTX["train_paths"], _CTX["bank"], _CTX["graphs"], snap_fn, stop_at=spec["passes"])
    return arm, seed, holder, log, n_params


def stage_a():
    OUT.mkdir(exist_ok=True)
    assert (OUT / "stage0_replay.json").exists() and json.loads((OUT / "stage0_replay.json").read_text())["passed"]
    torch.set_num_threads(1)  # one thread per process; configurations run in two worker processes
    inner_train, inner_val = inner_split()
    bank_data = torch.load(WORK / "bank.pt", weights_only=False)
    graphs = graph_tensors()
    val_rows = {(int(pk.ids[u]), d): load_row("train", u, d, "hard") for u in inner_val for d in TRAIN_DRAWS}
    assert len(val_rows) == len(inner_val) * 4
    keys = sorted(val_rows)

    # MOTIF fitted on inner-training pathways only: out-of-sample scores for the held-out groups.
    motif, motif_logs = {}, []
    for seed in SEEDS:
        net, log = fit_motif_inner(seed, inner_train)
        motif_logs += log
        with torch.no_grad():
            motif[seed] = {k: net(val_rows[k]).numpy() for k in keys}
    pd.DataFrame(motif_logs).to_csv(OUT / "stage_a_motif_inner_training.csv", index=False)

    def recall_of(score_by_key):
        return macro([(k[0], c.evaluate_scores(val_rows[k], score_by_key[k])[1]) for k in keys])

    table = []
    motif_alone = float(np.mean([recall_of(motif[s]) for s in SEEDS]))
    table.append(dict(arm="motif_alone", config="{}", passes=0, weight=0.0, recall=motif_alone, extra_alone=np.nan))

    def evaluate_extra(arm, cfg, passes, extra):
        """extra: seed -> key -> score. Adds one row per fusion weight."""
        alone = float(np.mean([recall_of(extra[s]) for s in SEEDS]))
        for w in WEIGHTS:
            per_seed = []
            for s in SEEDS:
                per_seed.append(recall_of({k: fused(motif[s][k], extra[s][k], w, val_rows[k]["visible"]) for k in keys}))
            table.append(dict(arm=arm, config=cfg_key(cfg), passes=passes, weight=w, recall=float(np.mean(per_seed)), extra_alone=alone))

    # Fixed rules: the cached reciprocal-rank fusion of vote and walk.
    rules = {s: {k: np.asarray(val_rows[k]["rrf"], dtype=np.float64) for k in keys} for s in SEEDS}
    evaluate_extra("rules", {}, 0, rules)

    train_logs, timings = [], []
    _CTX.update(train_paths=inner_train, bank=bank_data, graphs=graphs, val_rows=val_rows, keys=keys)

    def record(result):
        arm, cfg, by_pass, logs, n_params, seconds = result
        train_logs.extend(logs)
        for p in PASSES:
            evaluate_extra(arm, cfg, p, by_pass[p])
        timings.append(dict(arm=arm, config=cfg_key(cfg), parameters=n_params, seconds=seconds))
        best = max(r["recall"] for r in table if r["arm"] == arm and r["config"] == cfg_key(cfg))
        print(arm, cfg, "params", n_params, "best fused inner recall", round(100 * best, 3), "seconds", round(seconds, 1), flush=True)
        pd.DataFrame(table).to_csv(OUT / "stage_a_inner_validation.csv", index=False)
        return by_pass

    jobs = [("latent", cfg) for cfg in latent_grid()] + [("supervised", cfg) for cfg in supervised_grid()]
    with ProcessPoolExecutor(max_workers=2) as ex:
        for result in ex.map(_fit_config, jobs):
            record(result)

    def select(arm, restrict=None):
        rows = [r for r in table if r["arm"] == arm and (restrict is None or restrict(r))]
        top = max(r["recall"] for r in rows)
        tied = [r for r in rows if abs(r["recall"] - top) < 1e-12]
        return min(tied, key=lambda r: tie_rank(arm, json.loads(r["config"]), r["passes"], r["weight"]))

    chosen = {"latent": select("latent"), "supervised": select("supervised"), "rules": select("rules")}
    # Shuffled control: the latent arm's selected configuration and passes; only its fusion weight is selected.
    latent_cfg, latent_passes = json.loads(chosen["latent"]["config"]), chosen["latent"]["passes"]
    record(_fit_config(("shuffled", latent_cfg)))
    chosen["shuffled"] = select("shuffled", restrict=lambda r: r["passes"] == latent_passes)

    pd.DataFrame(table).to_csv(OUT / "stage_a_inner_validation.csv", index=False)
    pd.DataFrame(train_logs).to_csv(OUT / "stage_a_training.csv", index=False)
    pd.DataFrame(timings).to_csv(OUT / "stage_a_timings.csv", index=False)
    frozen = dict(note="Frozen on inner validation before any development pathway was scored for P23.",
                  inner_validation_pathways=len(inner_val), inner_training_pathways=len(inner_train),
                  motif_alone_inner_recall=motif_alone,
                  arms={a: dict(config=json.loads(r["config"]), passes=int(r["passes"]), fusion_weight=float(r["weight"]),
                                fused_inner_recall=float(r["recall"]), extra_alone_inner_recall=float(r["extra_alone"])) for a, r in chosen.items()})
    (OUT / "frozen_configuration.json").write_text(json.dumps(frozen, indent=2))
    print(json.dumps(frozen, indent=2), flush=True)


# ----------------------------------------------------------------------------
# stage_b: one development evaluation with the frozen configuration
# ----------------------------------------------------------------------------
def stage_b():
    frozen = json.loads((OUT / "frozen_configuration.json").read_text())
    assert not (OUT / "predictions.csv").exists(), "Development pathways are scored once. predictions.csv already exists."
    torch.set_num_threads(1)  # same threading as Stage A
    train_all = np.array(sorted(int(u) for u in pk.train))
    bank_data = torch.load(WORK / "bank.pt", weights_only=False)
    graphs = graph_tensors()
    motif = torch.load(WORK / "motif_dev_scores.pt", weights_only=False)
    rows = {(row["path"], d, cond): row for cond, draws in DEV.items() for d in draws for u in pk.valid
            for row in [load_row("dev", u, d, cond)]}
    assert len(rows) == 134 * 6 and not set(k[0] for k in rows) & set(int(x) for x in pk.ids[pk.test])
    keys = sorted(rows)
    extra, train_logs, reps, params = {}, [], [], {}
    sample = torch.from_numpy(np.random.default_rng(2323).choice(N, size=2048, replace=False))
    _CTX.update(train_paths=train_all, bank=bank_data, graphs=graphs, frozen=frozen)
    jobs = [(arm, seed) for arm in ("latent", "shuffled", "supervised") for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=2) as ex:
        for arm, seed, held, log, n_params in ex.map(_fit_final, jobs):
            spec = frozen["arms"][arm]
            predictor = make_predictor()
            predictor.load_state_dict({k: torch.from_numpy(v) for k, v in held["pred"].items()})
            snap = dict(zc=torch.from_numpy(held["zc"]), zs=torch.from_numpy(held["zs"]), pred=predictor.eval())
            train_logs.extend(log)
            params[arm] = n_params
            extra.setdefault(arm, {})[seed] = {k: latent_scores(snap, rows[k]) for k in keys}
            overall = diagnostics(snap["zs"][sample])
            within = [diagnostics(snap["zs"][torch.as_tensor(np.asarray(rows[k]["pool"]), dtype=torch.long)]) for k in keys if k[1] == 110 and k[2] == "hard"]
            reps.append(dict(arm=arm, seed=seed, scope="all proteins (sample of 2048)", **overall))
            reps.append(dict(arm=arm, seed=seed, scope="within development query (hard, draw 110), mean", **{m: float(np.mean([w[m] for w in within])) for m in overall}))
            torch.save(dict(zc=snap["zc"], zs=snap["zs"], pred=predictor.state_dict(), arm=arm, seed=seed, spec=spec), WORK / f"p23_{arm}_{seed}.pt")
            print("stage_b fitted", arm, seed, flush=True)
    extra["rules"] = {seed: {k: np.asarray(rows[k]["rrf"], dtype=np.float64) for k in keys} for seed in SEEDS}

    records = []

    def add(arm, seed, k, score):
        row = rows[k]
        hits, recall = c.evaluate_scores(row, score)
        records.append(dict(arm=arm, seed=seed, path=k[0], group=row["group"], draw=k[1], condition=k[2], hits=hits, hidden=row["den"], recall=recall))

    for seed in SEEDS:
        for k in keys:
            m = motif[(seed, k[0], k[1], k[2])]
            add("motif_alone", seed, k, m)
            for arm in ("latent", "shuffled", "supervised", "rules"):
                add(f"{arm}_alone", seed, k, extra[arm][seed][k])
                add(f"motif_plus_{arm}", seed, k, fused(m, extra[arm][seed][k], frozen["arms"][arm]["fusion_weight"], rows[k]["visible"]))
    df = pd.DataFrame(records)
    df.to_csv(OUT / "predictions.csv", index=False)
    pd.DataFrame(train_logs).to_csv(OUT / "training.csv", index=False)
    pd.DataFrame(reps).to_csv(OUT / "representation_diagnostics.csv", index=False)
    saved = pd.read_csv(BASE / "results" / "partial_predictions.csv")
    check = df[df.arm == "motif_alone"].merge(saved, on=["seed", "path", "group", "draw", "condition"], suffixes=("_new", "_old"), validate="one_to_one")
    (OUT / "checks.json").write_text(json.dumps(dict(
        prediction_rows=len(df), development_pathways=int(df.path.nunique()), reserved_predictions=0,
        motif_alone_rows_matching_saved_partial=int((check.hits_new == check.hits_old).sum()), motif_alone_rows=len(check),
        trainable_parameters=params, frozen_configuration=frozen["arms"]), indent=2))
    print("stage_b complete:", len(df), "prediction rows", flush=True)


# ----------------------------------------------------------------------------
# analyze: prespecified contrasts and decision
# ----------------------------------------------------------------------------
def analyze():
    d = pd.read_csv(OUT / "predictions.csv")
    assert d.path.nunique() == 134 and not d.duplicated(["arm", "seed", "path", "draw", "condition"]).any()
    assert np.allclose(d.recall, d.hits / d.hidden)
    paths = d.groupby(["condition", "arm", "path", "group"], as_index=False).recall.mean()
    seeds = d.groupby(["condition", "arm", "seed"], as_index=False).agg(recall=("recall", "mean"), hits=("hits", "sum"), hidden=("hidden", "sum"))
    summary, contrasts = [], []
    for (cond, arm), g in paths.groupby(["condition", "arm"]):
        stats = interval(g.recall, g.group)
        s = seeds[(seeds.condition == cond) & (seeds.arm == arm)]
        summary.append(dict(condition=cond, arm=arm, recall=stats.pop("difference"), **stats, seed_min=s.recall.min(), seed_max=s.recall.max(),
                            hits_min=int(s.hits.min()), hits_max=int(s.hits.max()), hidden=int(s.hidden.iloc[0])))
    pairs = [("motif_plus_latent", "motif_alone"), ("motif_plus_latent", "motif_plus_shuffled"), ("motif_plus_latent", "motif_plus_supervised"),
             ("motif_plus_latent", "motif_plus_rules"), ("motif_plus_shuffled", "motif_alone"), ("motif_plus_supervised", "motif_alone"),
             ("motif_plus_rules", "motif_alone"), ("latent_alone", "shuffled_alone"), ("latent_alone", "supervised_alone"), ("latent_alone", "rules_alone")]
    for cond, g in paths.groupby("condition"):
        wide = g.pivot(index=["path", "group"], columns="arm", values="recall")
        for a, b in pairs:
            contrasts.append(dict(condition=cond, left=a, right=b, **interval(wide[a] - wide[b], wide.index.get_level_values("group"))))
    ct = pd.DataFrame(contrasts)
    pd.DataFrame(summary).to_csv(OUT / "summary.csv", index=False)
    ct.to_csv(OUT / "contrasts.csv", index=False)
    seeds.to_csv(OUT / "seeds.csv", index=False)

    def row(cond, a, b):
        return ct[(ct.condition == cond) & (ct.left == a) & (ct.right == b)].iloc[0]

    primary = row("hard", "motif_plus_latent", "motif_alone")
    mechanism = row("hard", "motif_plus_latent", "motif_plus_shuffled")
    clean = row("clean", "motif_plus_latent", "motif_alone")
    # Delivery check: how often top-20 hit counts change, against seed-to-seed change in MOTIF alone.
    hard = d[d.condition == "hard"].pivot_table(index=["seed", "path", "draw"], columns="arm", values="hits")
    changed = float((hard.motif_plus_latent != hard.motif_alone).mean())
    ms = d[(d.condition == "hard") & (d.arm == "motif_alone")].pivot_table(index=["path", "draw"], columns="seed", values="hits")
    seed_change = float(np.mean([(ms[a] != ms[b]).mean() for a, b in itertools.combinations(SEEDS, 2)]))
    # Target-information check: final training loss, aligned versus shuffled targets.
    logs = pd.read_csv(OUT / "training.csv")
    last = logs.sort_values("passes").groupby(["arm", "seed"]).tail(1)
    loss = {a: float(last[last.arm == a].main_loss.mean()) for a in ("latent", "shuffled")}
    smallest = CONF["smallest_worthwhile_gain"]
    advance = bool(primary.difference >= smallest and primary.low > 0 and mechanism.low > 0 and clean.difference > -0.01)
    if advance:
        outcome = "advance"
    elif primary.difference > 0 and mechanism.low > 0:
        outcome = "inconclusive"
    else:
        outcome = "negative"
    decision = dict(
        primary=dict(difference=float(primary.difference), low=float(primary.low), high=float(primary.high)),
        mechanism=dict(difference=float(mechanism.difference), low=float(mechanism.low), high=float(mechanism.high)),
        clean_guardrail=dict(difference=float(clean.difference), low=float(clean.low), high=float(clean.high)),
        primary_gain_at_least_one_point=bool(primary.difference >= smallest), primary_interval_above_zero=bool(primary.low > 0),
        mechanism_interval_above_zero=bool(mechanism.low > 0), clean_drop_less_than_one_point=bool(clean.difference > -0.01),
        delivery_check=dict(share_of_hard_queries_with_changed_hits=changed, seed_to_seed_share_motif_alone=seed_change),
        target_information_check=dict(final_latent_loss_aligned=loss["latent"], final_latent_loss_shuffled=loss["shuffled"]),
        representation_diagnostics="Descriptive only; see representation_diagnostics.csv.",
        outcome=outcome, advance=advance,
        note="Exploratory development result under the prespecified protocol. Reserved pathways were not scored.")
    (OUT / "decision.json").write_text(json.dumps(decision, indent=2))
    table = pd.DataFrame(summary).pivot(index="arm", columns="condition", values="recall").mul(100).round(3)
    print(table.to_string())
    print(ct.assign(difference=ct.difference * 100, low=ct.low * 100, high=ct.high * 100).round(3).to_string(index=False))
    print(json.dumps(decision, indent=2))


if __name__ == "__main__":
    {"prepare": prepare, "replay": replay, "bank": bank, "stage_a": stage_a, "stage_b": stage_b, "analyze": analyze}[ARGS.command]()
