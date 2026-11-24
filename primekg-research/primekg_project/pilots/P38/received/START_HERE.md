# Training a five-protein student with a seven-protein teacher (P38)

Read P38_Protocol.md for the experimental design and P38_Five_Clue_Student_Results.docx for the findings and interpretation. The original study README.md explains the models, candidate rankings and metrics. The stored query data and fitted weights support numerical checks without retraining. The primekg-pathway-completion directory contains the input graph, project code, historical reference data and pinned upstream code and checkpoints.

## Verify this release

Extract the ZIP and run these commands from the P38 directory. The checksum command uses standard-library Python. The model verification command uses the compatible project environment (see primekg-pathway-completion/setup.sh and README.md).

    python verify_release.py
    export P38_WORK="$PWD"
    python code/pilots/P38/verify_p38.py "$PWD/primekg-pathway-completion"

The original ZIP contents are preserved. Its checksum manifest is retained under provenance/. The supplemental inputs, report, and package dependencies are covered by SHA256.json. To repeat training, select a fresh P38_WORK directory and follow the stage instructions in README.md.
