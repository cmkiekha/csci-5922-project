# Where P37's ranking weights came from

Documentation recovered on November 23, 2026 (America/Denver). This note distinguishes saved artifacts, source-code evidence, and checks performed during recovery.

## The short answer

P37 trained **new candidate selectors**, not a new final ranker. Its final ranker was the **locally reconstructed fold-0 P31-B procedure created for P35**. It combines an adapted MOTIF graph network with a small trained model that reads the network score, two rule scores, and eight kinds of path evidence. P37 loaded and froze one such reference for each seed, 11, 17, and 31.

The weights are recoverable. The six files in `reference_weights/` were extracted unchanged from **P35_Trained_Models_and_Detailed_Results.zip**. They are separate from P37's six set/additive **retriever** checkpoints in `checkpoints/`.

## The complete lineage

| Stage | Source and operation | What was retained for P37 |
|---|---|---|
| Published initialization | Authors' [MOTIF repository](https://github.com/HxyScotthuang/MOTIF), revision `30b2ff3c64892a14f1715b3e929855fc1abd2c81`; `ckpts/motif_3g.pth` | Unchanged pretrained relation model and early entity layers; initialization of the later layers and neural scoring head |
| Project adaptation | `P35/reference.py:build(0)` reconstructs the strict outer-fold-0 model from the project package's `backbone.py` and `config.py` | Fine-tuned final two entity message-passing layers and neural scoring head, seeds 11, 17, 31 |
| Final evidence combiner | `P35/reference.py:build(1..4)` produces inner-held-fold predictions; `scorer()` calls `evidence.fit` on those predictions and path evidence | Trained small scorer plus all normalization constants for each seed |
| Saved reference | `P35/export_run.py` compares each adapted state with the released initialization and exports every changed tensor | `outer0_motif_changed_SEED.pt` and `scorer_SEED.pt` |
| P37 evaluation | `P37/evaluate.py` imports `P35/reference.py:load_reference`; `rank_list` rebuilds the query graph and inputs for each candidate list | The same frozen reference within each seed across all five selectors |
| Supplemental teacher | `P37/teacher.py` uses seed 11 and supplies additional input proteins | Same frozen ranker; no teacher weight fitting |

**Changed tensors are full replacement values, not numerical differences to add.** Restore the released model, replace the named state-dictionary entries, and load the complete state. The supplied restoration helper performs this operation.

## Files and identifiers

The released MOTIF checkpoint's SHA-256 is:

```text
0f2e4f7d21e01dc7c54d10b0db1a5de55c467a76f4ea2708f3ce6556a7654f8c
```

The pretrained checkpoint itself is not duplicated in this package. Obtain it from the pinned MOTIF checkout used by the project. The project's loader checks its hash.

For **each** seed in `11, 17, 31`, the recovered files are:

| File | Meaning | Restored cache file |
|---|---|---|
| `reference_weights/outer0_motif_changed_SEED.pt` | Saved replacement tensors for fine-tuned MOTIF parameters | `net_0_SEED.pt`, after combining with the released initialization |
| `reference_weights/scorer_SEED.pt` | Complete trained evidence scorer and normalization constants (`state`, `mu`, `sd`, `emu`, `esd`) | `scorer_SEED.pt`, copied unchanged |
| `checkpoints/set_SEED.pt` | P37's learned set-based retriever | P37 cache `set_SEED.pt` |
| `checkpoints/additive_SEED.pt` | P37's matched additive retriever | P37 cache `additive_SEED.pt` |

The P35 source archive also contains correction models and six-view models. **Those models are not part of P37's final ranker.** P37 uses the reconstructed baseline before those experimental corrections.

## How the reference was trained

The outer evaluation fold contained 132 pathways in 88 overlap groups. The other 614 training pathways supplied the reference network's fitting examples. All membership records of the held-out fold were removed; each fitting query also removed its own overlapping pathway group. Development and reserved pathway membership records were excluded by the project data construction.

