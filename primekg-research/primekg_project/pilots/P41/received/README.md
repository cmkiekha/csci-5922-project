# P41 fixed-target prediction of hidden pathway members

P41 asked if a stable 24-coordinate biological target could repair P40's near-one-dimensional representation and justify another individual-protein ranking trial. In held fold 4, a training-only ridge readout selected the correct hidden set in 78.02% of hard trials with genuine fixed-target GNN codes, 69.80% with shuffled training pairs, 59.96% with the matched moving-target formulation and 79.17% with mean clue descriptors. The two-comparison advancement rule stopped the program before individual-protein ranking.

## Stored evidence

| Location | Contents |
|---|---|
| P41_Fixed_Target_Protocol.md | Plan recorded before fitting and evaluation |
| P41_Fixed_Target_Results.docx | Interpretation, controls, PCA walkthrough and comparison with the graph-JEPA literature |
| code/pilots/P41/ | Fold and view configuration, fixed and moving objectives, training, inference, evaluation and independent replay |
| primekg-pathway-completion/ and code/pilots/P33–P40/ | Input graph, package, upstream source, and earlier helper modules needed for isolated replay |
| episodes.csv, views/ | Split and draw metadata, protein descriptors and separate observed/hidden example files |
| models/coordinates.npz | Training means, PCA axes and scales for clues and targets, and training donor assignment |
| models/ridge_readouts.npz | Means, intercept information and coefficients for every shared endpoint readout |
| models/*.pt | Fifteen trained checkpoints containing seeds and per-pass losses and three untrained checkpoints. Moving arms include their target encoder and predictor |
| results/frozen_predictions.npz and frozen_codes.npz | Held predictions frozen before assessment of held target vectors; rows follow episodes.csv filtered to fold 4 |
| results/query_metrics.csv.gz, pathway_metrics.csv.gz, by_seed.csv, scores.csv and contrasts.csv | Per-example true-versus-donor and many-way metrics, aggregation, and paired uncertainty. Columns mrr and top1 describe choosing a hidden set |
| results/geometry.csv, held_donors.csv.gz and decision.json | Effective ranks by seed, coarsely matched alternative identities, decision flags and hashes |
| notes/ and figures/ | P40 worked example and P41 held-code covariance figure |
| provenance/ and SHA256.json | Upstream revision, environment, origins of weights, and file-level hashes |

## Verification and reproduction

Extract the P41 folder as a unit. It is independent of the P40 archive. Use a compatible Linux project environment, or run `bash primekg-pathway-completion/setup.sh` and activate its environment. This release includes the data, tracked upstream snapshot and both original upstream checkpoints. P41 uses freshly initialized encoders. Setup of a new Python environment requires the software dependencies listed in the package. From the P41 directory:

```sh
export P41_WORK="$PWD"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python verify_release.py
python code/pilots/P41/verify41.py "$PWD/primekg-pathway-completion"
```

For a separate fresh refit, keep the package and code paths pointed at this extracted directory, and select an empty output directory:

```sh
repo="$PWD"
export P41_WORK="$repo/reproduction"
python "$repo/code/pilots/P41/fit41.py" "$repo/primekg-pathway-completion"
python "$repo/code/pilots/P41/evaluate41.py" "$repo/primekg-pathway-completion"
python "$repo/code/pilots/P41/verify41.py" "$repo/primekg-pathway-completion"
```

fit41.py generates the views on disk, loads the training targets and only the observed evaluation inputs, then freezes all held codes and predictions. evaluate41.py loads the evaluation outcomes, constructs donors and evaluates every method against the same alternatives. verify41.py checks split separation and source memberships, recomputes both PCA bases on training rows, replays every model and readout, and independently checks the primary paired result and sampled many-way ranks. The development and reserved pathways receive no scores.
