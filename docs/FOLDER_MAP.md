# Folder and file map

The repository has a short navigation layer and a preserved experimental implementation. Descriptive documents can be reorganized without relocating code whose relative paths are part of reproducibility.

## Where to look

| Location | Contains | How to use it |
| --- | --- | --- |
| `README.md` | Research question, aims, status and links | First page for students and the mentor |
| `docs/` | Brief explanations and navigation | Orient yourself before opening detailed results |
| `CONTRIBUTING.md` | Branch, experiment and review workflow | Read before changing methods or fitting models |
| `primekg-research/docs/` | Current presentation, proposal, notebooks and experiment register | Detailed teaching and reporting |
| `primekg-research/motif_stage3/` | Shared model implementation and P18–P20/P19b scripts | Main audited starting point for development |
| `primekg-research/motif_stage3/data/pilot/edges.npz` | Small reduced real PrimeKG input | Required input for the current neural demonstration |
| `primekg-research/motif_stage3/results/` | Saved P18–P20/P19b CSVs and audit records | Compare reported outcomes; restored checkpoints also occupy this directory but are ignored by Git |
| `primekg-research/motif_stage3/prior_results/` | Preserved earlier prediction records | Reproduction and historical comparison |
| `primekg-research/primekg_project/pilots/P21/` | Experiment removing evidence before candidate retrieval | Study the effect on the whole prediction procedure |
| `primekg-research/primekg_project/pilots/P22/` | Aligned/shuffled teacher-target experiment | Study the tested latent objective and its controls |
| `primekg-research/tools/` | Student lab, checkpoint restoration and Git preflight | Short demonstrations and packaging checks |
| `primekg-research/templates/` | Plan and interpretation templates | Create a new experiment record |
| `primekg-research/validation/` | Executed packaging and student-exercise checks | Software validation, not additional scientific evidence |
| `primekg-research/runs/` | New student outputs, created by the wrapper | Local work; ignored by Git |

## Which document is authoritative

- The **central experiment register** is [Experiment_Register.csv](../primekg-research/docs/Experiment_Register.csv), with the structured [JSON version](../primekg-research/docs/Experiment_Register.json) alongside it. Keep these synchronized. The [HTML register](../primekg-research/docs/PrimeKG_Experiment_Register.html) is a presentation of the record and should be refreshed or explicitly dated when entries change.
- The **current proposal** is [PrimeKG_Question_First_Proposal.docx](../primekg-research/docs/PrimeKG_Question_First_Proposal.docx); its [HTML discussion](../primekg-research/docs/PrimeKG_Research_Proposal_and_Pilots.html) provides additional navigation and figures.
- **Exact methods** belong to each experiment's protocol and implementation. The short README is an orientation, not a substitute for those files.
- **Historical reports and archives** remain valuable for provenance but may describe superseded assumptions. Use the register and technical amendments to interpret them.

## Where new work goes

Use a Git branch for code changes. Copy the experiment-plan template and name the new document with an agreed unused experiment identifier. Keep the protocol, implementation, accepted result tables and interpretation together. Use a separate output directory or worktree for actual runs so the legacy scripts do not overwrite accepted results.

Preserve failed technical attempts with their exclusion reason. P22's `technical_attempt_01` is such an audit record; it is not another accepted scientific comparison. Label exploratory follow-ups as follow-ups rather than silently changing the original hypothesis.

The complete collection's `archive/` folder holds the 90 recovered original files, including early cold-drug work. Keep these large packages in the project collection or a Release rather than duplicating them in normal Git history. No archive files are deleted by this organization.

## Why the existing code folders retain their names

Names such as `motif_stage3` and `primekg_project/pilots` came from the experimental releases. Their scripts use paths relative to those directories. Renaming them purely for appearance could break imports, data loading or result locations. A future code refactor should be a separate tested change, with checkpoint replay and unchanged predictions established before scientific comparisons resume.
