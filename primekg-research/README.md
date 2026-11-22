# Recovering missing biological knowledge with graph learning

Can a graph neural network recover missing pathway members from a few starting
proteins and remain useful when biological evidence is incomplete?

This working folder uses a reduced real PrimeKG graph and published graph-learning
backbones. The current reader guide summarizes completed work through P30;
P31 is reported as running and has no results in that guide. Earlier stages and
cold-drug experiments remain in their original locations. The 125 reserved
pathways remain unscored.

## Start here

**New to the project? Read [one plain-language research guide](START_HERE_FOR_PEOPLE.md).**
It explains the question, the key experiments and their implications, and includes
the full presentation script. You do not need to read the pilot folders first.
The linked visual deck uses diagrams and charts, with detailed speaking notes.

The links below are technical resources or earlier teaching editions; their
experiment status may predate P30.

- [Student guide](STUDENT_GUIDE.html): definitions, real inference, small training exercise and controlled model development.
- [Student presentation](docs/PrimeKG_Student_Presentation.html): download/open locally to use its tabs.
- [Experiment register](docs/PrimeKG_Experiment_Register.html): central 40-entry experiment history; editable CSV/JSON alongside it.
- [Research proposal](docs/PrimeKG_Research_Proposal_and_Pilots.html).
- [GitHub handoff](GITHUB_GUIDE.html): copy into an existing repository, share large assets and invite collaborators.
- [Results notebook](docs/PrimeKG_P21_P22_Student_Notebook.ipynb): explore saved results without training.

## Run a short demonstration

Read the student guide for the tested Linux/Python 3.12 environment. Restore
`PrimeKG_Runtime_Assets.zip` using `tools/restore_assets.py`, install with
`motif_stage3/setup_next.sh`, then activate that environment and run:

```bash
python tools/student_lab.py inspect-data
python tools/student_lab.py demo --output runs/my_demo
python tools/student_lab.py smoke-train --steps 12 --output runs/my_training
```

These new wrappers preserve archived result files. The 12-update exercise is
an engineering check, not a new scientific performance result. The demo uses
one prespecified development query, not a hand-picked successful pathway.

## Layout and provenance

`motif_stage3/` retains the original P18–P20 code; `primekg_project/pilots/`
contains the subsequent experiments. `docs/` contains the latest saved standalone teaching editions,
with local HTML links where a matching document is included. `tools/` provides
the new teaching and packaging utilities. `templates/` supports planned
experiments and plain-language result notes. `validation/` records the handoff's
executed checks. Scientific data/code were not altered for this handoff.

Some older embedded documents describe an earlier experiment stage. Use the
current register to distinguish accepted findings from superseded assumptions.
`original_package_README.md` retains the original P21/P22 reproduction commands.
Run scientific training in a separate copy because those legacy scripts reuse
output names. Report-generation scripts can depend on their original authoring
workspace and are not required for model training.

Saved checkpoints are external companion assets, verified by
`assets_manifest.json`. The small audited `edges.npz` is included. Raw PrimeKG,
upstream MOTIF, Python environments and reproducible caches are not bundled
into Git. `.gitignore` keeps them out of normal history. No open-source license
is assigned to the team's work by this handoff; retain the acknowledgements
and applicable source terms in `motif_stage3/THIRD_PARTY_NOTICES.md`.

## What the evidence currently supports

Under the strict P26 evidence policy, MOTIF plus learned rules improved average
Recall@20 by 6.03 points over learned rules alone. P27a's typed, input-specific
path summaries added 1.03 points. The tested P27b and P29 architectural additions
did not improve the strongest reference. In P30, a longer rule-selected candidate
list improved final recall by 0.77 points on one input draw, while the tested small
learned retrievers did not beat rules at the same list size.

These are development findings, with different comparisons and evaluation
conditions—not gains to add together. See the [reader guide](START_HERE_FOR_PEOPLE.md)
for intervals, limitations and source reports. The work evaluates recovery of
recorded pathway memberships, not proven drug efficacy or causal biology.
