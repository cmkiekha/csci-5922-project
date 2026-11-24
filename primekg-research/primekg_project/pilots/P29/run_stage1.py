"""P29 stages 1 and 2: fit and evaluate the new arms on graphs prepared once (AMENDMENT_1.md governs).

The models are this pilot's own (models.py, unchanged). The loss, the ranking rule and the interval are imported
from run_p29.py, unchanged. The fitting loop follows run_p29.fit line for line, with the budget of amendment 1:
training draws 20 and 21, 8 passes, 4 queries per optimiser step.

Commands:
  fit      one job per outer fold and seed: frozen P27a (`baseline`), then each new arm of the stage
  analyze  declared contrasts on Recall@20, hard and clean input
Usage: python run_stage1.py fit --cache /path/to/p29_cache/stage1 --stage 1
       python run_stage1.py analyze --stage 1
No development or reserved pathway is read. The exchanged-evidence arm reuses the shared graphs in donor order,
which is what run_p29.prepare builds. The separate-copies arm needs graphs that stage 1 does not prepare.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from models import make_model, n_parameters
from run_p29 import interval, ordered, pair_loss

HERE = Path(__file__).resolve().parent
SEEDS, PASSES, PER_STEP = (11, 17, 31), 8, 4
STAGE_ARMS = {1: ("summary", "shared"), 2: ("scrambled",)}
_CTX: dict = {}


def graph_tensors(d: dict) -> dict:
    as_long = lambda k: torch.from_numpy(d[k].astype(np.int64))  # noqa: E731
    x = np.concatenate([d["flags"].astype(np.float32), d["mass"].astype(np.float32)[:, None]], 1)
    return dict(x=torch.from_numpy(x), src=as_long("src"), dst=as_long("dst"), role=as_long("role"), clues=as_long("clues"), target=as_long("target"),
                facts=as_long("facts"), fact_group=as_long("fact_group"), n=len(d["target"]))


def inputs(d: dict, k: int, arm: str, mu: np.ndarray, sd: np.ndarray) -> tuple[dict | None, torch.Tensor, torch.Tensor, np.ndarray]:
    """Graph, standardised features, standardised frozen score, and the donor order (identity unless exchanged)."""
    donor = d["donors"] if arm == "scrambled" else np.arange(len(d["candidate_ids"]))
    if arm == "scrambled":
        assert not np.any(donor == np.arange(len(donor))) and len(set(donor.tolist())) == len(donor), "exchange is not a derangement"
    x = (np.column_stack([d["base_features"][k], d["descriptors"][donor]]) - mu) / sd
    score = d["baseline_scores"][k]
    ref = (score - score.mean()) / max(float(score.std()), 1e-8)
    return (None if arm == "summary" else graph_tensors(d)), torch.tensor(x, dtype=torch.float32), torch.tensor(ref, dtype=torch.float32), donor


def residual(model: torch.nn.Module, arm: str, b: dict | None, x: torch.Tensor, donor: np.ndarray) -> torch.Tensor:
    if arm == "scrambled":  # candidate i reads the graph of donor[i], as in run_p29.prepare
        return model.head(torch.cat([model.encode(b)[torch.from_numpy(donor)], x], 1)).squeeze(1)
    return model(b, x)


def fit_job(job: tuple[int, int, tuple[str, ...]]) -> tuple[list[dict], list[dict]]:
    fold, k, arms = job
    seed, cache, out = SEEDS[k], _CTX["cache"], _CTX["out"]
    torch.set_num_threads(1)
    table = _CTX["queries"][_CTX["queries"].outer == fold]
    labels = np.load(cache / f"fold{fold}" / "labels.npz")
    load = lambda name: dict(np.load(cache / f"fold{fold}" / f"{name}.npz"))  # noqa: E731
    train = [(load(name), labels[name]) for name in table[table.split == "train"].name]
    total, squares, n = np.zeros(36), np.zeros(36), 0
    for d, _ in train:  # standardisation from training candidates only, as run_p29.train_scaling
        x = np.column_stack([d["base_features"][k], d["descriptors"]]).astype(float)
        total, squares, n = total + x.sum(0), squares + (x * x).sum(0), n + len(x)
    mu = total / n
    sd = np.sqrt(np.maximum(squares / n - mu * mu, 0)) + 1e-6
    rows, fits, saved = [], [], {}

    def evaluate(arm: str, model: torch.nn.Module | None) -> None:
        for kind in ("hard", "clean"):
            for q in table[table.split == kind].itertuples():
                d, y = load(q.name), labels[q.name]
                b, x, ref, donor = inputs(d, k, "summary" if model is None else arm, mu, sd)
                score = ref.numpy().astype(float)
                if model is not None:
                    with torch.no_grad():
                        score = score + residual(model, arm, b, x, donor).numpy().astype(float)
                hit = int(y[ordered(score, d["tie"])[:20]].sum())
                assert 0 < q.hidden and hit <= q.hidden
                saved[f"{arm}|{kind}|{q.path}|{q.draw}"] = score
                rows.append(dict(arm=arm, input=kind, fold=fold, seed=seed, path=q.path, group=q.group, draw=q.draw, hits=hit, hidden=q.hidden, recall=hit / q.hidden))

    evaluate("baseline", None)
    for arm in arms:
        start, model = time.perf_counter(), make_model(arm, seed)
        opt = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.0001)
        rng, by_pass, skipped, used = np.random.default_rng(seed), [], 0, 0
        for _ in range(PASSES):
            model.train()
            pending, losses = 0, []
            opt.zero_grad(set_to_none=True)
            for i in rng.permutation(len(train)):
                d, y = train[int(i)]
                y = torch.from_numpy(y)
                if not y.any() or not (~y).any():
                    skipped += 1
                    continue
                b, x, ref, donor = inputs(d, k, arm, mu, sd)
                loss = pair_loss(ref + residual(model, arm, b, x, donor), y)
                if not torch.isfinite(loss):
                    raise FloatingPointError("non-finite loss")
                (loss / PER_STEP).backward()
                pending, used = pending + 1, used + 1
                losses.append(float(loss.detach()))
                if pending == PER_STEP:
                    opt.step()
                    opt.zero_grad(set_to_none=True)
                    pending = 0
            if pending:
                for p in model.parameters():
                    if p.grad is not None:
                        p.grad.mul_(PER_STEP / pending)
                opt.step()
                opt.zero_grad(set_to_none=True)
            by_pass.append(float(np.mean(losses)))
        model.eval()
        torch.save(dict(state=model.state_dict(), mu=mu, sd=sd, arm=arm, seed=seed, fold=fold), out / "checkpoints" / f"{arm}_fold{fold}_seed{seed}.pt")
        evaluate(arm, model)
        fits.append(dict(arm=arm, fold=fold, seed=seed, parameters=n_parameters(model), seconds=round(time.perf_counter() - start, 1), training_queries=len(train), query_steps=used,
                         skipped=skipped, loss_by_pass=by_pass))
    np.savez_compressed(out / "scores" / f"fold{fold}_seed{seed}.npz", **saved)
    return rows, fits


def fit(cache: Path, stage: int) -> None:
    out = HERE / "results" / f"stage{stage}"
    if (out / "query_scores.csv.gz").exists():
        raise SystemExit("Results for this stage exist and are not overwritten.")
    manifest = json.loads((cache / "manifest.json").read_text())
    sha = lambda name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()  # noqa: E731
    assert manifest["complete"] and manifest["policy"] == "strict-v1" and manifest["amendment_sha256"] == sha("AMENDMENT_1.md") and manifest["protocol_sha256"] == sha("EXPERIMENT_PLAN.md")
    assert all(manifest["code_sha256"][n] == sha(n) for n in ("evidence_graph.py", "models.py")), "model or graph code changed after the graphs were prepared"
    assert json.loads((HERE / "results" / "software_checks.json").read_text())["passed"]
    (out / "scores").mkdir(parents=True, exist_ok=True)
    (out / "checkpoints").mkdir(exist_ok=True)
    _CTX.update(cache=cache, out=out, queries=pd.read_csv(cache / "queries.csv"))
    start, rows, fits = time.monotonic(), [], []
    jobs = [(fold, k, STAGE_ARMS[stage]) for k in range(3) for fold in range(5)]
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, (r, f) in enumerate(ex.map(fit_job, jobs)):
            rows += r
            fits += f
            print("jobs", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(rows).to_csv(out / "query_scores.csv.gz", index=False)
    (out / "fits.json").write_text(json.dumps(dict(stage=stage, passes=PASSES, queries_per_step=PER_STEP, train_draws=manifest["train_draws"], seconds=round(time.monotonic() - start),
                                                  code_sha256={n: sha(n) for n in ("run_stage1.py", "models.py", "evidence_graph.py", "run_p29.py")}, fits=fits), indent=2))


def analyze(stage: int) -> None:
    out = HERE / "results" / f"stage{stage}"
    d = pd.concat([pd.read_csv(HERE / "results" / f"stage{s}" / "query_scores.csv.gz") for s in range(1, stage + 1)]).drop_duplicates(["arm", "input", "fold", "seed", "path", "draw"])
    keys = ["input", "fold", "seed", "path", "group", "draw"]
    assert set(d.fold) == set(range(5)) and set(d.seed) == set(SEEDS) and not d.duplicated(["arm"] + keys).any()
    p = d.pivot(index=keys, columns="arm", values="recall")
    assert not p.isna().any().any()
    arms = [a for a in ("baseline", "summary", "shared", "unrolled", "scrambled") if a in p.columns]
    pairs = [(a, b) for a, b in (("shared", "baseline"), ("summary", "baseline"), ("shared", "summary"), ("shared", "unrolled"), ("shared", "scrambled"), ("scrambled", "baseline")) if a in arms and b in arms]
    summary = [dict(input=kind, arm=a, recall=float(p.xs(kind, level="input")[a].groupby(level="path").mean().mean()), hits=int(d[(d.input == kind) & (d.arm == a)].hits.sum())) for kind in ("hard", "clean") for a in arms]
    contrasts = []
    for kind in ("hard", "clean"):
        s = p.xs(kind, level="input")
        for a, b in pairs:
            v = (s[a] - s[b]).groupby(level=["path", "group"]).mean()  # a pathway's value: mean over its draws and seeds
            contrasts.append(dict(input=kind, left=a, right=b, **interval(v.values, v.index.get_level_values("group")), pathways=len(v),
                                  **{f"seed_{seed}": float((s[a] - s[b]).xs(seed, level="seed").groupby(level="path").mean().mean()) for seed in SEEDS}))
    pd.DataFrame(summary).to_csv(out / "summary.csv", index=False)
    con = pd.DataFrame(contrasts)
    con.to_csv(out / "contrasts.csv", index=False)
    get = lambda kind, a, b: con[(con.input == kind) & (con.left == a) & (con.right == b)].iloc[0]  # noqa: E731
    primary, clean = bool(get("hard", "shared", "baseline").low > 0), bool(get("clean", "shared", "baseline").low > -0.005)
    verdict = ("predictive screen passed at the stage-1 budget; attribution to shared structure is unresolved until stage 2" if primary and clean else
               "screen not passed at the stage-1 budget; no claim of equivalence and no claim that more training could not help")
    fits = json.loads((out / "fits.json").read_text())["fits"]
    loss = pd.DataFrame([dict(arm=f["arm"], **{f"pass_{i + 1}": v for i, v in enumerate(f["loss_by_pass"])}) for f in fits]).groupby("arm").mean().round(5)
    (out / "decision.json").write_text(json.dumps(dict(stage=stage, primary_passed=primary, clean_safeguard_passed=clean, verdict=verdict, confirmation=False,
                                                      mean_training_loss_by_pass=loss.to_dict("index"), fit_seconds_by_arm=pd.DataFrame(fits).groupby("arm").seconds.mean().round(0).to_dict(),
                                                      note="Development evidence on 746 training pathways with held-out folds. Reduced training budget (amendment 1). Reserved pathways not read."), indent=2))
    print(pd.DataFrame(summary).assign(recall=lambda t: (100 * t.recall).round(2)).to_string(index=False))
    show = con.copy()
    for c in ("difference", "low", "high", "seed_11", "seed_17", "seed_31"):
        show[c] = (100 * show[c]).round(2)
    print(show.to_string(index=False))
    print(verdict)
    print(loss.to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["fit", "analyze"])
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--stage", type=int, choices=[1, 2], required=True)
    args = ap.parse_args()
    fit(args.cache, args.stage) if args.command == "fit" else analyze(args.stage)
