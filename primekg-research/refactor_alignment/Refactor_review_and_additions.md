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

## 5. Next step for the code (agreed with Carol on 22 November; your view is invited)

Bring the package up to the current system instead of adding more pilot scripts:

- strict masking as the cross-fitting rule (`masked_membership(u, held)`), with the original rule kept under
  a named constant so that version 1.0's recorded rows still reproduce;
- the path-evidence scorer (eight path kinds for each supplied protein) as a new arm;
- the P31 candidate selector. It is the two rules' ordering (the better of a protein's two ranks) cut at 256,
  which a larger `POOL_PER_RULE` does not reproduce;
- acceptance: the recorded per-query hit counts of the strict rerun, P27a and P31 reproduce exactly, and
  per-candidate scores agree with those saved for P31.

Strict cross-fitting needs rows for 15 held-out sets, so the row cache has to be keyed by held-out set and
kept small. The next experiment (a query-conditioned graph network that learns a correction to the rule
ordering) would then be built as arms in the package.

## 6. A second review, and what was merged from it

An OpenAI assistant reviewed the same package independently and produced its own `Results.html` and an
eight-page `Design.pdf`. Its text is stored unedited in the project repository
(`refactor_alignment/review_sources/`). Both reviews found the masking difference and recommend the same
order of work.

| From the second review | Status |
| --- | --- |
| The 125 reserved pathways form 94 overlap groups; Design §6 says "125 groups" | Checked: 436 / 93 / 94 groups for 746 / 134 / 125 pathways |
| A probe leaves 5,922 held-fold membership records visible to a query | Checked: that is the first training query. Over all 746 the figure runs from 2,342 to 6,582, median 4,115 |
| 48.85% and 46.14% are different evaluations, not a decline | Added under the headline figures |
| "Historical scope" sentence on the P24, P25 and P26 register entries | Added, and added to the project register |
| P31's 1,880 is a net reduction, not a count of lost members | Added, with the identity-level audit |
| A longer list is not a list-size setting | Added to section 6 of the page and to section 5 above |
| New title, summary and headline figures (46.14%) | Not taken. The page leads with what the package reproduces until the port is done |
| New sections placed after the register; P32 design table in the results page | Not taken. The design belongs in the design document |
| Its change to the comparison function, two new JSON files, README edits | Not seen; only the two documents were supplied |

Its `Design.pdf` keeps pages 1 to 5 and adds a three-page addendum. That addendum is suitable to adopt after
three edits: the primary comparison of the next experiment is the complete procedure (network used for both
selection and ordering), as agreed on 22 November; "checks not completed" should give way to the full rerun
in section 1 above; and 5,922 should be stated as one query's value with the range. `Design.pdf` in this zip
is still the original.
