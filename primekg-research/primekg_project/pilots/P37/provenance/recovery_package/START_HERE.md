# P37: original plan, complete source, results, and ranker provenance

Prepared November 23, 2026 (America/Denver). No experiments were rerun or repository branches changed during this recovery.

## What was recovered

The original protocol and implementation were on the repository's **`research/pathway-disambiguation`** branch. The results-only submission was on **`review/p37-whole-universe-retrieval`**, pull request 16. This package brings the missing materials together without replacing the received archive or its independent review.

The full P37 source consists of the committed source at `adaad88748c088e944101f0ead2b3a07f6f1aa74` **plus** the previously delivered `P37_Final_Implementation.patch`. The patch adds the teacher implementation, shared interval function, final write-up, and diagnostic changes. It applied cleanly to the recovered source. The branch alone lacks those final additions; the patch alone lacks the earlier implementation.

| Need | File in `repository_additions/primekg-research/primekg_project/pilots/P37/` |
|---|---|
| Original primary plan | `PROTOCOL.md` |
| Separate supplemental teacher plan | `TEACHER_PROTOCOL.md` |
| Original source and execution instructions | `README.md`, `retriever.py`, `evaluate.py`, `run.py`, `analyse.py`, `check_model.py`, `diagnostics.py`, `p37_metrics.py`, `teacher.py` |
| Original results write-up | `RESULTS_NOTE.md` |
| Original illustrated Word report | `docs/P37_Whole_Graph_Pathway_Retrieval_Report.docx` |
| Saved results and 19,800 ranked candidate lists | `results/` |
| Six trained P37 retrievers | `checkpoints/` |
| Ranker lineage and exact caveats | `RANKER_PROVENANCE.md` |
| Six recovered reference parameter files | `reference_weights/` |
| New no-training output check | `tools/check_delivery.py` |
| New saved-weight restoration helper | `tools/restore_ranker.py` |
| Original hashes, patch, source history, P35 audit | `provenance/` |

`repository_additions/` also contains the **P35 source dependency**. P37 imports P35's reference loader and variable-input-count scoring function; those modules import other P35 modules. These sources are preserved, not rewritten. They contain historical experiment instructions, which are not a request to rerun P35 or adopt its correction models.

`dependency_snapshot/` preserves the relevant package, P33, and P34 source files from the same pinned revision for comparison. Do not overwrite the active package with this snapshot without reviewing differences. It does not include raw data or the external MOTIF checkout.

The 15 existing dependency files checked against PR 16's recorded head have identical Git blob IDs. The missing dependency is P35, supplied in `repository_additions/`. Thus no replacement of the existing package, P33, or P34 code is needed at that reviewed commit.

## Add to the repository

1. In GitHub Desktop, choose `csci-5922-project` and the P37 review branch (`review/p37-whole-universe-retrieval`, PR 16), or a documentation branch based on it.
2. Open the local repository in Finder. Copy the contents of this package's **`repository_additions`** into the repository root, preserving the folder structure. **Merge folders; do not replace the whole `P37` folder.** Keep its existing `received/`, `REVIEW.md`, `verify_delivery.py`, figures, and review outputs.
3. If Finder reports an existing file with the same name, stop that file's replacement and compare its contents. This package was prepared against PR 16 head `6a678c1a47a8d478af2265b9c7d9258930c3b7c6`; the branch may have changed since.
4. Review the changed files in GitHub Desktop. The intended additions are under `pilots/P37` and the required `pilots/P35` source folder. Commit with a message such as **Document P37 source, results, and reconstructed ranker provenance**.

No change is required in `alsayed_original/`. The existing `received/` copy stays as the record of what was originally delivered. `results/` here duplicates that archived output in the layout expected by the original P37 scripts; it is not a second experiment.

## A short results summary

