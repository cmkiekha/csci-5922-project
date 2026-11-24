# P40 · Predicting hidden pathway representations

The protocol fixes the five fitting schedules, holdout, endpoints and promotion criteria. The Word report explains the biological question, graph-level learning task, findings and decision. The archive contains complete 256-item orders, separate feature and outcome views, model weights at both checkpoints, loss traces, seed-level results, and paired comparisons. Protein indices can be mapped to the public PrimeKG node IDs with the supplied table.

## Numerical details fixed before fitting

Use independent seeded signed bucket maps 401 and 402 for sorted function terms and interaction neighbors; unit-normalize each 32-element feature block with a norm floor of one. Append log(1+count)/8 for each channel. The relational message maps concatenated self features and three weighted neighborhood means to 32 dimensions with a residual connection and tanh. Concatenate node-wise mean and maximum across the real proteins before projecting to 24 dimensions.

The predictor uses 24 → 48 → 24 with GELU. The latent loss is mean (1 − cosine) plus 0.5 times the mean shortfall of batch coordinate standard deviations below 0.5. Compute each standard deviation as sqrt(population variance + 0.0001). Update target parameters after the optimizer step with 99% previous target plus 1% online parameters. No gradients enter the target. Fix one four-protein target per training query across passes. The candidate uses a zero-initialized 66 → 24 linear projection. Its additional score is 1.5 tanh(dot(context, candidate)/sqrt(24)). Ordinary and hidden-target arms share all deployment parameters. The loss for ranking is mean softplus(negative score − positive score), with 256 sampled pairs per eligible query.

The assignment solver minimizes the sum of squared distances on standardized log pathway size, mean target log function count, and mean target log interaction count. Only assignments between different overlap groups in the same fold, draw and condition are possible. The resulting bijection is deterministic. Held evaluation uses an independently constructed assignment within each hard draw. The ordinary15 warm checkpoint supplies the random-initialization comparison. The common probe fits a 64-output ridge on eligible training queries and compares target and donor by cosine after subtracting the training outcome mean. Native JEPA accuracy uses raw cosine between predicted and EMA codes. Spread is the mean coordinate standard deviation of per-pathway mean held context codes. Effective rank is exp(entropy of their normalized covariance eigenvalues). The intervals condition on these draws, assignment and seeds.

A supplemental, non-promotional check removes the three relation channels between the observed clues after training. It measures how much the fitted ranking and common probe depend on within-clue connections. Biological descriptors retain their graph information and the established candidate scorer continues to operate. This intervention was specified before P40 outcomes were examined.

## Running the study

Use the existing strict primekg-pathway-completion package with its reduced PrimeKG data, released MOTIF checkpoint and project dependencies, on Linux CPU. This release supplies the P40 implementation plus the required P33–P39 helper modules. The package root supplies the data, baseline implementation, archived historical rows and upstream MOTIF. The archive includes a copy of the project package with its setup script, reduced graph, tests and archived results. Its setup script installs the pinned upstream MOTIF checkout and dependencies if needed.

From the archive root, with an activated project environment and the package ready:

```sh
package="$PWD/primekg-pathway-completion"
export P40_WORK="$PWD"
python code/pilots/P40/checks40.py "$package"
python code/pilots/P40/run40.py "$package" analysis
python code/pilots/P40/ablate40.py "$package"
python code/pilots/P40/donor_audit40.py "$package"
python code/pilots/P40/training_record40.py "$package"
python code/pilots/P40/verify40.py "$package"
python code/pilots/P40/compression40.py "$package"
```

For a complete refit, set P40_WORK to a fresh empty directory and run the following. Fitting uses final checkpoints at fixed training lengths and resumes completed models in the chosen directory. For lower-memory machines reduce the worker counts in run40.py and model40.py.

```sh
python code/pilots/P40/run40.py "$package" all
python code/pilots/P40/ablate40.py "$package"
python code/pilots/P40/donor_audit40.py "$package"
python code/pilots/P40/training_record40.py "$package"
python code/pilots/P40/verify40.py "$package"
python code/pilots/P40/compression40.py "$package"
```

The supported individual stages are prep, views, fit and analysis. The first reconstructs the strict reference and candidate examples; the second builds the descriptor matrix, observed views and four-member outcomes; the third trains the five arms at three seeds; the fourth freezes rankings, scores them against the source graph, and runs the probes. The ablation, descriptive donor audit, tabular history export and independent verification run separately. The SHA256 manifest covers all archive members except the manifest itself.

## Reading the outputs

- results/scores.csv, contrasts.csv, by_seed.csv and per_pathway.csv.gz give absolute Recall@20 and paired differences. query_scores.csv.gz, ranking_keys.csv.gz and rankings.npz use identical row order. Inputs preserve candidate sets, graph neighbors, supervision pairs and reference scores. query_inputs.csv.gz records each query's denominator and ideal within-pool ceiling. Reference rows repeated across seeds use the same frozen seed-11 model. reference_audit.csv.gz checks historical hit counts.
- results/probe_summary.csv gives chance-adjusted and matched-control contrasts. Add 50 points to the bounds against chance for an accuracy interval. probe_queries.csv.gz retains each test decision. spread.csv, native_geometry.csv, donors.csv.gz and context_edge_ablation.csv support interpretation. donor_audit.csv.gz records balance, overlaps, and hidden targets in the fixed shortlist. training_history.csv and reference_manifest.csv document the fitted schedules and masks. The map uses internal protein keys from the supplied graph. The binary views and input records should be loaded only from this trusted project archive.
- In turnover_summary.csv, gained and lost are event counts across draws and seeds. The same protein can contribute to multiple events. checks.json contains decision flags and study provenance. Each p40_* checkpoint includes the fitted state, loss trace and elapsed time. The warm genuine and shuffled checkpoints retain the predictor and EMA encoder.

The exploratory compression40.py analysis was added after seeing concentration in the learned codes. It fits PCA on training clue descriptors only and uses the same ridge task, held comparisons and evaluation assignments. compression.csv records the 1, 24 and 64-dimensional controls and their paired comparisons. It did not enter either decision rule.
