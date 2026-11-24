"""Check the recovered P37 package without training or importing PyTorch.

Validates source-archive hashes, stored ranking shape/uniqueness, summary metrics,
all grouped recall contrasts, and P37 baseline hits against the saved P35 audit.
It does not recompute network scores or biological labels from the raw graph.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd


def main():
    pilot = Path(__file__).resolve().parents[1]
    results = pilot / "results"
    verified = 0
    for rel, expected in json.loads((pilot / "provenance/P37_original_archive_SHA256.json").read_text()).items():
        assert hashlib.sha256((pilot / rel).read_bytes()).hexdigest() == expected, rel
        verified += 1
    original = json.loads((pilot / "provenance/P35_original_archive_SHA256.json").read_text())
    for path in (pilot / "reference_weights").glob("*.pt"):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == original[f"checkpoints/{path.name}"]
        verified += 1
    q = pd.read_csv(results / "queries.csv.gz")
    ranks = np.load(results / "rankings.npz", allow_pickle=False)["ranking"]
    assert ranks.shape == (19800, 256) and len(q) == 19800
    assert np.all(np.diff(np.sort(ranks, axis=1), axis=1) > 0)
    assert ranks.min() >= 0 and ranks.max() < 10849
    keys = ["path", "group", "draw", "condition", "seed", "arm"]
    assert not q.duplicated(keys).any()
    assert q.path.nunique() == 132 and q.group.nunique() == 88
    q["recall"] = 100 * q.hits / q.den
    q["coverage"] = 100 * q.retrieved / q.den
    q["ceiling"] = 100 * q.retrieved.clip(upper=20) / q.den
    metrics = ["recall", "coverage", "ceiling"]
    path = q.groupby(["path", "group", "condition", "arm"])[metrics].mean().reset_index()
    scores = path.groupby(["condition", "arm"])[metrics].mean().sort_index()
    saved = pd.read_csv(results / "scores.csv").set_index(["condition", "arm"]).sort_index()
    np.testing.assert_allclose(scores, saved[metrics], atol=1e-10, rtol=0)
    sys.path.insert(0, str(pilot))
    from p37_metrics import estimates
    contrasts = pd.read_csv(results / "contrasts.csv")
    checked = 0
    for row in contrasts[contrasts.metric == "recall"].itertuples():
        w = path[path.condition == row.condition].pivot(index=["path", "group"], columns="arm", values="recall")
        got = estimates(w[row.left] - w[row.right])
        np.testing.assert_allclose(got, [row.estimate, row.low, row.high], atol=1e-10, rtol=0)
        checked += 1
    audit = pd.read_csv(pilot / "provenance/P35_reference_audit.csv.gz")
    base = q[(q.arm == "current") & q.condition.isin(["hard", "clean"])]
    joined = base.merge(audit, on=["path", "group", "draw", "condition", "seed", "den"], validate="one_to_one")
    assert len(joined) == 3168 and (joined.hits == joined.rebuilt_hits).all()
    mismatches = int((joined.hits != joined.archived_hits).sum())
    assert mismatches == 112
    report = dict(archive_files_hash_verified=verified, ranked_lists_checked=len(q),
                  summary_cells_checked=int(scores.size), grouped_recall_contrasts_checked=checked,
                  baseline_hits_matching_P35_reconstruction=len(joined),
                  baseline_hits_different_from_historical_P31=mismatches,
                  model_fits_run=0, network_forward_passes_run=0,
                  scope="Stored-output verification; no claim of independent full model reproduction")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
