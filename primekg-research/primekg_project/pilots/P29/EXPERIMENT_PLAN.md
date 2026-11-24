# P29 — Learn from shared biological records, not only path totals

Status: proposed architecture pilot; no PrimeKG architecture result has been measured. Written after P28 and before P29 fits. Source baseline: PR8 head `00367b6276166fd6837849cc1bcb606eaff303c1`. This is development research, not reserved-set confirmation.

## Question and reason

Can a small graph neural network improve pathway completion by retaining which supporting paths share the same database records and intermediate objects?

P26 established a graph-network contribution. P27a established a contribution from typed path summaries. P27b did not establish a benefit from moving those summaries into MOTIF. P28 found that selected, evidence-promoted predictions are sensitive to targeted removal of a few high-weight records. P28 did not establish that the records are erroneous, that dependence is undesirable, or that another architecture will improve accuracy.

Our working hypothesis is that retaining shared evidence structure helps the model distinguish repeated use of one record from support distributed over several records. Several records do not necessarily represent independent experiments or independent biological evidence. MOTIF may already capture some of this structure; a gain is not assumed.

## Architecture

For each candidate, collect complete permitted paths of the existing eight types: P, PP, F, M, PF, FP, PM, MP. Protein interactions are canonical undirected records; function annotations and visible pathway memberships retain endpoint roles. Every unique record becomes a fact node linked to the entities it describes. Entities and facts shared by several paths are merged. All five supplied proteins and the candidate remain present even if isolated.

Input features are object/fact type, query roles (supplied protein, candidate), and the fraction of retained path weight passing through the particular object/fact; no trainable protein-ID embeddings are used. The unrolled control copies the same canonical-node attributes, so that topology, not these attributes, distinguishes shared versus unrolled. Six incidence-message steps cover three original records. Shared message weights, role embeddings, residual updates and layer normalization are trained; the hidden width is 16. The readout uses the candidate, the mean and maximum of supplied-protein states, and the mean and maximum of fact states. It also receives the same 30 evidence descriptors and six upstream score features as the control. The supplied-protein order cannot affect the score.

The new output is a residual added to the within-query standardized score of the frozen P27a head. The last residual layer starts at zero, so initial rankings equal P27a. All new encoder and readout weights train; MOTIF and the P27a head stay frozen. This first pilot tests a hybrid architecture. It does not claim to replace MOTIF or reproduce REIFM, Flock or HYPER.

## Same evidence, bounded computation

Retain at most four complete paths per supplied-protein/path-type cell: the two heaviest and two additional paths selected by a stable hash, without using answer labels. Include every record needed by each retained path. The architecture arms and summary control use exactly these retained paths. The frozen P27a reference retains its original full evidence in every arm.

Report the retained fraction of path weight and records; do not claim that the new branch sees all original paths. Nodes are not silently truncated. If the 20-query timing gate is too costly, amend the cap before any accuracy result is inspected and rerun the software gates.

## Five arms

1. `baseline`: frozen P27a.
2. `summary`: baseline plus an MLP using the retained-path descriptors and six score features. Width is chosen by parameter count alone, to be within 10% of the GNN's active trainable parameters.
3. `shared`: baseline plus the proposed GNN, with unique records and intermediate objects merged across paths.
4. `unrolled`: the identical GNN, but intermediate objects and facts are copied separately for each path. Supplied proteins and the candidate remain shared. Paths, endpoint roles, weights, descriptors, learned parameter count and optimization match `shared`. This ablation tests cross-path sharing of records and intermediates jointly, not record identity alone.
5. `scrambled`: the `shared` architecture with the entire added evidence bundle, including its descriptors, assigned from another candidate in a connectivity-matched block. Original baseline features remain correctly assigned. Exchange is applied during training and evaluation; no self-donors are allowed.

The 30 descriptors include typed weight totals, maximum support from a supplied protein by type, unique record and entity counts, and per-record concentration/effective record counts. Thus a GNN gain cannot simply be credited to access to these obvious P28-motivated statistics.

## Data and fitting

Reuse the 746 training pathways, existing five outer overlap-group folds, current hard/clean inputs and exact eligible candidate lists. No development or reserved pathway is scored. For an outer fold o, neural branch training uses the existing inner records with both o and the example's fold j removed from the background. Evaluation uses records with o removed. The query's own overlap group is also removed before path extraction. Cache manifests include held folds, source commit, protocol hash and candidate/record hashes.