The network started from the released MOTIF weights. The relation model and first four entity layers remained frozen; the last two entity layers and neural scoring head were adapted. Training used hard-input draws 20–23, one pass per draw, a pairwise softplus loss, AdamW learning rate `1e-4`, weight decay `1e-4`, and gradient clipping at `1.0`. These settings come from the recovered `reference.py`, `backbone.py`, and `config.py`.

For the final scorer, each remaining training fold was scored by an inner network trained with **both outer fold 0 and that inner fold excluded**. Thus the scorer learned from network predictions made without fitting on the scored pathway's fold. Its features were MOTIF/vote/walk score features and eight path-evidence types (`P`, `PP`, `F`, `M`, `PF`, `FP`, `PM`, `MP`). It used the package's evidence-scoring network, 15 passes, batch 64, AdamW learning rate `0.003`, and weight decay `1e-4`. Its saved standardization constants are part of the reference and must be retained.

These are the reference's adaptation settings. P37's **retrievers** instead used 15 passes, batch 32, learning rate `0.003`, and 437 trainable parameters per arm. They are different fitted components.

## What “same ranker” does and does not mean

Within a seed, all P37 selectors used the same parameter values. Changing the candidate list still changes the local query graph, path-evidence normalization, and candidate score features. Therefore a shared candidate can receive a different score under another list. Frozen weights do not imply an unchanged numerical score vector.

P37's reference is a **P35 reconstruction**, not an exact replay of the earlier historical P31 checkpoint files. The saved P35 audit contains 112 different top-20 hit counts out of 3,168 ordinary query–seed records: 3,056 match the historical archive. The P37 baseline hit counts match the reconstructed P35 audit in all 3,168 records; this was checked again during this recovery.

The original P37 `analyse.py` additionally asserts equality of all 256 ranking positions against the original P35 `half0.pt` and `half1.pt` cache records, and the original `checks.json` reports 3,168 matches. Those cache files were not included in the recovered archives, so that full-order claim was **not independently rerun here**. This is different from claiming full-order equality to historical P31.

## Restore without retraining

In the project's compatible environment, after integrating this package, use a new empty cache:

```bash
python primekg-research/primekg_project/pilots/P37/tools/restore_ranker.py \
  --package primekg-pathway-completion \
  --cache primekg-pathway-completion/cache/p37_restored_reference

export P35_CACHE_DIR="$PWD/primekg-pathway-completion/cache/p37_restored_reference"
```

This restores three complete backbone states and copies three scorers. It verifies the recovered source-file hashes and the released MOTIF hash. It does not fit any model. The scorer files contain trusted project PyTorch/NumPy serialized objects, as expected by the original loader.

The original end-to-end analysis also expects `half0.pt` and `half1.pt`. These can be regenerated with the restored reference through `P35/queries.py`; see the package-level `START_HERE.md`. Regenerating them is an evaluation/cache task, not ranker training.

## Verification limits

During this documentation recovery, all 23 hashed files from the P37 archive and all 41 hashed files from the P35 archive passed their original SHA-256 checks. The six reference weight files in this delivery are byte-identical to their source archive entries. Saved-output checking reproduced all 60 summary cells and 24 recall contrasts and reconciled the 3,168 baseline hit counts with P35.

The new restoration helper was syntax-checked; it was not executed against MOTIF in this workspace, which does not have PyTorch installed. No new fit, network forward pass, or claim of bitwise historical reproduction is made. `provenance/P35_environment.json` records the original reconstruction environment, not this recovery environment.

## Suggested manuscript or repository wording

> P37 compared five candidate-selection procedures using the same frozen, seed-matched fold-0 ranker. This ranker was the P35 reconstruction of the strict P31-B procedure: released MOTIF weights were partially fine-tuned on the outer training folds, and a path-evidence combiner was fitted using inner-held-fold network predictions. The reconstruction differed from the historical archive in 112 of 3,168 top-20 hit counts; all P37 arm comparisons used the common reconstructed reference. The exported reference comprises the released initialization, saved replacement tensors for the adapted parameters, and complete scorer states with their normalization constants.
