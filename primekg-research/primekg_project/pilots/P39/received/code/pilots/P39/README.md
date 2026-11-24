# P39 · Joint ranking of pathway proteins

Read P39_Protocol.md for the locked comparison and the companion Word report for interpretation. All five ranking arms use the same observed proteins and the same 256 candidates for each query. The learned residual rankers use ordinary membership supervision. The stage before the residual ranker is the established graph-and-rules system.

## Reproducing or checking the release

The archive includes P39 source, its earlier pilot helper modules, 16 fold-specific reference checkpoints, nine trained rankers and all results. The inputs/ shards retain the exact 256 candidates, neighbor-slot indices and float weights, frozen scores, clue features, labels and paired training indices used in the study. Use the existing strict primekg-pathway-completion package with its pinned MOTIF checkout installed in the project's Linux CPU environment. The package supplies the source graph, historical benchmark and pretrained MOTIF backbone.

From an extracted archive root:

```sh
package=/path/to/primekg-pathway-completion
export P39_WORK="$PWD"
python code/pilots/P39/verify39.py "$package"
```

To replay scoring from the supplied inputs and weights, use a fresh copy of the archive and run the following in that copy:

```sh
export P39_WORK="$PWD"
python code/pilots/P39/run_p39.py "$package" score
```

For a fresh training run, set P39_WORK to a new work directory before running:

```sh
python code/pilots/P39/run_p39.py "$package" all
```

Valid stages are reference, examples, fit and score. The launcher uses single-threaded Torch per process, six preparation workers and three training workers. It resumes completed fits and shards. A different split, label rule or architecture needs a fresh work directory. The reference builders reuse only exact-mask seed-11 components from the standard P35/P38 caches or regenerate from the package. The fold-specific combiner uses nested out-of-fold records. The package's original graph and pretrained checkpoint are external dependencies for a from-scratch run.

## Result tables

- scores.csv gives pathway-macro Recall@20 percentages. contrasts.csv gives paired differences in percentage points and group-bootstrap intervals. by_seed.csv and per_pathway.csv.gz preserve training-seed and pathway variation. headroom.csv gives candidate coverage, pool-specific ideal Recall@20, reference recall, and average counts of directed neighbor slots.
- query_scores.csv.gz and rankings.npz have identical row order. rankings.npz stores complete 256-candidate orders. protein_index.csv.gz maps internal indices to PrimeKG identifiers. query_inputs.csv.gz describes each query. Current-system rows are repeated by seed for paired comparisons; the graph reference uses seed 11.
- turnover.csv.gz and turnover_summary.csv compare each joint top 20 to each control's top 20 on precisely the same pool. Raw events can repeat across draws and seeds. Named member gains and losses for hard draw 20, seed 11 are in named_changes.csv. These are changes relative to curated membership records.
- fixed_weights_second_step.csv.gz is a supplemental diagnostic comparing the fitted joint model to itself with feedback frozen after the preliminary scores. It is distinct from the protocol's separately trained one-time model.
- baseline_audit.csv.gz and historical_sensitivity.csv compare the common reconstruction with archived ordinary-query hit counts. reference_manifest.csv records masks and hashes. checks.json records split counts, eligibility, advancement criteria, package versions and hashes. SHA256.json covers the archive's members except the manifest itself.
- In inputs/B_C.pt, B is the recipient fold and C is a deterministic shard (0–4). For node i, idx[i,r,k] indexes the sending candidate in pool at slot k; w[i,r,k] is its normalized edge weight. A zero weight denotes an absent neighbor. Relations r=0,1,2 are direct protein interactions, shared functions and shared visible training pathways. Stored weights are independent of model scores. Each model generates its own sending priorities in a forward pass. Only tensors used for scoring enter collate().
