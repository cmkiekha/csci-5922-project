"""P39b: five-fold confirmation of P39's candidate-message network, with message controls.

Uses the delivered P38 and P39 modules unedited (reference pipeline, input construction, model, loss).
See EXPERIMENT_PLAN.md.

    python p39b.py <package> nets              ten three-fold networks; recorded one- and two-fold networks copied in
    python p39b.py <package> combiners         recorded one-fold scorers copied in; ten two-fold scorers fitted
    python p39b.py <package> outer <fold>      inputs, 9 fits and scoring for one outer fold
    python p39b.py <package> analyse           gates, contrasts and decision
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import multiprocessing
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOTS = HERE.parent
PACKAGE = Path(sys.argv[1]).resolve()
SHARED = PACKAGE / "cache" / "p39b"
STAGE = sys.argv[2]
OUTER = int(sys.argv[3]) if STAGE == "outer" else 0
WORK = SHARED / f"outer{OUTER}"
os.environ["P38_WORK"], os.environ["P39_WORK"] = str(SHARED), str(WORK)
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

sys.path[:0] = [str(PILOTS / "P39/received/code/pilots/P39"), str(PILOTS / "P38/received/code/pilots/P38"),
                str(PILOTS / "P35"), str(PILOTS / "P37"), str(PACKAGE)]
# P35/omission.py imports a module named `analyse`; in this repository that name would resolve to
# pilots/P33/analyse.py. Loading P35's own file under that name first lets the delivered code run unedited.
_spec = importlib.util.spec_from_file_location("analyse", PILOTS / "P35" / "analyse.py")
sys.modules["analyse"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["analyse"])

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch.nn import functional as F  # noqa: E402

import support_fit as ref  # noqa: E402  (P38: reference pipeline)
import context39  # noqa: E402  (P39: paths; points ref at its own folders)

FOLDS = (0, 1, 2, 3, 4)
context39.OUTER, context39.INNER = OUTER, tuple(f for f in FOLDS if f != OUTER)
ref.MODELS, ref.ROOT, ref.INNER = SHARED / "models", SHARED, FOLDS  # reference components are shared by all outer folds
import graphs39  # noqa: E402  (P39: inputs; copies OUTER, INNER and ROOT from context39 on import)
import joint39  # noqa: E402  (P39: model and batching)

B, P, data = ref.B, ref.P, ref.data
SEEDS, HOWS, REFERENCE_SEED = (11, 17, 31), ("real", "off", "random"), 11
RESULTS = HERE / "results"


def fit_triple(held: tuple[int, ...]) -> None:
    """A network that holds out three folds, by the package's own fine-tuning routine."""
    dest = ref.model_path("net", held)
    if dest.exists():
        return
    kg, motif = data.load(), B.load_backbone("motif")
    paths = [u for u in sorted(kg.train) if kg.folds[int(u)] not in held]
    net, _ = B.fine_tune("motif", REFERENCE_SEED, lambda draw: [P.build_row(kg, {"motif": motif}, u, draw, "hard", held) for u in paths])
    ref.save(net.state_dict(), dest)
    print("fitted network", ref.key(held), len(paths), "pathways", flush=True)


def nets() -> None:
    (SHARED / "models").mkdir(parents=True, exist_ok=True)
    for size in (1, 2):
        for held in itertools.combinations(FOLDS, size):
            dest = ref.model_path("net", held)
            if not dest.exists():
                shutil.copyfile(P.model_file("motif", "partial", held, REFERENCE_SEED), dest)
    with multiprocessing.get_context("fork").Pool(2) as pool:
        pool.map(fit_triple, list(itertools.combinations(FOLDS, 3)), chunksize=1)


def fit_pair_combiner(held: tuple[int, ...]) -> None:
    """The scorer for a two-fold reference, from scores of networks that hold out a third fold."""
    if ref.model_path("combiner", held).exists():
        return
    others = [f for f in FOLDS if f not in held]
    for block in others:
        ref.scorer_block(tuple(sorted((*held, block))), block)
    ref.fit_combiner(held)
    for block in others:
        (SHARED / "blocks" / f"combiner_{ref.key(tuple(sorted((*held, block))))}_on{block}.pt").unlink()
    print("fitted scorer", ref.key(held), flush=True)


def combiners() -> None:
    recorded = torch.load(PACKAGE / "cache/p33/scorers.pt", map_location="cpu", weights_only=False)
    for fold in FOLDS:
        dest = ref.model_path("combiner", (fold,))
        if not dest.exists():
            ref.save(recorded[(fold, REFERENCE_SEED)], dest)
    with multiprocessing.get_context("fork").Pool(2) as pool:
        pool.map(fit_pair_combiner, list(itertools.combinations(FOLDS, 2)), chunksize=1)


