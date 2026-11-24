# Learning to recover missing biological knowledge

**Research question:** Can a graph neural network recover missing pathway members from a few observed proteins, and remain useful when biological evidence is incomplete?

This release adds completed P21 and P22 experiments to the preserved P18–P20 package. Data are a reduced real PrimeKG graph, not a synthetic graph. The 125 reserved pathways remain unscored. MOTIF is the reference backbone; P22 is a JEPA-inspired training extension, not an exact Graph-JEPA reproduction.

## Start without training

Open `documents/PrimeKG_Research_Proposal_and_Pilots.html` for the question, aims, model definitions, diagrams, experiment methods, results and decisions. Open `documents/PrimeKG_Experiment_Register.html` for the 40-entry central history. The CSV and JSON are editable representations of that register. Historical experiment numbers were reused in earlier packages; the register gives namespaces rather than inventing missing mappings.

Open `documents/PrimeKG_P21_P22_Student_Notebook.ipynb` in Jupyter or VS Code. Its saved outputs and embedded tables/figures are self-contained. Its analysis cells require NumPy, pandas, matplotlib and IPython. All four code cells were executed; no training or reserved-pathway evaluation occurs in this notebook.

## Reproduce the saved statistical results

Copy the unzipped package before running scientific scripts: output filenames are reused. From the root of that copy, with NumPy and pandas installed:

```bash
python primekg_project/pilots/P21/analyze_p21.py
python primekg_project/pilots/P22/analyze_p22.py
```

These commands recompute summaries and paired group-bootstrap intervals from saved predictions; they do not refit models. Results are percentages or differences expressed in percentage points in the report, but fractions in most CSVs.

## Reproduce neural inference and training

The tested environment is Linux x86_64, Python 3.12, CPU. A native Mac installation is not validated; the self-contained notebook is the easiest demonstration on a Mac. Allow approximately 12 GB free disk and 10 GB RAM for the full frozen-feature cache. The package excludes virtual environments and reproducible caches. It includes the reduced real graph, prior trained models, new fitted models, source hashes, logs and per-query predictions. A fresh upstream MOTIF clone supplies the official source and published checkpoint; it is pinned by commit and audited by hash.

From this package root:

```bash
cd motif_stage3
python3.12 -m venv --system-site-packages .venv
source .venv/bin/activate
bash setup_next.sh
python next_stage.py prepare --workers 4
cd ..
python primekg_project/pilots/P21/run_p21.py --base motif_stage3 --workers 4
python primekg_project/pilots/P21/analyze_p21.py
python primekg_project/pilots/P22/run_p22.py --base motif_stage3
python primekg_project/pilots/P22/analyze_p22.py
python primekg_project/verify_results.py
```

`setup_next.sh` needs Internet access for the pinned dependencies and official repository. Do not rerun all earlier training commands merely to reproduce these pilots: their required checkpoints are included.

P21 refits no models. It evaluates missing evidence before candidate retrieval, with matched models and baselines. P22 trains nine models: three methods by three seeds, each with four epochs. It compares ranking-only training, correctly aligned latent targets, and shuffled latent targets. It adapts the last two graph layers and scoring head; earlier graph layers remain frozen. The auxiliary predictor is discarded at ranking inference.

The two experiments have different primary evaluation draw counts. P21 averages three clue draws under each missing-evidence condition; P22 uses one draw under each missing-evidence condition, plus three-draw hard/clean guardrails. Compare arms within each experiment; do not treat their absolute recall difference as an architectural gain.

## Accepted results and audit trail

- P21: after rebuilding the candidate list following missing evidence, family-dropout training exceeds ordinary training by 0.87 percentage points (paired 95% interval +0.10 to +1.85). Its difference from biological-link random deletion is +0.36 points (−0.21 to +1.03). Candidate coverage falls when evidence is removed before retrieval.
- P22: correctly aligned latent training changes recall by −0.03 points (−0.12 to +0.05) relative to ranking-only training. The prespecified progression criterion is not met. Aligned targets slightly beat shuffled targets, but this does not demonstrate improvement over ranking alone.
- All 3,618 accepted P22 reference hit counts and all three reference model weight sets exactly match the earlier family-dropout reference.
- `primekg_project/pilots/P22/TECHNICAL_AMENDMENT.md` explains an interrupted preflight and a rejected full technical attempt. Their logs/results are retained under clearly marked paths and are excluded from accepted scientific comparisons. They are not independent confirmation fits.
- Intervals resample whole pathway-overlap groups, average seeds/draws within pathways and are exploratory development intervals, not multiplicity-adjusted confirmation.
- Raw hit totals count repeated target occurrences. Mean pathway recall is not identical to pooled hits divided by pooled targets.

`SHA256SUMS.txt` covers all payload files except itself. `primekg_project/scientific_verification.json` records executed accounting, parameter and teacher-freezing checks. `html_checks.json` records static checks; navigation was also tested with a mocked DOM. A full browser rendering test was unavailable. Word/PDF reports were rendered and visually inspected.

## Documents and version policy

`motif_stage3/` preserves the prior archived package unchanged. Its teaching prose reflects that older edition. Revised question-first editions are in `documents/revised_teaching/`; they retain their historical numerical results. The new proposal and experiment register are the current project summary. Earlier P15–P17, sequence, audit and legacy experiment archives remain separately retained in the project folder.

The `authoring/` scripts preserve report-generation code from this work session. They refer to the original authoring workspace and archived teaching sources and are not needed to run the experiments. Training and analysis commands above are package-relative.

## Interpretation and next step

The endpoint is recovery of recorded pathway membership, not proven causal disease drivers or treatment efficacy. Missing annotations are not confirmed negative biology. Our next recommendation is to test whether teacher targets contain candidate-specific information before expanding the latent architecture or opening reserved pathways.