The six upstream MOTIF/vote/walk features for training are the existing inner held-out features. The frozen P27a head was fitted on the outer training set; its values on those training examples are not out-of-fold with respect to that head. This is residual fitting on a fixed training-set model, not a claim of an independently cross-fitted second stacking level. Every new arm shares that arrangement, and all reported accuracy is on the outer held-out fold. No threshold or calibration is fitted to outer outcomes.

Use seeds 11, 17, 31; 15 passes; AdamW at 0.001, weight decay 0.0001; gradient accumulation over 16 queries. Average the same positive-versus-unrecorded pairwise softplus loss within each query. Unrecorded candidates are benchmark negatives, not established biological non-members. Queries with no usable positive/negative training pair are skipped for training and counted; they remain in evaluation. The runner consumes the benchmark's existing hidden-member denominator without redefining it.

## Hypotheses, measurements and decision

Primary: `shared - baseline` on hard-input mean pathway Recall@20. Report counts, paired difference in percentage points, group-bootstrap 95% interval, each seed and runtime. Aggregate repeated draws/seeds within pathway before resampling overlap groups. This is a screening interval; calibration must be settled before confirmation. A 0.5-point gain is a design value, not an additional pass threshold.

Clean safeguard: lower interval bound for `shared - baseline` greater than -0.5 percentage points. Architecture-specific support also requires `shared` to exceed `summary` and `unrolled`; correct pairing is assessed against `scrambled`. These are secondary controls, reported even if the primary fails. An interval including zero does not prove equivalence. No increase in retrieval ceiling is expected because candidate lists are fixed.

- Primary and clean safeguard pass, shared beats both structure controls and scrambled: advance the evidence-sharing architecture to a replication/confirmation plan.
- Primary passes but a structure control ties within unresolved uncertainty: report useful added processing; do not attribute it specifically to sharing.
- Primary does not pass: report unsupported or unresolved according to the effect and interval; do not open reserved pathways to search for a win.
- A result can be medically interesting without constituting clinical validation. This task recovers recorded pathway memberships.

## Gates and execution stages

Before fitting: (1) canonical records and complete path connectivity; (2) no forbidden membership records; (3) invariance to clue order and node renumbering; (4) same retained paths/descriptors in shared and unrolled; (5) independent edge-loop agreement and gradients; (6) zero residual reproduces baseline; (7) nontrivial encoder gradients and decreasing toy loss; (8) no self-donors; (9) group-disjoint train/evaluation manifests; (10) 20 real-query runtime, memory and coverage audit.

Local toy checks are software tests only. A smoke fit is not a scientific result. If local source caches or checkpoints are unavailable, report the blocker rather than substituting synthetic performance for PrimeKG performance.

After gates, run all outer folds and all three seeds. Save per-candidate scores, labels separately from graph inputs, graph provenance and per-query hits; independently recompute the final metrics. P28 did not increase predictive recall. P29 is a new predictive architecture test.

## Separate follow-ups, not bundled into P29

If the encoder is useful, compare it alone against MOTIF to distinguish an alternative from a hybrid. Test unique-record graph dropout separately from ordinary training, with recall under deletion and clean performance both assessed; do not reward a model merely for ignoring legitimate evidence. Test complete-path sufficiency with competitors and normalization explicitly controlled. Flock remains a distinct published comparator. JEPA is a later objective comparison on a fixed encoder, with matched extra training and shuffled targets. None of these is claimed tested by P29.

## Scientific precedents

- REIFM, Pradel (2026), *Reification as a Transferable Vocabulary*: https://arxiv.org/abs/2609.11347. Explicit fact nodes are an existing idea.
- Flock, Kim et al. (ICLR 2026), learning from graph walks: https://arxiv.org/abs/2510.01510. P29's unrolled-path GNN is not the published Flock implementation.
- HYPER, Huang et al. (ICLR 2026): https://arxiv.org/abs/2506.12362. Multi-entity reasoning motivates joint supplied-protein handling; P29 is not a HYPER reproduction.
- Graph-JEPA, Skenderi et al., TMLR: https://arxiv.org/abs/2309.16014. A separate latent-training direction.
- GraphFramEx, Amara et al., Learning on Graphs 2022, PMLR 198: https://proceedings.mlr.press/v198/amara22a.html. Faithfulness tests concern model dependence.

AI disclosure: this review, protocol and implementation were prepared with OpenAI Codex assistance. Human investigators should inspect the code, protocol and outputs; AI-generated design is not independent validation. P28 was reviewed from committed source and tables, not independently refitted here.
