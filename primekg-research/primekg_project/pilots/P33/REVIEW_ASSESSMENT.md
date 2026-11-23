# Assessment of the external review of P33

Reviewed by Claude (Anthropic), 23 November 2026. The review (written with OpenAI/ChatGPT assistance) and its
covering messages are stored unedited in `review_sources/`.

## Statements to revise: all seven accepted

| Review's point | Assessment | Where applied |
| --- | --- | --- |
| +1.11 is what zero-weighting the known substitute is worth in this frozen procedure, not a ceiling | Correct. Weights other than 0 and 1, retraining and other architectures were not tested. | Results note, findings page, register |
| The remaining 2.5 points are a contrast between procedures, not an unrecoverable bound | Correct. | Same |
| Input reliability is not settled in general | Correct. One detector, direct probability weighting, frozen system; Stage D not run. | Results note (decision), register |
| "The frozen system cannot be the problem" is too strong | Correct. The note now says the frozen system benefits from correct weights, and cites the clean-input control (−0.05) as evidence that fractional weights cost little there. | Results note |
| "Only the ranking loss can teach usefulness" is too strong | Correct. | Results note |
| Graph-near substitutes are not shown to be more damaging | Correct. It was an inference from an undeclared breakdown. P34 declares it as a test. | Results note; P34 plan |
| 46.14% is cross-fitted performance on 746 training pathways | Agreed; this is the project's own wording. | No change needed |

Also accepted: the area under the curve (0.926) is a pooled pairwise measure, not five-way identification
(73.8%); the estimator's outputs were used as weights without a calibration check; the single-stage oracle
gains overlap and are not shares; the order-invariance gate shows stability in the tested cases only.

## The proposed next experiment

**Accepted as the next experiment (P34), with four changes.** The review proposes a small trained graph
network that adds a correction to the frozen system's score on the fixed 256-candidate list, with the five
supplied proteins' signals kept separate, compared with a matched network that merges them and with a
non-graph model of the same size.

1. **Three layers, not two.** P27a's path kinds are up to three edges long. A two-layer network cannot
   represent them, so a null result would be ambiguous.
2. **What the pilot can and cannot see.** The local graph holds the five inputs, the 256 candidates and the
   function terms and pathways linked to them. Paths through proteins outside that set, which P27a's
   whole-graph counts include, are invisible to it. MOTIF reads the same local graph with merged inputs. The
   pilot therefore tests source-preserving learned propagation among the candidates, beyond what MOTIF and
   fixed whole-graph counts already supply. The whole-graph version remains P32.
3. **Nesting.** The correction is trained on the frozen reference score. For training queries that score
   comes from a scorer fitted on those same queries (457 weights), and for test queries it does not. No test
   information reaches the correction, so the estimate is valid; the correction may be slightly conservative.
   Out-of-sample reference scores for training queries would need a third level of nesting. Stated as a limit
   in the plan.
4. **It does not need the Mac.** The pilot runs on the two-core workspace in about three hours. Three of its
   five folds were completed there on 23 November before a time limit (`../P34/STATUS.md`). The Mac matters
   for P32.

## Local compute

The Mac (M3 Max, 16 cores, 128 GB) is well suited. Two corrections to the suggested setup:

- **Versions.** The suggested environment (PyTorch 2.2.2 with NumPy 1.26.4) differs from the package's pinned
  versions (`primekg-pathway-completion/requirements.txt`: PyTorch 2.8.0, NumPy 2.3.5, SciPy 1.17.0, PyTorch
  Geometric 2.4.0). The recorded results were produced with the pinned versions, and the reproduction check
  is only meaningful against them. Use the package's `setup.sh`.
- **`fork`.** The remark about forced `fork` applies to the P33 pilot script. The package's own pipeline uses
  a process pool with an initialiser; whether it runs under macOS's default start method has to be tested.

The review's order (reproduce reference queries on CPU first, then time a real training step, then choose
CPU or GPU) is right. Sparse matrix products are not supported on the Apple GPU in the tested version, so a
GPU path needs message passing written with gather and index-add operations and checked against the CPU.
