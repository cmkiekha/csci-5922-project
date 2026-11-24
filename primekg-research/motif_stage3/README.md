# MOTIF experiments P18 through P20

This package implements three primary development experiments and one follow-up sensitivity control on the same real PrimeKG subset and held-out pathway groups used in P15–P17. The reserved pathways remain unscored. The interactive HTML report explains each experiment before its results.

## Questions

1. P18: Does adapting the final two graph layers improve on training only the final scoring head?
2. P19: Does training with a whole evidence family missing improve recovery when that family is absent at evaluation, compared with matched random deletion?
3. P20: Does adaptive weighting of relation-specific messages inside the final two GNN layers improve on the ordinary model and a relation-only message-weight control?

The message gate in P20 is our tested extension to MOTIF, not an implementation from the original paper. Its coefficients scale aggregated messages for a receiving node and relation type. It is not individual-edge GAT attention, the earlier clue-output gate, JEPA, a sequence model, or a physics-informed model.

## Reproduce

For teaching without training, open PrimeKG_MOTIF_Results_Tutorial.ipynb from the root of this unzipped package. The saved outputs are included. Its analysis cells need NumPy, pandas and IPython; a Jupyter or VS Code notebook environment can execute them. They recompute results from saved CSVs and never score reserved pathways. After GNN environment setup, `python run_demo.py` performs actual checkpoint inference on one prespecified development pathway without the large cache.

Use Linux x86_64 and Python 3.12. A native Mac installation has not been tested. Allow approximately 12 GB free disk and 10 GB RAM for this merged-view cache implementation; preparation and fitting were CPU based. Run commands from this directory:

    python3.12 -m venv --system-site-packages .venv
    source .venv/bin/activate
    bash setup_next.sh
    python next_stage.py checks
    python next_stage.py prepare --workers 4
    python next_stage.py train --arms partial,head_only
    python analyze_next.py
    python next_stage.py train --arms family_drop,random_drop
    python analyze_next.py
    python next_stage.py train --arms static_gate,message_gate
    python analyze_next.py
    python prepare_membership_control.py --workers 4
    python next_stage.py train --arms random_bio_drop
    python analyze_next.py

The reference has two different reproducibility checks. Saved checkpoints must replay all prior per-query hit counts exactly. Fresh training is compared separately with archived training; a mismatch triggers independent checks of the original trainer and saved checkpoint replay. Inspect results/reproduction_check.json, results/reproduction_validation.json and reproduction_amendment.json. The current run had small retraining drift, so every new contrast uses the freshly trained reference. Do not interpret a run that fails the amended validation. Each train command saves final weights and evaluates all five existing development conditions. Existing files with the same names are overwritten: copy this package before a new scientific run. Cache checksums reject preparation-code or graph changes; use a new cache for modified designs.

## Matched evidence and selection

See next_protocol.json for the decisions fixed before outcomes. The original protocol.json and source modules are retained for comparability. There are 746 training pathways and 134 development pathways, with connected membership-overlap groups kept intact across splits. Each training query loses its entire overlap group before retrieval or message passing. We retrieve the union of top64 pathway votes and top64 graph-walk candidates, without inserting hidden targets.

All training conditions use the full permitted graph for retrieval, then retain that candidate pool during graph deletion. P19 is a conditional scorer robustness experiment, not an end-to-end missing-data pipeline. Random deletions match directed message-edge count, group reciprocal roles together, and preserve both symmetric PPI base orientations. Query attachments are protected. Node degrees and topology are not matched. Its count-constrained sampling is randomized but not uniform over every possible subset.

## Models and optimization

All arms start with the pinned published MOTIF checkpoint. Four epochs use clue draws20–23; seeds11,17,31 determine paired training order. All use AdamW lr1e-4, weight decay1e-4, and gradient clipping1. The final epoch is evaluated without early stopping or best-seed selection.

- head_only: all graph weights fixed, head trainable.
- partial: final two graph layers and head trainable.
- family_drop and random_drop: the same partial architecture, with different training graphs.
- static_gate and message_gate: partial architecture plus two 192-to-16-to-1 MLP gates, one per trainable graph layer. Scaling is 2*sigmoid(output); zero final weights initialize every multiplier to1. The relation-only control (named static_gate in code) sees relation features only. Its coefficient is constant across receiving nodes for a given relation in one query, but can vary between queries because relation representations are graph dependent. The adaptive gate also sees receiving-node state and incoming aggregate. Both gates have the same parameter count, but differ in information and functional flexibility.

Both graph-deletion arms share the same prespecified intact/family assignment per query. The design assigns probability0.5 to intact graphs,0.25 to noPPI and0.25 to no molecular-function annotations. Realized counts are reported. Relation patterns and frozen graph features are recomputed after every graph edit.

## Metrics and uncertainty

Recall@20 divides recovered scored hidden members by all scored hidden members, including those outside the shortlist. It is not precision. The historical answer mask sets aside all five initially sampled members and the replacement; denominator is pathway size minus5. Mean pathway recall weights pathways equally. Raw hits count repeated target occurrences and cannot be divided by the pooled denominator to reproduce mean pathway recall.

Intervals use 5,000 paired bootstrap resamples of whole overlap groups, after averaging repeated clue draws and fitted seeds within pathway. They are exploratory development intervals, conditional on the fitted seeds and not adjusted for all comparisons. Reserved confirmation remains separate.

## Important files

- next_stage.py: preparation, training, evaluations and mechanism checks.
- next_protocol.json: prospective experimental decisions.
- analyze_next.py: summaries, seed ranges, raw hit counts and paired intervals.
- results/: checkpoints, per-query predictions, training logs, diagnostics and audit checks.
- prior_results/: preserved P15–P17 results used for exact reproduction and reference.
- data/pilot/edges.npz: reduced real PrimeKG relationships, not a synthetic graph.
- motif_core.py, stage2.py, walk_common.py: unchanged prior model and input logic.
- CPU_IMPLEMENTATION_NOTE.md: sparse operator convention and correction from the prior audit.

## Scope

The task recovers recorded pathway memberships from static graph evidence. It does not predict ICU trajectories or recommend treatments. Neither a high score nor a learned gate coefficient establishes causal biological importance. The experimental extensions are exploratory contributions, not claims that learned message weighting or graph dropout are new general ideas.

The source arrays contain 42,646 membership pairs, 321,075 unique undirected protein-interaction pairs and 69,530 molecular-function pairs. Local graph construction introduces symmetric and reciprocal message roles; source-pair counts are therefore different from message-edge counts. Protein identities may be shared across pathway splits. This is held-out pathway completion, not a benchmark requiring all-new protein identities.

## Rebuild the teaching artifacts

`plot_next.py` reads the saved result CSVs to make the five figures. `build_report.py` needs pandas, matplotlib, python-docx and nbformat; it creates the HTML, Word brief and notebook source. `execute_notebook.py` runs every notebook code cell in an in-process IPython shell and saves actual outputs. It uses this method because the execution environment did not permit a separate notebook kernel to create sockets. Report generation is separate from model training. The HTML navigation logic and embedded figures were checked; a full browser layout test was unavailable in the execution environment. The eight-page Word document was rendered and visually inspected.

## P19b follow-up control

After the first P19 result, we added random_bio_drop: count-matched random deletion restricted to PPI and molecular-function links, preserving all background pathway-membership links. See P19b_followup_protocol.json for timing and the comparison. This is explicitly a post-primary development sensitivity analysis, not an independent confirmation. Its preparation script is prepare_membership_control.py.