def changed(row: dict, how: str) -> dict:
    """The same query with its neighbour lists left alone, emptied, or pointed at random other candidates."""
    if how == "real":
        return row
    if how == "off":
        return dict(row, w=np.zeros_like(row["w"]))
    rng = np.random.default_rng([3999, row["path"], row["draw"], ("hard", "clean", "omit4", "omit3").index(row["condition"])])
    step = rng.integers(1, 256, size=row["idx"].shape)
    return dict(row, idx=((np.arange(256)[:, None, None] + step) % 256).astype(row["idx"].dtype))  # never the candidate itself


def train(rows: list[dict], seed: int, how: str) -> dict:
    """P39's training loop (joint39.fit, plain version) with the neighbour lists passed through `changed`."""
    torch.set_num_threads(1)
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = joint39.JointRanker()
    opt = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.0001)
    trace = []
    for _ in range(15):
        order, total = rng.permutation(len(rows)), 0.
        for start in range(0, len(rows), 16):
            subset = [rows[j] for j in order[start:start + 16]]
            batch = joint39.collate([changed(r, how) for r in subset])
            pairs = torch.tensor(np.stack([r["pairs"] for r in subset]), dtype=torch.long)
            scores = model(batch, "disabled")
            ids = torch.arange(len(subset))[:, None]
            loss = F.softplus(scores[ids, pairs[:, 1]] - scores[ids, pairs[:, 0]]).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += float(loss.detach()) * len(subset)
        trace.append(total / len(rows))
    assert np.isfinite(trace).all()
    return dict(state=model.state_dict(), seed=seed, how=how, loss=trace, n=len(rows))


def gate_same_as_delivered(rows: list[dict]) -> float:
    """Gate 1: on the same rows, `train` with real messages returns the weights of the delivered joint39.fit."""
    scratch = WORK / "gate1"
    scratch.mkdir(parents=True, exist_ok=True)
    kept_rows, kept_models = joint39.read_rows, joint39.MODELS
    joint39.read_rows, joint39.MODELS = (lambda blocks: rows), scratch
    try:
        joint39.fit(11, "disabled")
    finally:
        joint39.read_rows, joint39.MODELS = kept_rows, kept_models
    theirs = torch.load(scratch / "joint39_disabled_11.pt", weights_only=True)["state"]
    mine = train(rows, 11, "real")["state"]
    shutil.rmtree(scratch)
    return max(float((theirs[k] - mine[k]).abs().max()) for k in theirs)


def _shard(job: tuple[int, int]) -> None:
    graphs39.build_shard(*job)


def _fit(job: tuple[int, str]) -> None:
    seed, how = job
    dest = RESULTS / "models" / f"outer{OUTER}_{how}_{seed}.pt"
    if not dest.exists():
        ref.save(train(_TRAIN, seed, how), dest)
        print("fitted ranker", OUTER, how, seed, flush=True)


_TRAIN: list[dict] = []


def outer() -> None:
    global _TRAIN
    done = RESULTS / f"queries_outer{OUTER}.csv.gz"
    if done.exists():
        return
    (RESULTS / "models").mkdir(parents=True, exist_ok=True)
    fork = multiprocessing.get_context("fork")
    with fork.Pool(2) as pool:
        pool.map(_shard, [(block, part) for block in (*context39.INNER, OUTER) for part in range(5)], chunksize=1)
    _TRAIN = [r for r in graphs39.read_rows(context39.INNER) if r["pairs"] is not None]
    gate = gate_same_as_delivered(_TRAIN[:96]) if OUTER == 0 else None
    if gate is not None:
        (RESULTS / "gate1.json").write_text(json.dumps(dict(largest_weight_difference_from_delivered_fit=gate, rows=96, passes=15)) + "\n")
        assert gate == 0.0, gate
    with fork.Pool(2) as pool:
        pool.map(_fit, [(seed, how) for how in HOWS for seed in SEEDS], chunksize=1)
    usable, _TRAIN = len(_TRAIN), []
    kg, test = data.load(), graphs39.read_rows((OUTER,))
    models = {}
    for how in HOWS:
        for seed in SEEDS:
            model = joint39.JointRanker()
            model.load_state_dict(torch.load(RESULTS / "models" / f"outer{OUTER}_{how}_{seed}.pt", weights_only=True)["state"])
            models[how, seed] = model.eval()
    records = []
    with torch.no_grad():
        for start in range(0, len(test), 16):
            chunk = test[start:start + 16]
            scored = {("current", 0): np.stack([r["base"] for r in chunk])}
            batches = {how: joint39.collate([changed(r, how) for r in chunk]) for how in HOWS}
            for (how, seed), model in models.items():
                scored[how, seed] = model(batches[how], "disabled").numpy()
                if how == "real":
                    scored["real_scored_with_messages_off", seed] = model(batches["off"], "disabled").numpy()
            for (arm, seed), block in scored.items():
                for r, score in zip(chunk, block):
                    pool = r["pool"].astype(int)
                    order = np.lexsort((kg.tie[pool], -score.astype("float64")))
                    records.append(dict(fold=OUTER, path=r["path"], group=r["group"], condition=r["condition"], draw=r["draw"],
                                        arm=arm, seed=seed, den=r["den"], hits=int(r["y"][order[:20]].sum())))
    pd.DataFrame(records).to_csv(done, index=False)
    (RESULTS / f"outer{OUTER}.json").write_text(json.dumps(dict(fold=OUTER, usable_training_queries=usable, test_queries=len(test))) + "\n")
    shutil.rmtree(WORK / "inputs")
    print("outer fold", OUTER, "done", flush=True)


