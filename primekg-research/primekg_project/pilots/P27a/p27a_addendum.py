"""P27a addendum 1: which path evidence carries the gain? Descriptive; no decision depends on it.

Three reduced versions of the evidence-by-supplied-protein arm, each refitted with the P27a recipe and nesting:
  evidence_molecular  types P, PP, F, PF, FP: interactions and molecular function only
  evidence_pathway    types M, PM, MP: recorded membership of other visible pathways only
  evidence_untyped    the eight degree-weighted counts added into one number per (candidate, supplied protein)
Each is refitted from scratch; nothing is removed from an already trained model.

Commands: fit, analyze.   Usage: python p27a_addendum.py --base /path/to/motif_stage3 COMMAND
"""
from pathlib import Path
import sys
import time
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
COMMAND = sys.argv[-1]
_argv, sys.argv = sys.argv, ["p27a.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P))
import p27a as A  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

COLUMNS = {"evidence_molecular": [0, 1, 2, 4, 5], "evidence_pathway": [3, 6, 7]}
ARMS = ["evidence_molecular", "evidence_pathway", "evidence_untyped"]
assert [A.TYPES[i] for i in COLUMNS["evidence_molecular"]] == ["P", "PP", "F", "PF", "FP"] and [A.TYPES[i] for i in COLUMNS["evidence_pathway"]] == ["M", "PM", "MP"]


def table(rec, arm):
    raw = rec["evidence"].astype(np.float64)
    if arm == "evidence_untyped":
        return A.scale(raw.sum(-1, keepdims=True))
    return A.scale(raw[:, :, COLUMNS[arm]])


def _fit_one(job):
    arm, o, k = job
    torch.set_num_threads(1)
    xs, es, ys = [], [], []
    for rec in A.training_records(o):
        x, y, _ = A.S.features(rec, A.BASE_SOURCES, False, k)
        xs.append(x)
        es.append(table(rec, arm))
        ys.append(y)
    predict = A.fit_evidence(xs, es, ys, A.SEEDS[k])
    out = []
    for kind, recs in (("hard", A._REC[(o,)]), ("clean", A._CLEAN[o])):
        for rec in recs:
            out.append(A._row(arm, kind, o, k, rec, predict(A.S.features(rec, A.BASE_SOURCES, False, k)[0], table(rec, arm))))
    return out


def fit():
    A.load_all()
    jobs, records, start = [(arm, o, k) for arm in ARMS for o in range(5) for k in range(len(A.SEEDS))], [], time.monotonic()
    with ProcessPoolExecutor(max_workers=2) as ex:
        for i, out in enumerate(ex.map(_fit_one, jobs)):
            records += out
            if (i + 1) % 15 == 0:
                print("fits", i + 1, "of", len(jobs), round(time.monotonic() - start), "s", flush=True)
    pd.DataFrame(records).to_csv(A.OUT / "addendum1_scores.csv.gz", index=False)


def analyze():
    d = pd.concat([pd.read_csv(A.OUT / "scores.csv.gz"), pd.read_csv(A.OUT / "addendum1_scores.csv.gz")])
    assert d.path.nunique() == 746 and not d.duplicated(["arm", "input", "seed", "path", "draw"]).any()
    pick = lambda arm, kind: d[(d.arm == arm) & (d.input == kind)]  # noqa: E731
    rows = []
    for kind in ("hard", "clean"):
        for arm in ARMS:
            rows.append(dict(input=kind, left=arm, right="baseline", recall=A.p24.estimate(pick(arm, kind))["difference"], **A.p24.contrast(pick(arm, kind), pick("baseline", kind))))
            rows.append(dict(input=kind, left="evidence_by_clue", right=arm, recall=A.p24.estimate(pick(arm, kind))["difference"], **A.p24.contrast(pick("evidence_by_clue", kind), pick(arm, kind))))
        rows.append(dict(input=kind, left="evidence_molecular", right="evidence_pathway", recall=np.nan, **A.p24.contrast(pick("evidence_molecular", kind), pick("evidence_pathway", kind))))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT / "addendum1_contrasts.csv", index=False)
    print(out.assign(recall=out.recall * 100, difference=out.difference * 100, low=out.low * 100, high=out.high * 100).round(2).to_string(index=False))


if __name__ == "__main__":
    {"fit": fit, "analyze": analyze}[COMMAND]()
