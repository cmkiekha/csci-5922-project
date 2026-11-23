# Assessment of the external review of P34 (interim)

Reviewed by Claude (Anthropic), 23 November 2026. The review (written with OpenAI/ChatGPT assistance) is stored
unedited in `review_sources/`. It read draft pull request 15 when three of five folds were complete.

## The review's points

| Point | Assessment |
| --- | --- |
| **The training-length selection is not nested.** It was made on folds 1 to 4 of outer fold 0 and applied to every outer fold, so folds 1 to 4 informed a choice that was later tested on them. | **Correct, and the plan was wrong to say "no outer fold is read for this choice".** That sentence is true only of fold 0. The leak is one choice among three lengths per arm, so its size is small, but P34 is not a fully nested estimate of its tuned procedure and must not be described as one. |
| **Training duration differs** (15 passes for `separate`, 5 for `merged` and `nongraph`), on a validation margin of 0.009 points. | **Correct.** P34's contrast compares individually tuned procedures. It does not isolate the architecture at equal training. |
| A separate-versus-non-graph interval that includes zero does not show the two are equivalent; the plan's decision table says too much. | **Correct.** The defensible statement is that an advantage over the tested non-graph addition has not been shown. |
| Call the near input a graph-near condition, not a harder or more realistic one. | **Correct.** On three folds it was not more damaging than the random substitute. |
| "Slightly conservative" (the plan, on training against an in-sample reference score) is not established. | **Correct.** The direction of that train-test difference is unknown. |
| The analysis code computes decision fields from incomplete folds. | **Correct.** A completeness check is added: no decision is written unless all five folds are present and the reference reproduces all 17,904 rows. |
| Finish P34 without changing models, training lengths or thresholds. | **Done as recommended.** |
| Then run a controlled test with matched training and no selection on evaluation pathways (P34b). | **Accepted; design below.** |

## Critique of the proposed follow-up

The review offers two repairs: select training length separately inside each outer training partition, or use
a common fixed budget. They do different things. Nested selection repairs the first issue and keeps the
second, because individually selected lengths would still differ between arms. A common budget repairs both.

P34b therefore removes selection altogether. Every arm is trained for 15 passes in every fold and seed, and
its test predictions are recorded after 5, 10 and 15 passes. The primary comparison averages the three
matched lengths, so no length is chosen by anyone. All nine combinations of lengths (for example `separate`
after 15 against `merged` after 5, which is P34's tuned comparison) are computed from the same fits and
reported, which shows directly what any selection rule could have produced. This is more informative than
one more selection run and needs no inner fits.

P34b is a controlled comparison of architectures. It is not an adoption test: it does not say which training
length a deployed correction would use. An adoption test needs nested selection and the interval procedure
fixed by CAL2.

## What P34b cannot repair

The correction is trained against a reference score from a scorer fitted on the training queries' shorter
lists. Removing that would need a third level of held-out fits. It applies equally to every arm.

## The review's next extension

Letting signals travel through permitted proteins outside the 256 candidates while the 256 outputs stay
fixed is a good step between this pilot and P32. It separates the benefit of seeing more connections from
that of considering more answers. Proposed as the experiment after P34b if the controlled advantage holds.
