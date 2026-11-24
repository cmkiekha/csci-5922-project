"""P27b: a separate refit of one fold and one seed for the late and inside arms.

Why: the pipeline gate shows that the P27b training loop reproduces the committed MOTIF result when nothing is
added. It says nothing about the added parts (the rule scorer, the evidence reader, the entry into the node
state). This script refits two arms with a second implementation of everything that was new in P27b.

Written separately from p27b.py: the modules, the forward pass (messages summed edge by edge instead of by
sparse matrix product), the loss, the training loop and the top-20 count are all written here.
Shared with p27b.py: the input rows (its row builder, checked against the saved strict records by the
self-test), the pretrained checkpoint, and the definitions of folds, draws and seeds.

Fold 0 and seed 11 (the first of each), fixed before running. Criteria, also fixed before running:
  for each arm   hit counts equal the committed ones in at least 98% of rows, and
                 Recall@20 on the fold within 0.10 points of the committed value;
  across arms    inside minus late within 0.10 points of the committed difference.
Exact equality is not expected: the two implementations add floating-point numbers in a different order and
about 2,400 optimiser steps follow.

Usage: python refit_check.py --base /path/to/motif_stage3
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(sys.argv[sys.argv.index("--base") + 1]).resolve()
_argv, sys.argv = sys.argv, ["p27b.py", "--base", str(BASE), "analyze"]
sys.path.insert(0, str(HERE))
import p27b as B  # noqa: E402  (row builder and data definitions only)
sys.argv = _argv

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from torch import nn  # noqa: E402

FOLD_HELD, SEED, ARMS = 0, 11, ("joint_late", "joint_inside")
pk, core = B.pk, B.c


def edges(adj: list[torch.Tensor]) -> list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]:
    out = []
    for a in adj:
        a = a.to_sparse_coo().coalesce()
        out.append((a.indices()[0], a.indices()[1], a.values()))
    return out


def layer_step(layer: nn.Module, h: torch.Tensor, standing: torch.Tensor, rel: torch.Tensor,
               edge_lists: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]) -> torch.Tensor:
    relation = layer.relation_projection(rel)[0]
    update = standing.clone()
    for r, (dst, src, value) in enumerate(edge_lists):
        update = update.index_add(0, dst, h[src] * relation[r] * value[:, None])  # one message per edge
    out = F.linear(torch.cat([h, update], -1), layer.linear.weight, layer.linear.bias)
    if layer.layer_norm is not None:
        out = F.layer_norm(out, out.shape[-1:], layer.layer_norm.weight, layer.layer_norm.bias, layer.layer_norm.eps)
    if layer.activation is not None:
        out = layer.activation(out)
    return h + out


class Refit(nn.Module):
    def __init__(self, arm: str, seed: int) -> None:
        super().__init__()
        self.arm = arm
        self.motif = core.load_model()
        for p in self.motif.parameters():
            p.requires_grad_(False)
        for module in (*self.motif.entity_model.layers[4:], self.motif.entity_model.mlp):
            for p in module.parameters():
                p.requires_grad_(True)
        late = arm == "joint_late"
        torch.manual_seed(seed)  # same order of creation as the plan states: rule scorer, evidence reader, entry
        self.scorer_in = nn.Linear(4 + (16 if late else 0), 16)
        self.scorer_out = nn.Linear(16, 1)
        nn.init.zeros_(self.scorer_out.weight)
        nn.init.zeros_(self.scorer_out.bias)
        self.reader = nn.Linear(8, 8)
        if not late:
            self.entry = nn.Linear(16, 64, bias=False)
            nn.init.zeros_(self.entry.weight)
        self.centre, self.spread = torch.zeros(8), torch.ones(8)

    def summary(self, row: dict) -> torch.Tensor:
        seen = torch.relu(self.reader((torch.as_tensor(row["evidence"]) - self.centre) / self.spread))
        return torch.cat([seen.mean(1), seen.max(1).values], -1)

    def forward(self, row: dict) -> torch.Tensor:
        view, size = row["views"][0], len(row["pool"])
        shown = torch.as_tensor(np.flatnonzero(row["visible"]))
        rules, summary = torch.as_tensor(row["rules"]), self.summary(row)
        standing = view["boundary"]
        if self.arm == "joint_inside":
            add = torch.zeros_like(standing)
            add[6 + shown] = self.entry(summary)
            standing = standing + add
        h, edge_lists = view["h"], edges(view["adj"])
        for layer in self.motif.entity_model.layers[4:]:
            h = layer_step(layer, h, standing, view["rel"], edge_lists)
        query = view["rel"][0, 0].expand(size, -1)
        score = self.motif.entity_model.mlp(torch.cat([h[6:6 + size], query], -1)).squeeze(-1)
        extra = torch.zeros_like(score)
        extra[shown] = self.scorer_out(torch.relu(self.scorer_in(torch.cat([rules, summary], -1) if self.arm == "joint_late" else rules))).squeeze(-1)
        return score + extra


def ranking_loss(score: torch.Tensor, row: dict) -> torch.Tensor | None:
    member = torch.as_tensor(row["target"])
    other = torch.as_tensor(row["visible"] & ~row["target"])
    if not member.any() or not other.any():
        return None
    return torch.logaddexp(torch.zeros(()), score[other][None, :] - score[member][:, None]).mean()


def top20_hits(score: np.ndarray, tie: np.ndarray, member: np.ndarray) -> int:
    order = sorted(range(len(score)), key=lambda i: (-float(score[i]), tie[i]))[:20]
    return int(sum(bool(member[i]) for i in order))


def refit(arm: str) -> tuple[pd.DataFrame, dict[tuple[str, int, int], np.ndarray]]:
    torch.set_num_threads(1)
    train = [int(u) for u in B.TRAIN if B.FOLD[int(u)] != FOLD_HELD]
    held = [int(u) for u in B.TRAIN if B.FOLD[int(u)] == FOLD_HELD]
    model = Refit(arm, SEED)
    network = [p for p in model.motif.parameters() if p.requires_grad]
    added = [p for name, p in model.named_parameters() if not name.startswith("motif.")]
    optimiser = torch.optim.AdamW([dict(params=network, lr=1e-4), dict(params=added, lr=1e-3)], weight_decay=1e-4)
    order = np.random.default_rng(SEED)
    for number, draw in enumerate(B.DRAWS):
        rows = [B.load_row(FOLD_HELD, "hard", u, draw) for u in train]
        if number == 0:  # evidence centred and scaled with training rows only
            flat = np.concatenate([r["evidence"].reshape(-1, 8) for r in rows])
            model.centre, model.spread = torch.as_tensor(flat.mean(0)), torch.as_tensor(flat.std(0) + 1e-8)
        for i in order.permutation(len(rows)):
            if not rows[i]["target"].any():
                continue
            optimiser.zero_grad()
            loss = ranking_loss(model(rows[i]), rows[i])
            if loss is None:
                continue
            loss.backward()
            torch.nn.utils.clip_grad_norm_(network, 1.0)
            torch.nn.utils.clip_grad_norm_(added, 1.0)
            optimiser.step()
    records, scores = [], {}
    with torch.no_grad():
        for kind in ("hard", "clean"):
            for u in held:
                for draw in B.DRAWS:
                    row = B.load_row(FOLD_HELD, kind, u, draw)
                    shown = np.flatnonzero(row["visible"])
                    score = model(row).numpy().astype(np.float32)[shown]
                    hits = top20_hits(score, pk.tie[row["pool"][shown]], row["target"][shown])
                    records.append(dict(arm=arm, input=kind, path=row["path"], draw=draw, hits=hits, recall=hits / row["den"]))
                    scores[(kind, row["path"], draw)] = score
    return pd.DataFrame(records), scores



if __name__ == "__main__":
    start = time.monotonic()
    B.build_rows(FOLD_HELD)
    committed = pd.read_csv(HERE / "results" / "joint_scores.csv.gz")
    committed = committed[(committed.fold == FOLD_HELD) & (committed.seed == SEED)]
    macro = lambda t: float(t.groupby("path").recall.mean().mean())  # noqa: E731
    out, recalls = dict(fold=FOLD_HELD, seed=SEED, arms={}), {}
    for arm in ARMS:
        mine, scores = refit(arm)
        saved = torch.load(BASE / "p27b_cache" / "scores" / f"{arm}_held{FOLD_HELD}_seed{SEED}.pt", weights_only=False)
        theirs = committed[committed.arm == arm]
        both = mine.merge(theirs, on=["input", "path", "draw"], suffixes=("_refit", "_committed"))
        assert len(both) == len(mine) == len(theirs) and set(scores) == set(saved)
        hard = both[both.input == "hard"]
        recalls[arm] = (macro(mine[mine.input == "hard"]), macro(theirs[theirs.input == "hard"]))
        out["arms"][arm] = dict(rows=len(both), rows_with_equal_hits=int((both.hits_refit == both.hits_committed).sum()),
                                share_equal=float((both.hits_refit == both.hits_committed).mean()),
                                largest_hit_difference=int((both.hits_refit - both.hits_committed).abs().max()),
                                largest_score_difference=float(max(np.abs(scores[k] - saved[k]).max() for k in saved)),
                                largest_score_difference_after_removing_each_querys_constant=float(max(np.abs((scores[k] - scores[k].mean()) - (saved[k] - saved[k].mean())).max() for k in saved)),
                                hard_recall_refit=100 * recalls[arm][0], hard_recall_committed=100 * recalls[arm][1], hard_rows=len(hard))
        out["arms"][arm]["passed"] = bool(out["arms"][arm]["share_equal"] >= 0.98 and abs(recalls[arm][0] - recalls[arm][1]) < 0.001)
    gap = [100 * (recalls["joint_inside"][k] - recalls["joint_late"][k]) for k in (0, 1)]
    out["inside_minus_late_hard"] = dict(refit=gap[0], committed=gap[1], passed=bool(abs(gap[0] - gap[1]) < 0.10))
    out["passed"] = bool(all(v["passed"] for v in out["arms"].values()) and out["inside_minus_late_hard"]["passed"])
    out["seconds"] = round(time.monotonic() - start)
    (HERE / "results" / "refit_check.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
