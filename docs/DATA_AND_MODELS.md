# Data and saved model files

## What is already included

The current working tree contains the reduced real PrimeKG graph at `primekg-research/motif_stage3/data/pilot/edges.npz`, the input-construction code, recorded split logic, labels, protocols and result CSVs. The full raw PrimeKG CSV is not required to run the supplied short demonstration.

| Source relationship | Recorded pairs |
| --- | ---: |
| Protein–pathway membership | 42,646 |
| Protein–protein interaction, undirected | 321,075 |
| Protein–molecular-function annotation | 69,530 |

Computational message edges may include reciprocal and symmetric roles, so their count differs from these source-pair counts. Do not compare the two without specifying the convention.

The dataset and source documentation are at [PrimeKG](https://zitniklab.hms.harvard.edu/projects/PrimeKG/). The complete historical collection also preserves `PrimeKG_pilot_studies_reviewed.zip`, containing `PrimeKG_pilot_studies/kg.csv` (981,751,236 bytes uncompressed). That original archive remains separate from the small Git working tree.

## Restore the project checkpoints

Get `PrimeKG_Runtime_Assets.zip` from the supplied project collection or a team Release containing it. The asset is 45,960,625 bytes. Its SHA256 is:

```text
daf3d1a5543bfe7a1161cb575a93c4f845042bb232280860e8cbad07e135645d
```

From `primekg-research`:

```bash
python3 tools/restore_assets.py /path/to/PrimeKG_Runtime_Assets.zip
```

The tool checks all 48 expected checkpoint paths, byte counts and SHA256 hashes against [assets_manifest.json](../primekg-research/assets_manifest.json) before writing. It keeps existing identical files and refuses to overwrite differing files. Some checkpoints belong to documented technical attempts retained for audit; use the accepted `results/` locations specified in each protocol.

The `.pt` files are saved parameters, not training data. Use the trusted supplied files; checksum verification confirms identity and is not a universal guarantee for arbitrary serialized files from elsewhere.

## The official MOTIF starting model

`motif_stage3/setup_next.sh` retrieves [the official source repository](https://github.com/HxyScotthuang/MOTIF), pins commit `30b2ff3c64892a14f1715b3e929855fc1abd2c81`, and prepares the CPU environment. It uses the published `motif_3g.pth` checkpoint. The model loader verifies this SHA256:

```text
0f2e4f7d21e01dc7c54d10b0db1a5de55c467a76f4ea2708f3ce6556a7654f8c
```

This published starting model and the later project-fitted checkpoints are different artifacts. Restoring the project asset does not replace the setup step that retrieves upstream MOTIF.

## Keep large files out of ordinary Git history

The existing `primekg-research/.gitignore` excludes `.pt`/`.pth` files, ZIPs, raw `kg.csv`, environments, upstream code and generated caches. The reduced `edges.npz` remains tracked deliberately. Ignore rules do not remove files already committed in an existing repository.

Run the file check from the repository root before staging the handoff:

```bash
python3 primekg-research/tools/git_preflight.py
```

The check reports prospective file sizes and common credential filenames. It is not a comprehensive secret scanner and does not inspect historical Git objects. For team distribution, attach model and archive assets to a reviewed Release and record their checksums. This package does not claim that those assets have already been uploaded to GitHub.

Retain [source acknowledgements](../primekg-research/motif_stage3/THIRD_PARTY_NOTICES.md) and applicable data/upstream terms. The organization package does not grant a new license to the project, upstream source or data.
