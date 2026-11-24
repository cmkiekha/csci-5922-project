"""python -m pathway_completion {all,prepare,fit,crossfit,extend,score,evaluate,demo}"""
import argparse

import numpy as np
import pandas as pd
import torch

from . import config as C, data, fusion, pipeline


@torch.no_grad()
def demo(pathway=None, draw=C.DEV_DRAWS[0], seed=C.SEEDS[0]):
    """Top 20 of the final system for one development query (default: the first development pathway)."""
    kg = data.load()
    u = int(kg.dev[0]) if pathway is None else int(np.flatnonzero(kg.ids == pathway)[0])
    assert u in set(kg.dev), "the demo scores development pathways only"
    names = pd.read_csv(C.NAMES).set_index("index").name
    row = pipeline.build_row(kg, {"motif": pipeline.B.load_backbone("motif")}, u, draw, "hard")
    motif = pipeline.load_net("motif", "partial", None, seed)(row).numpy()
    combiner = torch.load(C.CACHE / f"combiner_seed{seed}.pt", weights_only=False)
    vis = np.flatnonzero(row["visible"])
    tie, target = kg.tie[row["pool"][vis]], row["target"][vis]
    final = combiner(fusion.features(dict(motif=motif[vis], vote=row["vote"][vis].astype(np.float32),
                                          walk=row["walk"][vis].astype(np.float32)), ("motif", "vote", "walk"), tie))
    q = data.make_query(kg, u, draw)
    print(f"Pathway: {names[kg.ids[u]]}  ({row['den']} hidden members, {len(row['pool'])} candidates)")
    print("Input:", ", ".join(names[kg.cand[p]] + (" [substituted]" if i == q.replaced else "") for i, p in enumerate(row["clues"])))
    for label, s in (("MOTIF alone", motif[vis]), ("MOTIF + rules", final)):
        top = np.lexsort((tie, -s))[:C.TOP_K]
        print(f"\n{label}: {int(target[top].sum())} of {row['den']} hidden members in the top {C.TOP_K}")
        print("  " + ", ".join(names[kg.cand[row["pool"][vis[j]]]] + ("*" if target[j] else "") for j in top))
    print("\n* recorded member of the pathway")


def main():
    parser = argparse.ArgumentParser(prog="python -m pathway_completion", description=pipeline.__doc__)
    parser.add_argument("command", choices=["all", "prepare", "fit", "crossfit", "extend", "score", "evaluate", "demo"])
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--pathway", type=int, help="PrimeKG index of a development pathway (demo)")
    args = parser.parse_args()
    if args.command == "demo":
        return demo(args.pathway)
    steps = ("crossfit", "extend", "evaluate") if C.STRICT else ("prepare", "fit", "crossfit", "score", "evaluate")
    for step in steps if args.command == "all" else (args.command,):
        pipeline.log("step", step)
        getattr(pipeline, step)(args.workers)


if __name__ == "__main__":
    main()
