# Review of the refactored package, updates and follow-up

22 November 2026. Prepared by Claude (Anthropic) for Carol Kiekhaefer and her mentor. This is the short
version; the full summary document is shared separately, and the same material is in
`primekg-pathway-completion/docs/Design.pdf` (pages 6 to 8) and `docs/Results.html` (sections 6 to 10).

## Summary

The refactored package is correct for everything it covers, and it is now the project's single runnable home:
the current system was moved into it and reproduced exactly.

| Question | Answer |
| --- | --- |
| Does the package reproduce its results? | Yes. A from-scratch run on a separate machine reproduced all 62,664 recorded training-pathway hit counts, and its recorded rows equal the project's committed rows. |
| Are Design.pdf and Results.html retained? | Their original content is retained in full. Both were extended: three pages added to the design document; three sections, eight decision rows and ten register entries added to the results page. Three small corrections were made. |
| What needed improvement? | One point of substance. Held-out pathways were never asked about, but their membership records stayed visible during training and scoring. The stricter rule is now the package's default. It lowers every level by about one point and changes no conclusion. |
| What was done after version 1.0? | Eight experiments. Two changes were adopted: explicit path evidence (+1.03 points) and a 256-candidate list (+0.46). Four ideas were tested and not adopted. The current system reaches 46.14% on hard input and 49.75% on clean input, on cross-fitted training pathways. |
| What was implemented on 22 November? | The current system inside the package, refitted from scratch: 107,424 of 107,424 per-query results reproduced. A check of the 95% interval (CAL1). An audit of which members the wider list gains and loses. |
| What is next? | P32: a graph network that learns how evidence travels through the whole graph, tested for choosing candidates and for ordering them. Designed, not run; it needs a GPU. Then one confirmation on the 125 reserved pathways, which remain closed. |

## Layout

| Location | Contents |
| --- | --- |
| `alsayed_original/` | Version 1.0 of the package exactly as received: 22 files, each checked against the zip. Never edited. |
| `primekg-pathway-completion/` | The revised package. Start with its `README.md`. |
| `primekg-research/primekg_project/pilots/` | One folder per experiment since version 1.0 (P26 to P31, CAL1): plan, code, per-query results, results note, external reviews unedited. |
| `primekg-research/CURRENT_FINDINGS.md` | One page stating what stands now. |
| `primekg-research/docs/` | The experiment register (54 entries). |
| `primekg-research/refactor_alignment/` | Scripts that build the revised results page, design document and recorded rows; reproduction tables (`port_check/`); both reviews of the package, unedited. |

To see exactly what changed in the package: `git diff --no-index alsayed_original primekg-pathway-completion`.

## Checks

| Check | Result |
| --- | --- |
| Version 1.0 as received: tests; recorded rows against the project's committed rows; whole pipeline from scratch | 8 of 8; 62,664 of 62,664 training rows and 7,236 of 7,236 comparable development rows identical; all 62,664 training hit counts reproduced in 25 minutes |
| Revised package, stricter rule, everything refitted from scratch (90 fine-tuning runs, 15 held-out sets, 15 evidence scorers) | 107,424 of 107,424 recorded per-query hit counts; no mismatch in twelve arm-and-input cells |
| First fold: refitted network scores against the originals | Identical on 528 queries, hard and clean input |
| Revised package with `STRICT = False`, from scratch from the packaged zip | 62,664 of 62,664 version 1.0 training rows in 25 minutes; development as in version 1.0 |
| Tests | 12 of 12 |
| Run time | About 85 minutes on two cores (version 1.0: 21) |

## What changed in the package

| File | Change |
| --- | --- |
| `config.py` | `STRICT`, `WIDE_LIST`, path-evidence settings |
| `data.py` | `masked_membership` also removes every pathway of a held-out fold under the stricter rule |
| `retrieval.py` | `wide_pool`: the rules' ordering cut at 256 (from P31) |
| `evidence.py` (new) | Counts of eight kinds of path and the scorer that reads them (from P27a) |
| `pipeline.py` | Cross-fitting one held-out set at a time; arms `motif_rules_evidence` and `motif_rules_evidence_256`; comparison requires every recorded query once |
| `tests/` | 8 checks became 12 |
| `results/recorded/crossval_strict_rows.csv.gz` (new) | 107,424 per-query rows of the strict rerun, P27a and P31 |
| `docs/Results.html`, `docs/Design.pdf`, `README.md`, `CLAUDE.md` | Extended; original content kept |
| `data/`, `backbone.py`, `fusion.py`, `evaluate.py`, the original recorded tables | Unchanged |

## Not done

No development or reserved pathway was scored. The current system has not been evaluated on development
pathways; that needs a rule declared in advance. P32 has not been run.

## Contributions

The package and its two documents are the mentor's work. The experiments, the checks and the transfer into the
package were done by Claude (Anthropic) working with Carol Kiekhaefer. An OpenAI assistant supplied independent
reviews, the stricter comparison check and the first draft of the design addendum.
