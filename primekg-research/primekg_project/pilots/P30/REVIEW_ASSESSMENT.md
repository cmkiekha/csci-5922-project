# The review of P29 stage 1: what is accepted, what was checked, what P30 changes

Prepared by Claude (Anthropic) on 22 November 2026 at Carol Kiekhaefer's request. The review itself was written
by an OpenAI assistant and is kept unedited in `review_sources/`. This page is the improved version: each point
is stated once, in plain terms, with what was verified here.

## Accepted, and corrected in our own documents

| Point from the review | Status |
| --- | --- |
| **Ranking has not been shown to be exhausted.** A perfect ordering of today's candidate lists would reach 57.50%, against 45.68% now: 11.82 points of ranking room remain. What P27b and P29 show is that *these particular extensions* added little. | Accepted. My sentence "rescoring a fixed candidate list is close to exhausted" went beyond the evidence and is withdrawn (correction appended to `../P29/STAGE1_RESULTS.md`). |
| **Supported wording for P29:** at the amended training budget, explicitly connecting shared evidence records did not improve pathway completion beyond a comparably sized model given evidence summaries. | Accepted as the summary sentence. |
| **The amendment changed more than training time:** fewer clue draws, fewer passes, smaller batches. | Accepted. It tests one reduced-budget procedure. |
| **A falling training loss is not evidence that more training would help held-out recall.** | Accepted; the P29 note says the same. |
| **85% of path weight is not 85% of the useful information.** | Accepted. A light path can be informative. |
| **P28 did not show that seeing shared records should improve recall.** It showed dependence on particular records, which could equally motivate predicting which answers are fragile. P29 tested ranking only. | Accepted. A fair description of what P29 did and did not test. |
| **The summary model's "+0.15 [0.00, 0.32]" should not be read as a positive finding.** The unrounded lower end is +0.001 points, the interval's calibration is open, and six contrasts were examined. | Accepted. |
| **290 additional hits are repeated prediction events** over clue draws and seeds, not 290 proteins. | Accepted. Checked: 81,633 against 81,343 hits. |

## Checked here

| Figure in the review | Result |
| --- | --- |
| Best possible Recall@20 if every hidden member were available: 79.35% | Reproduced from `../P26/results_strict/coverage.csv` (mean over pathways of min(20, hidden)/hidden). Half of all queries have 17 or fewer hidden members; the mean is 25.7. |
| Coverage 63.35%, list ceiling 57.50%, about 115 candidates | As committed in P26 amendment 1. |
| Ranking room 11.82 points; additional ceiling from candidate selection 21.85 points | Arithmetic is right. See the caution below. |

## Where the P30 plan departs from the review

1. **The two "opportunities" are ceilings, not comparable prizes.** Both assume an oracle. The 21.85 points
   would need every hidden member on the list *and* a perfect ranker. The practical question is narrower: at a
   list size we can afford, how many more hidden members can be brought in, and can the ranker use them?
   Stage A measures the first part directly instead of arguing from ceilings.
2. **A cheap learned retriever comes before a graph-network retriever.** P29's clearest lesson was that a
   small model given summaries matched the graph network. The review proposes training a
   query-conditioned graph network (in the manner of NBFNet and BioPathNet) as the retriever. P30 first
   trains a small learned retriever on evidence we can already compute for every protein, and makes it the
   comparator any graph-network retriever must later beat. It can be trained properly on this machine; a
   graph network over the whole graph cannot, at an adequate budget, in one session.
3. **The review's architectural comparison is kept, in the cheap form.** "Merged-clue against
   clue-preserving" is tested by giving the learned retriever path evidence summed over the five supplied
   proteins, or kept apart by supplied protein.
4. **"Same list size" is defined per query.** The learned list is compared with the rule list at exactly the
   number of candidates today's list has for that query, and at 128 and 256.
5. **The complete-system test uses frozen weights and says so.** Swapping the candidate list changes the
   inputs the frozen ranker was trained on. The comparison that controls for this is rule list against
   learned list at the same size, both through the same frozen ranker.
6. **The graph-network retriever is declared now as the conditional next stage,** with its own timing gate,
   so that the series has the explicit end the review asks for: one retrieval family, a fixed set of
   comparisons, then confirmation.

## Not checked

The precedents the review cites (NBFNet, Zhu et al., NeurIPS 2021, arXiv:2106.06935; BioPathNet; Flock) were
not re-read for this page. They are cited in the plan as the review gave them.
