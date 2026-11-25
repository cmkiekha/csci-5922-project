Claude, I met with my mentor this evening and would appreciate your help in modifying a few statements in the manuscript. Here are the specific requests:

* In the abstract, the description needs to provide information about what type of model is actually doing the selection (making the predictions).
* In the abstract, he was pleased that we mention the pool of candidates.
* Reviewers will need to know in the abstract the metric we are using to evaluate Recall@20 - he stated that readers need this metric in the abstract to compare to what they have done or know.
* At the end of page 2 in the manuscript, clarify that the experiment retains something if it improves the score.
* He stated that several places in the paper, we have used "fixed" but he thought that this should be "learned" rather than "fixed". Claude, please clarify what he is inferring by this.
* In the third bullet on page 3, there is a discrepancy with FIGURE2. In the bullet, we state: "Keeping the five input signals separate gains 0.13 points over merging them," BUT figure 2 shows .36, not 0.13.
* He asked that all the results be from the same experiment and not different runs of the experiment.
* In section 4.1, we need to clarify the we train a separate residual network; we do NOT train INSIDE the network -- should be clear that the training is performed on a separate residual network on top of the frozen system
* In figure 2, he believes that the claimed weights of 50,049 is an incorrect value>. Claude could you recalculate and in our messages illustrate exactly how the total weights are calculated and what are the values of each component. Here are his calculations:

  [Recorded in summary form; the original layout of the calculation was not retained.]
  d = 64. W, 128 to 64 with bias: 8,256. LayerNorm: 128. psi as an affine map: 4,160; psi as a two-layer MLP: 8,320. Head: 16,641.
  With psi affine the total is 41,729, which does not match. With psi as an MLP the total is 50,049, which matches.
  So psi is a two layer MLP, not affine. Fix in paper is easy: I'd change the wording "psi is a learned affine projection" to "psi is a two-layer MLP (Linear, ReLU, Linear)"

* Please ensure that we are consistent in the language and avoid British English. For example, "optimiser" should be "optimizer". Please check the entire document and ensure that we are using English and not British English.
* In section 3.5, we state: "The entity update and the optimiser settings are given in Appendix C" But we gave this info in the first paragraph, so I believe we do not need to include "given in Appendix C".
* In section 3.5, will those reading the paper understand those referenced id's?
* It is important to emphasize how large the selection space is ... state the percentage to emphasize how large the selection space is. See page three, paragraph starting with "Within those limits, one result stands out. " Please review and improve where needed.
* Omar emphasized the the numbers in the paper need to be from one experiment and advised that in our Results Directory, we create an experimental identifier and store all results in one place so that we have an easy reference for checking the values stated in the paper.
* Figure 3 has different fonts and different colors. Please ensure that we maintain a consistent palette and consistent fonts throughout the paper.
* Ensure the reader understands that we are taking a check point and doing additional training -- please state better than I have phrased this.
* In Figure 2, please make the grey color slightly darker so that there is a better contrast with the blue.

Claude, please assist with these changes, review each section and improve what merits change but I have not mentioned in this message. Thank you very much.