P37 asked whether learning from visible pathway sets could improve selection of 256 proteins from the full eligible population, before the same frozen model ranked the final 20. On one exploratory outer fold (132 pathways, 88 groups), the learned set selector scored **45.22%** versus **45.74%** for the current rule selector: **−0.52 recall percentage points [−1.00, +0.03]**. It did not meet its advancement rule. It also did not outperform the matched additive model. Keep the current selector.

A separately planned teacher diagnostic, using two additional genuine input proteins on a common candidate pool, improved recall by **+4.80 points [+2.51, +7.55]**. That demonstrates value from additional information under that diagnostic, not a successful five-input student. The original report's proposed P38 study is historical next-step text; this recovery does not update later pilots' conclusions.

## Verify the stored outputs first

From the repository root, with NumPy and pandas available:

```bash
python primekg-research/primekg_project/pilots/P37/tools/check_delivery.py
```

This was run successfully during recovery. It checks 29 source-file hashes (23 P37 files plus six reference weight files), all 19,800 ranking arrays for shape and unique candidate IDs, 60 summary cells, 24 grouped recall contrasts, and the 3,168 baseline hit counts against the P35 audit. It does not rerun the neural models or re-derive membership labels from PrimeKG.

## Reproduce scores using the recovered reference

Use the project's pinned compatible environment and existing graph data. The original `setup.sh` is a Linux script; do not assume it is a tested macOS installer. The archived environment and exact checkpoint identity are documented in `RANKER_PROVENANCE.md`.

Restore the saved ranker parameters into a fresh cache:

```bash
p=primekg-research/primekg_project/pilots/P37
python "$p/tools/restore_ranker.py" \
  --package primekg-pathway-completion \
  --cache primekg-pathway-completion/cache/p37_restored_reference
export P35_CACHE_DIR="$PWD/primekg-pathway-completion/cache/p37_restored_reference"
```

P37's original `analyse.py` compares full rankings against the P35 query caches. Rebuild those caches with the restored weights, explicitly selecting the already documented reconstructed reference:

```bash
export P35_LOCAL_REFERENCE=1
python primekg-research/primekg_project/pilots/P35/queries.py primekg-pathway-completion 0
python primekg-research/primekg_project/pilots/P35/queries.py primekg-pathway-completion 1
```

These commands score and prepare examples; they do not fit reference weights. They also prepare P35 paired-query caches because that is what the original script does. Check the resulting audit against the saved P35 audit before treating a new runtime as a reproduction.

To reuse P37's six fitted retrievers and rescore, select separate output locations:

```bash
export P37_CACHE_DIR="$PWD/primekg-pathway-completion/cache/p37_replay"
export P37_RESULTS_DIR="$PWD/primekg-research/primekg_project/pilots/P37/replay_results"
mkdir -p "$P37_CACHE_DIR"
cp "$p"/checkpoints/*.pt "$P37_CACHE_DIR/"
for chunk in 0 1 2 3 4 5 6 7 8 9 10 11; do
  python "$p/evaluate.py" primekg-pathway-completion "$chunk"
done
python "$p/analyse.py" primekg-pathway-completion
python "$p/check_model.py" primekg-pathway-completion
python "$p/diagnostics.py" primekg-pathway-completion
python "$p/teacher.py" primekg-pathway-completion
```

Use new directories for a changed configuration; the original launcher resumes from existing cache files without a full configuration fingerprint. The commands above are a documented replay route, not a claim that network replay was executed during this recovery. To refit retrievers deliberately, use a separate empty P37 cache and the original `run.py` instructions.

## What remains externally required

- The existing reduced PrimeKG input `primekg-pathway-completion/data/edges.npz`, node-name mapping, and historical result inputs used by the P35 audit.
- The pinned MOTIF repository and released `motif_3g.pth` checkpoint.
- The compatible project Python environment.

The original P35 full `half0.pt` / `half1.pt` caches were not in the recovered archives. They can be regenerated from the recovered reference, as above. The trained reference parameter files themselves **are included**. No historical ranker weights were silently substituted for this reconstructed reference.