def interval(d: pd.Series, groups: pd.Series) -> list[float]:
    sums, counts = d.groupby(groups).sum().to_numpy(), d.groupby(groups).size().to_numpy()
    idx = np.random.default_rng(20261119).integers(len(sums), size=(5000, len(sums)))
    return [round(float(v), 3) for v in (d.mean(), *np.quantile(sums[idx].sum(1) / counts[idx].sum(1), [0.025, 0.975]))]


def analyse() -> None:
    table = pd.concat([pd.read_csv(RESULTS / f"queries_outer{f}.csv.gz") for f in FOLDS], ignore_index=True)
    table["recall"] = 100 * table.hits / table.den
    ordinary = table[table.condition.isin(["hard", "clean"])]
    # gate 2: the frozen scores are the project's recorded seed-11 system
    recorded = pd.read_csv(PACKAGE / "results/recorded/crossval_strict_rows.csv.gz")
    recorded = recorded[(recorded.arm == "motif_rules_evidence_256") & (recorded.seed == REFERENCE_SEED)]
    both = ordinary[ordinary.arm == "current"].merge(recorded, on=["path", "draw", "condition"], suffixes=("", "_recorded"), validate="one_to_one")
    # gate 3: complete folds
    counts = ordinary.groupby(["fold", "arm"]).agg(pathways=("path", "nunique"), rows=("hits", "size"))
    complete = bool(((counts.rows == counts.pathways * 8 * np.where(counts.index.get_level_values("arm") == "current", 1, 3))).all()
                    and ordinary.path.nunique() == 746)
    gates = dict(gate1=json.loads((RESULTS / "gate1.json").read_text()), gate2=dict(rows=len(both), equal_hit_counts=int((both.hits == both.hits_recorded).sum())),
                 gate3=dict(complete=complete, pathways=int(ordinary.path.nunique()), groups=int(ordinary.group.nunique())))
    (RESULTS / "gates.json").write_text(json.dumps(gates, indent=2) + "\n")
    assert complete and gates["gate1"]["largest_weight_difference_from_delivered_fit"] == 0.0
    wide = table.groupby(["condition", "path", "group", "arm"]).recall.mean().unstack("arm")
    pairs = [("real", "current"), ("real", "off"), ("real", "random"), ("off", "current"), ("random", "current"),
             ("real_scored_with_messages_off", "current"), ("real", "real_scored_with_messages_off")]
    rows, levels = [], []
    for condition in ("hard", "clean", "omit4", "omit3"):
        part = wide.loc[condition].reset_index()
        levels += [dict(condition=condition, arm=arm, recall=round(float(part[arm].mean()), 3)) for arm in wide.columns]
        for left, right in pairs:
            estimate, low, high = interval(part[left] - part[right], part["group"])
            rows.append(dict(condition=condition, left=left, right=right, estimate=estimate, low=low, high=high))
    contrasts = pd.DataFrame(rows)
    contrasts.to_csv(RESULTS / "contrasts.csv", index=False)
    pd.DataFrame(levels).to_csv(RESULTS / "summary.csv", index=False)
    by_seed = table[table.arm != "current"].groupby(["condition", "arm", "seed", "path"]).recall.mean().groupby(["condition", "arm", "seed"]).mean().round(3)
    by_seed.reset_index().to_csv(RESULTS / "by_seed.csv", index=False)
    by_fold = table.groupby(["condition", "fold", "arm", "path"]).recall.mean().groupby(["condition", "fold", "arm"]).mean().round(3)
    by_fold.reset_index().to_csv(RESULTS / "by_fold.csv", index=False)
    get = lambda c, a, b: contrasts[(contrasts.condition == c) & (contrasts.left == a) & (contrasts.right == b)].iloc[0]  # noqa: E731
    decision = dict(primary_supported=bool(get("hard", "real", "current").low > 0 and get("clean", "real", "current").low > -0.5),
                    attributed_to_messages=bool(get("hard", "real", "off").low > 0),
                    attributed_to_biological_relations=bool(get("hard", "real", "random").low > 0))
    (RESULTS / "decision.json").write_text(json.dumps(decision, indent=2) + "\n")
    print(json.dumps(gates), json.dumps(decision))
    print(contrasts[contrasts.condition.isin(["hard", "clean"])].to_string(index=False))


if __name__ == "__main__":
    dict(nets=nets, combiners=combiners, outer=outer, analyse=analyse)[STAGE]()
