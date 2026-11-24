"""Compare the replays made by replay_check.py with the delivered lists and with the project's record.

    python compare_replay.py <package> <replay directory>

The replay directory holds delivered_weights/ and recorded_weights/ (baseline replays) and
replay_cache/ (eval_<shard> files from shard replays). Writes results_check/replay.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
KEY = ["path", "draw", "condition", "seed"]


def weights(package: Path) -> dict:
    """Delivered ranker weights against the repository's recorded fold-0 system."""
    recorded_scorers = torch.load(package / "cache/p33/scorers.pt", map_location="cpu", weights_only=False)
    out = {}
    for seed in (11, 17, 31):
        recorded = torch.load(package / f"cache/models/motif_partial_held0_strict_seed{seed}.pt", map_location="cpu", weights_only=True)
        delivered = torch.load(HERE / f"reference_weights/outer0_motif_changed_{seed}.pt", map_location="cpu", weights_only=True)
        # scorer files hold NumPy arrays; their pickles were inspected and call only array and tensor constructors
        scorer = torch.load(HERE / f"reference_weights/scorer_{seed}.pt", map_location="cpu", weights_only=False)
        mine = recorded_scorers[(0, seed)]
        out[seed] = dict(
            network_tensors=len(delivered), network_weights=sum(v.numel() for v in delivered.values()),
            network_tensors_identical_to_record=sum(torch.equal(delivered[k], recorded[k]) for k in delivered),
            network_largest_difference=max(float((delivered[k] - recorded[k]).abs().max()) for k in delivered),
            network_mean_absolute_weight=float(torch.cat([recorded[k].flatten() for k in delivered]).abs().mean()),
            scorer_weights=sum(v.numel() for v in scorer["state"].values()),
            scorer_largest_difference=max(float((scorer["state"][k] - mine["state"][k]).abs().max()) for k in mine["state"]),
            scorer_largest_scaling_difference=max(float(np.abs(np.asarray(scorer[k]) - np.asarray(mine[k])).max()) for k in ("mu", "sd", "emu", "esd")))
    return out


def recall(frame: pd.DataFrame, column: str) -> dict:
    share = frame.assign(r=frame[column] / frame.den)
    return {c: round(float(100 * share[share.condition == c].groupby("path").r.mean().mean()), 3) for c in ("hard", "clean")}


def agreement(ours: np.ndarray, theirs: np.ndarray) -> dict:
    return dict(lists=len(ours), same_256_members=int((np.sort(ours, 1) == np.sort(theirs, 1)).all(1).sum()),
                same_order_at_all_256=int((ours == theirs).all(1).sum()),
                same_top_20=int((np.sort(ours[:, :20], 1) == np.sort(theirs[:, :20], 1)).all(1).sum()),
                same_order_in_top_20=int((ours[:, :20] == theirs[:, :20]).all(1).sum()))


def baseline(replays: Path, delivered: pd.DataFrame, lists: np.ndarray, audit: pd.DataFrame) -> dict:
    current, out = delivered[delivered.arm == "current"], {}
    for name in ("delivered_weights", "recorded_weights"):
        rows = pd.read_csv(replays / name / "replay_0.csv")
        mine = np.load(replays / name / "replay_0.npz")["ranking"]
        joined = rows.reset_index().merge(current.reset_index(), on=KEY, suffixes=("", "_delivered"), validate="one_to_one")
        with_audit = rows.merge(audit, on=KEY, validate="one_to_one")
        out[name] = dict(agreement(mine[joined["index"].to_numpy()], lists[joined["index_delivered"].to_numpy()]),
                         same_hits_as_delivered=int((joined.hits == joined.hits_delivered).sum()),
                         ordinary_lists=len(with_audit),
                         same_hits_as_project_record=int((with_audit.hits == with_audit.archived_hits).sum()),
                         same_hits_as_delivered_audit=int((with_audit.hits == with_audit.rebuilt_hits).sum()),
                         recall_at_20=recall(rows, "hits"))
    out["audit"] = dict(rows=len(audit), record_differs_from_reconstruction=int((audit.archived_hits != audit.rebuilt_hits).sum()),
                        record_recall=recall(audit, "archived_hits"), reconstruction_recall=recall(audit, "rebuilt_hits"))
    return out


def shards(cache: Path, delivered: pd.DataFrame, lists: np.ndarray) -> dict:
    done = sorted(int(f.stem.split("_")[1]) for f in cache.glob("eval_*.npz"))
    if not done:
        return dict(shards_replayed=[])
    rows = pd.concat([pd.read_csv(cache / f"eval_{c}.csv.gz") for c in done], ignore_index=True)
    mine = np.concatenate([np.load(cache / f"eval_{c}.npz")["ranking"] for c in done])
    joined = rows.reset_index().merge(delivered.reset_index(), on=KEY + ["arm"], suffixes=("", "_delivered"), validate="one_to_one")
    counts = [c for c in rows.columns if c not in KEY + ["arm", "group"]]
    out = dict(shards_replayed=done, pathways=int(rows.path.nunique()), lists=len(joined),
               every_count_column_equal=bool(all((joined[c] == joined[c + "_delivered"]).all() for c in counts)))
    for arm, part in joined.groupby("arm"):
        out[arm] = dict(agreement(mine[part["index"].to_numpy()], lists[part["index_delivered"].to_numpy()]),
                        same_hits=int((part.hits == part.hits_delivered).sum()),
                        recall_at_20_replayed=recall(part, "hits"), recall_at_20_delivered=recall(part, "hits_delivered"))
    return out


if __name__ == "__main__":
    package, replays = Path(sys.argv[1]), Path(sys.argv[2])
    delivered = pd.read_csv(HERE / "results/queries.csv.gz")
    lists = np.load(HERE / "results/rankings.npz")["ranking"]
    audit = pd.read_csv(HERE / "provenance/P35_reference_audit.csv.gz")
    report = dict(weights_against_record=weights(package), baseline_replay=baseline(replays, delivered, lists, audit),
                  shard_replay=shards(replays / "replay_cache", delivered, lists))
    (HERE / "results_check").mkdir(exist_ok=True)
    (HERE / "results_check/replay.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("baseline_replay", "shard_replay")}, indent=1))
