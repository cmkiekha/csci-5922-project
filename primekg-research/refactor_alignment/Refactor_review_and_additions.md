# Review of the refactored package, and what was added to Results.html

22 November 2026. Prepared by Claude (Anthropic) for Carol Kiekhaefer, to pass to her mentor.
Package reviewed: `primekg-pathway-completion.zip` (version 1.0). Only `docs/Results.html` was changed.

## 1. What was checked

| Check | Result |
| --- | --- |
| `python -m pytest -q tests` | 8 of 8 pass |
| Recorded training-pathway rows against the rows committed in the project repository (original P26) | 62,664 of 62,664 identical hit counts, seven arms; folds and groups identical |
| Recorded development rows against the committed P25 and P23 rows (MOTIF, MOTIF + rules, rule fusion; hard and clean) | 7,236 of 7,236 identical |
| `python -m pathway_completion all`, from scratch on a separate 2-core machine, pinned versions, Python 3.13 | 25 minutes. Training pathways: 62,664 of 62,664 recorded hit counts reproduced. Development, retrained: MOTIF 47.78%, final system 48.84%, the drift the README states |

The package and the project's records agree for everything the package covers (P18 to P26 as first run).
I read every module and found nothing to correct in the code.

One small defect in the page: hovering the example chart in section 1 showed "Recall@20 13.00%" for a count
of 13 of 29 hidden members. It now shows 44.8%.

## 2. One protocol difference to agree on

The package implements cross-fitting as P26 first ran it: a query's own overlap group is masked, and a
held-out fold is never used as a question. The held-out pathways' membership records still sit in the graph
that the network reads while it trains on other folds and while it scores. An external review raised this on
21 November. P26 was then rerun with every membership record of the held-out fold or folds deleted before
retrieval, graph building and training ("strict" in the project's notes). All later experiments use it.

| Training pathways, out of fold, hard input | Package (as first run) | Strict rerun |
| --- | --- | --- |
| Learned rules | 39.39% | 38.63% |
| MOTIF | 44.79% | 43.66% |
| MOTIF + rules | 45.68% | 44.65% |
| MOTIF + rules minus learned rules | +6.30 [+5.44, +7.14] | +6.03 [+5.23, +6.81] |

No conclusion changes. The development evaluation was not rerun: development records were never in the
graph, but its combiner learned from the original cross-fitted scores. Cost: strict cross-fitting builds
44,760 query rows (2,984 for each of 15 held-out sets) instead of 2,984, estimated at about 75 minutes on two
cores against 21.

## 3. What was added to docs/Results.html

Additions use the page's own data object, chart helper, classes and palette. No section was rewritten.

- **Section 6, new:** the strict rerun, path evidence (P27a, P27b) and the 256-candidate list (P31).
- **Section 7, new:** the record-deletion test of what a prediction depends on (P28), and P29.
- **Section 8, new:** the error budget at two list sizes, and the learned retriever (P30).
- **Decisions chart** (now section 9): eight rows added. Its lede now says the one-point rule applied through
  P26 and that from P27a the declared rule was an interval above zero with a clean-input safeguard.
- **Register** (now section 10): eight entries added, copied field for field from the project register as
  the existing entries were; the stale "NEXT" entry replaced.
- One cross-reference line each in sections 3 and 4, one line under the headline figures, one sentence in
  the footer, three links in the contents row.
- `hbars` accepts an optional tooltip text per bar (one expression changed).

Chart values are read from the committed result tables by a script, and the same script checks every
number in the added text against those tables. The script is kept outside the package. The code behind
sections 6 to 8 is in the project repository's pilot folders, not in this package.

## 4. Statements the newer results touch (not edited)

`Design.pdf` has no source in the zip, so it is unchanged.

| Where | Statement | Since then |
| --- | --- | --- |
| Design §5, "Fixed retrieval list, no expansion" | Longer lists lowered recall for every scorer tested | Those scorers were encoders and a rule fusion. The full system on a 256-candidate rule list: +0.46 [+0.24, +0.71] |
| Design §7 | Next: supply overlap and walk evidence inside the model | Path evidence added after the network: +1.03 [+0.72, +1.41]. The same evidence inside the last two layers: −0.08 [−0.20, +0.05] against adding it at the end |
| Design §3 ③, CLAUDE.md guardrails | Group mask | See section 2 above |
| README results table | Final system: MOTIF + combiner | On training pathways under the strict rule, path evidence and the wider list add about 1.5 points to it. Not yet scored on development pathways |

## 5. Proposed next step for the code (needs a decision)

Bring the package up to the current system instead of adding more pilot scripts: strict masking as the
cross-fitting rule (`masked_membership(u, held)`), the path-evidence scorer and the 256-candidate list as new
arms in `pipeline.py`, each held to the package's own standard of reproducing the recorded per-query hit
counts. This needs one new module for the path counts and a longer pipeline, so it is not started.
The next experiment (a query-conditioned graph network that learns a correction to the rule ordering) would
then be built as arms in the package.
