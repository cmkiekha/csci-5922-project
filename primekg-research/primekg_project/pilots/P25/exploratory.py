"""P25 exploratory follow-up. NOT prespecified: written after the Stage A results were seen.

It selects nothing and changes no decision. It asks two descriptive questions about the Stage A results,
on the same training pathways and the same out-of-fold scores:

  1. Which inputs to the fusion produce its gain?  (feature-subset fits, same fixed settings as Stage A)
  2. Why do the input-weighting rules cost so much when all five inputs are genuine?

Usage: python exploratory.py --base /path/to/motif_stage3
"""
from pathlib import Path
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor

P = Path(__file__).resolve().parent
_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--base", type=Path, required=True)
BASE = _parser.parse_args().base.resolve()
_argv, sys.argv = sys.argv, ["p25.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(P))
import p25  # noqa: E402
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

pk, SEEDS, OUT = p25.pk, p25.SEEDS, p25.OUT
contrast, estimate = p25.p24.contrast, p25.p24.estimate
SUBSETS = {"motif_only": [0, 1], "motif_rules": [0, 1, 2, 3, 4, 5], "motif_descriptors": [0, 1, 10, 11, 12]}


def fusion_sources():
    p25.FEATURE_SETS.update(SUBSETS)
    p25._TAB.update(p25.build_tables())
    jobs = [(m, s, k, fold) for m in ("linear_pairwise", "mlp_pairwise") for s in SUBSETS for k in range(len(SEEDS)) for fold in range(5)]
    records = []
    with ProcessPoolExecutor(max_workers=2) as ex:
        for out, _ in ex.map(p25._fusion_one, jobs):
            records += out
    new = pd.DataFrame(records)
    old = pd.read_csv(OUT / "fusion_scores.csv.gz")
    motif = old[old.method == "motif_alone"]
    rows = []
    for method in ("linear_pairwise", "mlp_pairwise"):
        for s in list(SUBSETS) + ["no_encoders", "full"]:
            g = new[(new.method == method) & (new.feature_set == s)] if s in SUBSETS else old[(old.method == method) & (old.feature_set == s)]
            ch = contrast(g, motif)
            rows.append(dict(method=method, features=s, recall=estimate(g)["difference"], gain_over_motif=ch["difference"], low=ch["low"], high=ch["high"]))
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "exploratory_fusion_sources.csv", index=False)
    print(tab.assign(recall=tab.recall * 100, gain_over_motif=tab.gain_over_motif * 100, low=tab.low * 100, high=tab.high * 100).round(2).to_string(index=False))


