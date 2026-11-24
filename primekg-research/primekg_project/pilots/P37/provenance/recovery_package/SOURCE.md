# Source of the second P37 delivery

Delivered by Carol Kiekhaefer on 23 November 2026 as `P37_Repository_Package.zip` (97 files, 8.2 MB
uncompressed, SHA-256 `8826d8fd60760e5815f46375fdcd750d74a0e71b85434690b023089f6cabba2f`), with the question
"Is this what is needed for completing the record?". Prepared by another AI assistant working for Carol. Not
produced by Claude. `START_HERE.md` and `PACKAGE_SHA256.json` in this folder are the package's own guide and
manifest; all 96 listed files match the manifest.

Where the package's three parts went:

| Part of the package | Stored | Note |
| --- | --- | --- |
| `repository_additions/.../pilots/P37/` | `pilots/P37/`, unedited, same layout | Code and notes equal the research branch plus `provenance/P37_Final_Implementation.patch`. `results/` and `checkpoints/` are byte-identical to `received/results/` and `received/checkpoints/` from the first delivery. |
| `repository_additions/.../pilots/P35/` | `pilots/P35/`, unedited | 26 files, identical to the research branch, which also holds P35's results tables. |
| `dependency_snapshot/` | not stored | 15 files, identical to the repository's own package, `P33/p33.py` and `P34/p34.py`. |

The branch `research/pathway-disambiguation` (head `adaad88`) was merged before the package was laid over it,
so the original commits and their order are kept. Files in `pilots/P37/` that are Claude's, not the
package's: `REVIEW.md`, `verify_delivery.py`, `replay_check.py`, `compare_replay.py`, `figures37.py`,
`figures/`, `results_check/`, `.gitignore`, `received/SOURCE.md` and this file.
