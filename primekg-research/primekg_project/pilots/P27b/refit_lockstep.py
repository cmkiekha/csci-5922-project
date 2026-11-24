"""P27b: do the two implementations compute the same thing? A step-by-step comparison.

Why: the free-running refit (refit_check.py) ended close to the committed result but not within its declared
98% criterion for the inside arm. Two explanations are possible: the implementations differ, or they agree and
rounding differences grow over about 2,400 optimiser steps. This script separates the two. It repeats the
committed training run of p27b.py and, at every step, gives the second implementation (refit_check.Refit) the
same parameters and the same query, then compares the loss and every gradient. Rounding cannot accumulate,
because the second implementation never takes a step of its own.

Fold 0, seed 11, late and inside arms. Criteria, fixed before running:
  the repeated run reproduces the committed scores               largest difference below 1e-5
  at every step, the two losses differ by less than              1e-5
  at every step, every gradient entry differs by less than       1e-5  (gradients before clipping)
  with the final parameters, the two forward passes agree        scores within 1e-4, top-20 hits equal on all rows
The two tensors that only add a constant to every compared score (the final bias of the scoring head and of
the rule scorer) are compared like the others; their gradients are rounding noise in both implementations.

Usage: python refit_lockstep.py --base /path/to/motif_stage3
"""
from __future__ import annotations

import json
import time

import numpy as np
import torch

import refit_check as R

B, BASE, HERE, FOLD_HELD, SEED = R.B, R.BASE, R.HERE, R.FOLD_HELD, R.SEED
NAMES = {"rho.0.": "scorer_in.", "rho.2.": "scorer_out.", "phi.0.": "reader.", "enter.": "entry.", "net.model.": "motif."}


def twin_name(name: str) -> str:
    prefix = next(p for p in NAMES if name.startswith(p))
    return NAMES[prefix] + name[len(prefix):]


def lockstep(arm: str) -> dict:
    torch.set_num_threads(1)
    train = [int(u) for u in B.TRAIN if B.FOLD[int(u)] != FOLD_HELD]
    held = [int(u) for u in B.TRAIN if B.FOLD[int(u)] == FOLD_HELD]
    ref, twin = B.JointRanker(arm, SEED), R.Refit(arm, SEED)
    ref_params, twin_params = dict(ref.named_parameters()), dict(twin.named_parameters())
    pairs = [(name, p, twin_params[twin_name(name)]) for name, p in ref_params.items() if p.requires_grad]
    assert len(pairs) == sum(p.requires_grad for p in twin_params.values())
    start_gap = max(float((p - q).abs().max()) for _, p, q in pairs)  # the two constructors must give the same start

    def give_parameters() -> None:
        with torch.no_grad():
            for _, p, q in pairs:
                q.copy_(p)
            twin.centre, twin.spread = ref.e_mean.clone(), ref.e_scale.clone()

    net, new = ref.network_parameters(), ref.new_parameters()
    opt = torch.optim.AdamW([dict(params=net, lr=B.NET_LR), dict(params=new, lr=B.NEW_LR)], lr=B.NET_LR, weight_decay=B.DECAY)
    rng = np.random.default_rng(SEED)
    steps, loss_gap, grad_gap, grad_size, worst = 0, 0.0, 0.0, 0.0, ""
    for draw in B.DRAWS:
        rows = [B.load_row(FOLD_HELD, "hard", u, draw) for u in train]
        if draw == B.DRAWS[0]:
            flat = np.concatenate([r["evidence"].reshape(-1, 8) for r in rows])
            ref.e_mean.copy_(torch.as_tensor(flat.mean(0)))
            ref.e_scale.copy_(torch.as_tensor(flat.std(0) + 1e-8))
        for i in rng.permutation(len(rows)):
            row = rows[i]
            if not row["target"].any():
                continue
            opt.zero_grad()
            loss = B.c.loss_fn(ref(row), row)
            if loss is None:
                continue
            loss.backward()
            give_parameters()
            twin.zero_grad()
            twin_loss = R.ranking_loss(twin(row), row)
            twin_loss.backward()
            loss_gap = max(loss_gap, abs(float(loss) - float(twin_loss)))
            for name, p, q in pairs:
                gap = float((p.grad - q.grad).abs().max())
                grad_size = max(grad_size, float(p.grad.abs().max()))
                if gap > grad_gap:
                    grad_gap, worst = gap, name
            torch.nn.utils.clip_grad_norm_(net, 1.0)
            torch.nn.utils.clip_grad_norm_(new, 1.0)
            opt.step()
            steps += 1
    ref.eval()
    give_parameters()
    saved = torch.load(BASE / "p27b_cache" / "scores" / f"{arm}_held{FOLD_HELD}_seed{SEED}.pt", weights_only=False)
    rerun_gap, forward_gap, rows_n, equal_hits = 0.0, 0.0, 0, 0
    with torch.no_grad():
        for kind in ("hard", "clean"):
            for u in held:
                for draw in B.DRAWS:
                    row = B.load_row(FOLD_HELD, kind, u, draw)
                    shown = np.flatnonzero(row["visible"])
                    a, b = ref(row).numpy().astype(np.float32)[shown], twin(row).numpy().astype(np.float32)[shown]
                    rerun_gap = max(rerun_gap, float(np.abs(a - saved[(kind, row["path"], draw)]).max()))
                    forward_gap = max(forward_gap, float(np.abs(a - b).max()))
                    tie, member = B.pk.tie[row["pool"][shown]], row["target"][shown]
                    equal_hits += int(B.p25.recall20(a, tie, member, row["den"])[0] == R.top20_hits(b, tie, member))
                    rows_n += 1
    out = dict(steps=steps, largest_difference_between_the_two_starting_states=start_gap, rerun_against_committed_scores=rerun_gap,
               largest_loss_difference_at_any_step=loss_gap, largest_gradient_difference_at_any_step=grad_gap, tensor_with_that_difference=worst,
               largest_gradient_entry_seen=grad_size, final_forward_score_difference=forward_gap, rows=rows_n, rows_with_equal_hits=equal_hits)
    out["passed"] = bool(start_gap == 0 and rerun_gap < 1e-5 and loss_gap < 1e-5 and grad_gap < 1e-5 and forward_gap < 1e-4 and equal_hits == rows_n)
    return out


if __name__ == "__main__":
    start = time.monotonic()
    B.build_rows(FOLD_HELD)
    result = dict(fold=FOLD_HELD, seed=SEED, arms={arm: lockstep(arm) for arm in R.ARMS})
    result["passed"] = bool(all(v["passed"] for v in result["arms"].values()))
    result["seconds"] = round(time.monotonic() - start)
    (HERE / "results" / "refit_lockstep.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
