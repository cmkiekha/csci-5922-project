# P40 repository deposit

P40 used supervised membership pairing to predict the representation of four hidden pathway proteins. It compared five training schedules at three seeds on held fold 3. The P39 static ranker achieved 46.16% hard Recall@20, compared with 45.48% for genuine P40 and 45.40% for the frozen reference. The original report and protocol record the decision to retain P39.

Extract the single P40 folder inside the repository's preferred experiment or archive directory. Its paths are self-contained. Keep the folder tree together. The deposit includes the original study files, the pinned upstream source and checkpoint snapshot, the intermediate reference-fitting blocks and an explanation of the PCA analysis. A standalone Linux Python environment with the dependencies in the project setup is required for computational replay. The code and experimental inputs are already included.

| Path | Contents |
|---|---|
| P40_JEPA_Protocol.md | Plan fixed before fitting, hypothesis, comparison arms and decision rules |
| P40_JEPA_Pathway_Results.docx | Original results and interpretation |
| notes/Geometry_and_graph_JEPA.md | PCA walkthrough, geometry evidence, and how the cited graph-JEPA claims apply |
| notes/geometry.json and notes/replay_geometry.py | Numerical walkthrough for a real fibrin-clot query, explained variance and seed-specific geometry |
| README.md and code/pilots/ | Original run instructions and model, loss, comparator, metrics and audit source |
| primekg-pathway-completion/ | Reduced source graph, historical reference rows, package, setup, tests and vendored upstream snapshot |
| models/ and blocks/ | P40 phase-boundary and final weights, nested reference weights and the fitting intermediates |
| inputs/ and views/ | Exact 256-candidate lists, pairwise supervision, clue and target views, donor-relevant features |
| results/ | Query and pathway scores, complete ordered candidates, index mapping, paired intervals, diagnostics and decision flags |
| provenance/ | Runtime versions, source revision, hashes and weight lineage |
| SHA256.json and verify_release.py | Checksum for each payload and verification utility |

## Replaying the archived pilot

Run these commands from the extracted P40 directory, using a compatible Linux environment. On a new machine, `bash primekg-pathway-completion/setup.sh` sets up the project environment. Use the resulting Python interpreter or activate its virtual environment. Package installation needs access to the dependencies. The included upstream snapshot supplies the source and original checkpoints used by the study.

```sh
python verify_release.py
export P40_WORK="$PWD"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python code/pilots/P40/verify40.py "$PWD/primekg-pathway-completion"
python notes/replay_geometry.py "$PWD/primekg-pathway-completion"
```

For a fresh fit, select a separate empty P40_WORK directory and use the full sequence in README.md. This preserves the original results. SHA256.json covers every shipped file except itself. The earlier release's original checksum list is also preserved under provenance/.

The file notes/P40_PCA_Transforms_and_Readouts.npz contains the recovered train-only PCA axes and singular values, centering means, and the fitted ridge coefficients at widths 1, 24 and 64. notes/export_pca_control.py reconstructs these arrays and checks all 1,632 archived held decisions. Give the script the project package directory and a fresh output NPZ path.
