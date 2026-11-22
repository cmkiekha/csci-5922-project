"""Every fixed protocol setting in one place. Values were set before the results were seen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDGES = ROOT / "data" / "edges.npz"
NAMES = ROOT / "data" / "node_names.csv"  # PrimeKG index -> protein or pathway name
UPSTREAM = ROOT / "upstream"  # pinned MOTIF repository, cloned by setup.sh
CACHE = ROOT / "cache"        # query graphs, fitted models, scores (regenerated, not versioned)
RESULTS = ROOT / "results" / "reproduced"  # written by the pipeline
RECORDED = ROOT / "results" / "recorded"   # per-query results of the original runs

# Pretrained backbones shipped with the MOTIF repository (file, SHA-256).
CHECKPOINTS = {
    "motif": ("motif_3g.pth", "0f2e4f7d21e01dc7c54d10b0db1a5de55c467a76f4ea2708f3ce6556a7654f8c"),
    "ultra": ("ultra_3g.pth", "fdedc01b0045fc089d2ad5da08569466b7b221691fe978a18e91082bbb133c18"),
}

# Pathways and splits
PATHWAY_SIZE = (10, 100)      # eligible pathways have 10 to 100 recorded members
OVERLAP = 0.5                 # Jaccard overlap that joins two pathways into one group
SPLIT_SEEDS = (19, 23)        # train 70% / development 15% / reserved 15%, by overlap group
FOLDS = 5                     # cross-fitting folds over training overlap groups
# Cross-fitting rule. True: every membership record of the held-out fold(s) is deleted before retrieval,
# query graphs and training, so a held-out pathway is invisible as well as unasked (all results after
# version 1.0). False: only the query's overlap group is masked, which replays version 1.0.
STRICT = True

# Queries: five supplied proteins, one of them replaced by a degree- and annotation-matched non-member
N_CLUES = 5
TRAIN_DRAWS = (20, 21, 22, 23)  # one clue draw per training epoch
DEV_DRAWS = (110, 111, 112)
DEV_CONDITIONS = ("hard", "clean", "no_ppi", "no_functions")

# Retrieval
POOL_PER_RULE = 64            # candidate list: top 64 by vote union top 64 by walk
WALK_RESTART, WALK_STEPS = 0.5, 20
RRF_K = 61
WIDE_LIST = 256               # the two rules' ordering cut at a fixed length (strict rule only)

# Backbone fine-tuning (last two message-passing layers and the scoring head)
FROZEN_LAYERS = 4
SEEDS = (11, 17, 31)
LR, WEIGHT_DECAY, CLIP = 1e-4, 1e-4, 1.0

# Score combiner
COMBINER = dict(hidden=16, lr=0.003, epochs=15, batch=64)
LINEAR_LR = 0.01

# Path evidence: degree-weighted counts of eight kinds of short path, read by a small scorer
PATH_DAMPING = 0.5
EVIDENCE = dict(width=8, hidden=16, lr=0.003, epochs=15, batch=64)

TOP_K = 20
BOOTSTRAP = dict(resamples=5000, seed=20261119)
