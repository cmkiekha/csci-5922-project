# Working together on this project

Our shared aim is to understand which model changes improve recovery of missing biological knowledge. A well-explained null result is useful. Code, experimental decisions and interpretations should be reviewable together.

## Before changing anything

Read the [project introduction](README.md), [experiment index](docs/EXPERIMENTS.md) and any existing repository instructions. Use the accepted protocols as the starting point. Keep the 125 reserved pathways unscored until the final protocol is fixed.

Create a branch for your change. A branch keeps a proposed change separate until the team reviews it. For example, from your existing clone:

```bash
git switch -c experiment/teacher-information-diagnostic
```

Use a different descriptive name for a different task. Check your current branch and working changes before switching; do not overwrite someone else's uncommitted work.

## Before a scientific experiment

Complete [EXPERIMENT_PLAN.md](primekg-research/templates/EXPERIMENT_PLAN.md) with a new identifier. State the hypothesis, primary comparator, information each method may use, trainable components, candidate policy, optimization budget, seeds, metric and decision rule. Use training-group subdivisions for tuning; additional decisions based on the repeatedly inspected development set remain exploratory.

Distinguish a graph change from a downstream feature change. If graph links change, rebuild the dependent graph motifs and cached representations. If candidate retrieval also changes, label the comparison as a change to the full procedure instead of attributing all improvement to the ranker.

## During and after a run

Use a new output folder or a separate copy/worktree for scripts that reuse output filenames. Record the source commit, data/checkpoint identities, environment, training log, per-query predictions, runtime and all prescribed seeds. Retain technical failures with the reason they were excluded.

Complete [RESULTS_NOTE.md](primekg-research/templates/RESULTS_NOTE.md). Explain the result in ordinary language. Report absolute recall, recovered-member counts, difference from the strongest matched comparator, uncertainty interval and seed variation. A favorable single example or seed is not the overall result.

Update both structured versions of the central experiment register (CSV and JSON), and refresh or clearly date its rendered HTML. Use consistent experiment identifiers; earlier packages reused some pilot numbers, so preserve their existing namespaces.

## Review and publish code changes

Inspect the changed files and run checks relevant to the change. Documentation changes need link/numeric checks; model changes need relevant implementation checks and matched prediction replay. Do not rerun expensive training solely to validate an unrelated wording edit.

Stage only the intended files, commit with a descriptive message, push your branch, and open a pull request. In the pull request, explain the problem, the change, the validation and any scientific limitations. Ask another team member to review before merging according to the repository's rules.

Do not commit credentials, local environments, raw multi-GB data or generated caches. Use the included size check and companion checkpoint assets. Respect the repository's existing access, licensing and branch settings; this organization package changes none of them.

## Suggested responsibilities

| Responsibility | Concrete deliverable |
| --- | --- |
| Evidence and retrieval | Verified masks, candidate coverage and split checks |
| Model and training | Trainable-parameter audit, gradient checks and matched fits |
| Evaluation and interpretation | Paired summaries, uncertainty, seed variation and readable results note |

These are responsibilities, not fixed assignments to people. Rotate or combine them to match the team's interests, and cross-review work across roles.