def input_diagnostics():
    feats = torch.load(p25.WORK / "features.pt", weights_only=False)
    rows, auc_rows = [], []
    for f in feats:
        for condition, block in (("hard", f), ("all_genuine", f["clean"])):
            if block is None:
                continue
            vis = np.flatnonzero(block["visible"])
            tie, y, den = pk.tie[block["pool"][vis]], block["target"][vis], block["den"]
            ranks = block["plausibility"].astype(float) + 1
            order = np.argsort(-ranks, kind="stable")  # position 0 = least plausible input
            base_scores = f["motif"] if condition == "hard" else block["five"]
            if f["draw"] in p25.CLEAN_DRAWS:
                lr = np.sort(np.log(ranks))
                auc_rows.append(dict(path=f["path"], group=f["group"], draw=f["draw"], has_substitute=int(condition == "hard"), worst_log_rank=lr[-1], gap_to_second=lr[-1] - lr[-2]))
            for k, seed in enumerate(SEEDS):
                base = p25.recall20(p25.zscore(base_scores[k][vis]), tie, y, den)[1]
                for position, i in enumerate(order):
                    rec = p25.recall20(p25.zscore(block["subsets"][i][k][vis]), tie, y, den)[1]
                    rows.append(dict(condition=condition, seed=seed, path=f["path"], group=f["group"], draw=f["draw"], position=position,
                                     is_substitute=bool(condition == "hard" and i == f["replaced"]), change=rec - base))
    d = pd.DataFrame(rows)
    out = {}

    def macro(g):
        return float(g.groupby(["seed", "path"]).change.mean().groupby(level="seed").mean().mean())

    # (a) what dropping one input does, by how implausible that input looks
    out["change_when_dropping_input_by_plausibility_position"] = {
        "note": "position 0 is the least plausible input, 4 the most plausible; change in Recall@20 in points versus the five-input score",
        "all_genuine": {int(p_): round(100 * macro(g), 3) for p_, g in d[d.condition == "all_genuine"].groupby("position")},
        "hard_genuine_inputs_only": {int(p_): round(100 * macro(g), 3) for p_, g in d[(d.condition == "hard") & ~d.is_substitute].groupby("position")},
        "hard_substituted_input": {int(p_): round(100 * macro(g), 3) for p_, g in d[(d.condition == "hard") & d.is_substitute].groupby("position")}}
    # (b) drop-least-plausible on hard input, split by whether it removed the substituted protein
    worst = d[(d.condition == "hard") & (d.position == 0)]
    out["drop_least_plausible_on_hard"] = {"removed_substitute": dict(share=float(worst.groupby(["path", "draw"]).is_substitute.first().mean()), change_points=round(100 * macro(worst[worst.is_substitute]), 3)),
                                           "removed_genuine": dict(change_points=round(100 * macro(worst[~worst.is_substitute]), 3))}
    # (c) can plausibility say WHETHER a substituted protein is present? (hard versus all-genuine version of the same queries)
    a = pd.DataFrame(auc_rows)
    out["is_a_substitute_present"] = dict(queries=int(len(a) / 2), auc_worst_log_rank=float(roc_auc_score(a.has_substitute, a.worst_log_rank)), auc_gap_to_second=float(roc_auc_score(a.has_substitute, a.gap_to_second)),
                                          median_worst_rank_hard=float(np.exp(a[a.has_substitute == 1].worst_log_rank.median())), median_worst_rank_all_genuine=float(np.exp(a[a.has_substitute == 0].worst_log_rank.median())),
                                          share_all_genuine_with_an_input_ranked_beyond_1000=float((np.exp(a[a.has_substitute == 0].worst_log_rank) > 1000).mean()))
    (OUT / "exploratory_input_diagnostics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def input_intervals():
    """Paired group-bootstrap intervals for the input findings, and a check that they are not an artefact of list construction."""
    feats = torch.load(p25.WORK / "features.pt", weights_only=False)
    rows = []
    for f in feats:
        for condition, block in (("hard", f), ("all_genuine", f["clean"])):
            if block is None:
                continue
            vis = np.flatnonzero(block["visible"])
            tie, y, den = pk.tie[block["pool"][vis]], block["target"][vis], block["den"]
            ranks = block["plausibility"].astype(float) + 1
            position = {int(i): p_ for p_, i in enumerate(np.argsort(-ranks, kind="stable"))}
            base = f["motif"] if condition == "hard" else block["five"]
            for k in range(len(SEEDS)):
                r0 = p25.recall20(base[k][vis], tie, y, den)[1]
                for i in range(5):
                    rows.append(dict(condition=condition, path=f["path"], group=f["group"], position=position[i], replaced=(i == f["replaced"]),
                                     change=p25.recall20(block["subsets"][i][k][vis], tie, y, den)[1] - r0))
    d = pd.DataFrame(rows)

    def est(g):
        v, grp = g.groupby("path").change.mean(), g.groupby("path").group.first()
        r = p25.interval(v.values, grp.loc[v.index].values)
        return {**{k: round(100 * r[k], 2) for k in ("difference", "low", "high")}, "pathways": int(len(v))}
    c, h = d[d.condition == "all_genuine"], d[d.condition == "hard"]
    out = {"all_genuine: drop the member the substitute replaced (the list was not built from it)": est(c[c.replaced]),
           "all_genuine: drop one of the other four": est(c[~c.replaced]),
           "all_genuine, other four only: drop the least plausible of the five": est(c[~c.replaced & (c.position == 0)]),
           "all_genuine, other four only: drop the most plausible of the five": est(c[~c.replaced & (c.position == 4)]),
           "hard: drop the substitute when it is the least plausible input": est(h[h.replaced & (h.position == 0)]),
           "hard: drop the substitute when it is NOT the least plausible input": est(h[h.replaced & (h.position > 0)]),
           "hard: drop the least plausible input when it is genuine": est(h[~h.replaced & (h.position == 0)]),
           "hard: drop a genuine input (any)": est(h[~h.replaced])}
    a = c[c.position == 0].groupby("path").change.mean() - c[c.position == 4].groupby("path").change.mean()
    r = p25.interval(a.values, c.groupby("path").group.first().loc[a.index].values)
    out["all_genuine: cost of dropping the least plausible minus cost of dropping the most plausible"] = {k: round(100 * r[k], 2) for k in ("difference", "low", "high")}
    (OUT / "exploratory_input_intervals.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def method_contrasts():
    """Paired contrasts between fusion methods on the full feature set."""
    fs = pd.read_csv(OUT / "fusion_scores.csv.gz")
    pick = lambda m: fs[(fs.method == m) & (fs.feature_set == "full")]  # noqa: E731
    pairs = [("linear_pairwise", "linear_pointwise"), ("gbdt_lambdarank", "gbdt_pointwise"), ("mlp_pairwise", "linear_pairwise"), ("mlp_pairwise", "gbdt_lambdarank")]
    tab = pd.DataFrame([dict(left=a_, right=b_, **contrast(pick(a_), pick(b_))) for a_, b_ in pairs])
    tab.to_csv(OUT / "exploratory_method_contrasts.csv", index=False)
    print(tab.assign(difference=tab.difference * 100, low=tab.low * 100, high=tab.high * 100).round(2).to_string(index=False))


if __name__ == "__main__":
    input_diagnostics()
    input_intervals()
    method_contrasts()
    fusion_sources()
