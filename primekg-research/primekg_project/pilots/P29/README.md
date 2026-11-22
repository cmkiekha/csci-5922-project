# P29: does shared evidence structure improve a graph model?

**Status: code and protocol created; artificial software checks passed; real PrimeKG timing and fits not run here.** No P29 accuracy number is available. This folder is a proposed architecture experiment, not a positive result. The original strict caches and `P28/results/frozen_system.pt` are not present in the review workspace; that frozen checkpoint is not in the GitHub tree either.

Start with [P28 review](P28_REVIEW.md), [visual overview](P28_REVIEW_AND_P29.html), and [declared plan](EXPERIMENT_PLAN.md). The parent experiment's results are preserved. No reserved pathway is evaluated by this pilot.

## What the new model learns

A **record** is one database statement, such as an interaction between two proteins. A **path** is a complete chain of these statements. Several paths can reuse one record. The new GNN keeps that sharing visible, learns representations for records and biological objects, and gives each candidate a score adjustment. It has 4,657 trainable parameters. The summary control has 4,591 (about 1.4% fewer). MOTIF and the P27a head are frozen; all parameters in the new encoder and readout are trainable.

The most informative architecture comparison uses the same network and the same paths, but copies shared intermediate objects and records into separate path branches. It tests the effect of cross-path sharing, not a larger model or additional biological links. The new model also has to beat the strongest current system and a summary model with explicit concentration statistics.

## Files

| File | Purpose |
|---|---|
| `EXPERIMENT_PLAN.md` | Hypothesis, arms, controls, fitting, endpoints and progression rules |
| `P28_REVIEW.md` | Findings, wording corrections, limitations and mentor paragraph |
| `evidence_graph.py` | Label-free canonical records, complete-path checks, bounded sampling, descriptors and graph construction |
| `models.py` | Trainable record GNN and capacity-matched summary model |
| `export_primekg.py` | Adapter for the existing strict project caches; real-cache execution still required |
| `run_p29.py` | Timing, residual fitting, saved-score evaluation and paired analysis |
| `test_p29.py` | Invariance, gradient, exclusion, capacity and artificial learning checks |
| `test_pipeline.py` | Temporary artificial end-to-end schema/training/serialization check |
| `recheck.py` | Independent recomputation of Recall@20 from saved candidate scores |
| `audit_p28.py` | Recalculate P28's population counts and cross-check summary tables |
| `results/software_checks.json` | Actual software-check outcomes, with source hashes |
| `results/pipeline_smoke.json` | Actual artificial pipeline-check outcome; no mock scientific accuracy |

## Run the software checks

Use your existing Python research environment. If needed, install the standalone dependencies:

```bash
python -m pip install -r requirements.txt
python test_p29.py
python test_pipeline.py
```

These checks do not download PrimeKG, train on pathways or provide biological results. If source files change, rerun the checks; training verifies their hashes.

## Connect to the real study

From this folder in a full repository checkout, replace `/path/to/motif_stage3` with the directory used for the existing P26–P28 runs. It must contain the original data and upstream code, the strict P26 record caches, P27a evidence/clean caches, and the P28 frozen head checkpoint at the repository's P28 results location.

First export only a feasibility subset for one outer fold:

```bash
python export_primekg.py --base /path/to/motif_stage3 --outer 0 --out /path/to/p29_feasibility_fold0
python run_p29.py timing --data /path/to/p29_feasibility_fold0 --out /path/to/p29_feasibility_run0
```

The exporter checks the rebuilt reference model against P27a's committed hit counts on exported evaluation queries. It checks every retained path for completeness and forbidden memberships. The timing command processes up to 20 real training queries without updating weights or reporting accuracy. Review runtime, memory needs, path-weight coverage and cache size before scaling up. The adapter has been inspected against the committed APIs but has not been run on the missing real caches here.

If useful for debugging, `run_p29.py fit --smoke` makes one short fit on four training queries. Its output is explicitly excluded from scientific analysis. It is not a substitute for a full comparison.

After the feasibility gates pass, export all training/evaluation queries for each outer fold into fresh directories:

```bash
python export_primekg.py --base /path/to/motif_stage3 --outer 0 --full --out /path/to/p29_full_fold0
python run_p29.py timing --data /path/to/p29_full_fold0 --out /path/to/p29_run_fold0
python run_p29.py fit --data /path/to/p29_full_fold0 --out /path/to/p29_run_fold0
```

Repeat for outer folds 1–4, using separate data/result directories. Each fit runs seeds 11, 17 and 31 and all four added arms. Existing results are not overwritten. This is 60 new residual-network fits in total. The reference heads and MOTIF checkpoints are reused, not refitted by P29. A full runtime estimate is not yet available.

Then recheck and analyze:

```bash
python recheck.py /path/to/p29_run_fold0 /path/to/p29_run_fold1 /path/to/p29_run_fold2 /path/to/p29_run_fold3 /path/to/p29_run_fold4
python run_p29.py analyze --out /path/to/p29_analysis --scores /path/to/p29_run_fold0/query_scores.csv /path/to/p29_run_fold1/query_scores.csv /path/to/p29_run_fold2/query_scores.csv /path/to/p29_run_fold3/query_scores.csv /path/to/p29_run_fold4/query_scores.csv
```

The analysis requires matched arms, all five folds and all three seeds. It averages draws and seeds within pathways and resamples overlap groups. Its intervals are screening intervals; settle calibration before the final reserved-set confirmation. A confidence interval containing zero is inconclusive, not proof of equivalence.

## How the outcome determines the next step

If the new network improves on frozen P27a and its structure controls while preserving clean-input performance, repeat the comparison and consider an independent version without MOTIF. If it ties a summary control, report that structure-specific value was not demonstrated. If it loses, preserve the result and consider the distinct published Flock comparator. A JEPA objective or robustness training belongs in a separate experiment on the fixed encoder.

P28's deletion effect is evidence of model dependence. It is not a clinical effect, an accuracy improvement, or proof that the deleted records are wrong. The P29 graphs and artificial checks do not demonstrate medical benefit.
