"""Build the teaching report and mentor brief from the saved experimental results.

All numeric tables are derived from results/ CSV files. The document separates
prospective primary comparisons, a follow-up sensitivity analysis, and future work.
Run with the Codex primary Python runtime (python-docx, pandas and nbformat).
"""
from pathlib import Path
import base64, html, json, hashlib, platform, subprocess
import pandas as pd
import nbformat as nbf
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

R=Path(__file__).resolve().parent
O=R/'deliverables';O.mkdir(exist_ok=True)
S=pd.read_csv(R/'results/summary.csv')
C=pd.read_csv(R/'results/contrasts.csv')
SEEDS=pd.read_csv(R/'results/seed_summary.csv')
D=json.loads((R/'results/demo.json').read_text())
names={'partial':'Adapted MOTIF','head_only':'Scoring head only','family_drop':'Whole-family deletion',
       'random_drop':'Random background deletion','random_bio_drop':'Random biological deletion',
       'static_gate':'Relation-only message gate','message_gate':'Adaptive message gate'}
order=['head_only','partial','family_drop','random_drop','random_bio_drop','static_gate','message_gate']
def metric(arm,cond='hard'):
    """Look up mean pathway recall, expressed as a percentage."""
    return float(S[(S.arm==arm)&(S.condition==cond)].iloc[0].recall)*100
def contrast(left,right,cond):
    """Format a paired difference and its group-bootstrap interval in points."""
    a=C[(C.left==left)&(C.right==right)&(C.condition==cond)].iloc[0]
    return f'{100*a.difference:+.2f} [{100*a.low:+.2f}, {100*a.high:+.2f}]'
def table(frame):return '<div class="table-scroll">'+frame.to_html(index=False,escape=True,border=0)+'</div>'
def fig(name,caption):
    data=base64.b64encode((R/'figures'/f'{name}.png').read_bytes()).decode()
    return f'<figure><img src="data:image/png;base64,{data}" alt="{html.escape(caption)}"><figcaption>{caption}</figcaption></figure>'
def p(text):return '<p>'+text+'</p>'

refs=[
 ('Galkin et al. Towards Foundation Models for Knowledge Graph Reasoning. ICLR 2024.', 'https://arxiv.org/abs/2310.04562', 'Introduces ULTRA and transfer across entity and relation vocabularies; supports the choice of a transferable backbone, not guaranteed performance in medicine.'),
 ('Huang et al. How Expressive are Knowledge Graph Foundation Models? ICML 2025.', 'https://proceedings.mlr.press/v267/huang25a.html', 'Introduces MOTIF and richer relation motifs. This is the source of the pretrained backbone; the gates in this report are our experimental extension.'),
 ('Official MOTIF implementation and checkpoint.', 'https://github.com/HxyScotthuang/MOTIF', 'Pinned commit 30b2ff3c64892a14f1715b3e929855fc1abd2c81. Checkpoint SHA256 is verified in motif_core.py.'),
 ('Chandak, Huang and Zitnik. Building a knowledge graph to enable precision medicine. Scientific Data 2023.', 'https://zitniklab.hms.harvard.edu/projects/PrimeKG/', 'Source of the real biomedical graph. This pilot uses a reduced set of pathway, protein interaction and molecular-function relations.'),
 ('Rong et al. DropEdge. ICLR 2020.', 'https://iclr.cc/virtual_2020/poster_Hkx1qkrKPr.html', 'Prior work on deleting graph edges during training. Its node-classification findings motivate a control; they do not establish our result.'),
 ('Gilmer et al. Neural Message Passing for Quantum Chemistry. ICML 2017.', 'https://proceedings.mlr.press/v70/gilmer17a.html', 'Background for learned messages and graph aggregation.'),
 ('Simonovsky and Komodakis. Dynamic Edge-Conditioned Filters in Convolutional Neural Networks on Graphs. CVPR 2017.', 'https://openaccess.thecvf.com/content_cvpr_2017/html/Simonovsky_Dynamic_Edge-Conditioned_Filters_CVPR_2017_paper.html', 'Prior art for conditioning graph computations on edge information. Our aggregate gate is not a claim to invent that general idea.'),
 ('Assran et al. Self-Supervised Learning from Images with a Joint-Embedding Predictive Architecture. CVPR 2023.', 'https://arxiv.org/abs/2301.08243', 'Motivation for a possible later latent-prediction objective. No JEPA model was run in this stage.'),
 ('Galkin. ULTRA Foundation Models for Knowledge Graph Reasoning. November 2023.', 'https://medium.com/data-science/ultra-foundation-models-for-knowledge-graph-reasoning-9f8f4a0d7f09', 'The quoted obstacle appears in an article that then introduces a proposed solution, ULTRA. It should not be presented as a current impossibility theorem.')]

keyrows=[
 ['P18','Adapt GNN plus head versus head only','Hard clues',f'{metric("partial"):.2f} vs {metric("head_only"):.2f}',contrast('partial','head_only','hard'),'Graph adaptation adds value under this schedule.'],
 ['P19','Whole-family versus random background deletion','Missing links',f'{metric("family_drop","missing_links"):.2f} vs {metric("random_drop","missing_links"):.2f}',contrast('family_drop','random_drop','missing_links'),'Original positive result depends on the control.'],
 ['P19b','Whole-family versus random biological deletion','Missing links',f'{metric("family_drop","missing_links"):.2f} vs {metric("random_bio_drop","missing_links"):.2f}',contrast('family_drop','random_bio_drop','missing_links'),'No established special benefit of whole-family deletion.'],
 ['P19b','Random biological deletion versus ordinary training','Missing links',f'{metric("random_bio_drop","missing_links"):.2f} vs {metric("partial","missing_links"):.2f}',contrast('random_bio_drop','partial','missing_links'),'Missing-link training remains promising.'],
 ['P20','Adaptive gate versus adapted MOTIF','Hard clues',f'{metric("message_gate"):.2f} vs {metric("partial"):.2f}',contrast('message_gate','partial','hard'),'The proposed gate did not improve the primary outcome.']]
key=pd.DataFrame(keyrows,columns=['Experiment','Comparison','Evaluation','Recall percentages','Difference and 95% interval in points','Interpretation'])
full=S.pivot(index='arm',columns='condition',values='recall').loc[order,['hard','clean','three_clues','no_ppi','no_functions','missing_links']].mul(100).round(2).reset_index()
full.arm=full.arm.map(names)
full.columns=['Method','Hard clues','Clean clues','Three clues','No PPI','No functions','Missing average']
seedtable=S[S.condition=='hard'].set_index('arm').loc[order].reset_index()
seedtable=pd.DataFrame({'Method':seedtable.arm.map(names),'Mean recall %':seedtable.recall.mul(100).round(2),'Seed range %':[f'{100*a:.2f}–{100*b:.2f}' for a,b in zip(seedtable.seed_min,seedtable.seed_max)],'Recovered target occurrences per seed':[f'{a:,}–{b:,}' for a,b in zip(seedtable.hits_min,seedtable.hits_max)]})

tabs=[]
def tab(label,title,body):tabs.append((label,title,body))
tab('Start here','What these experiments establish',
 p('<strong>We completed 21 experimental fits on real PrimeKG data.</strong> Adapting the graph layers helped more than adapting only the final scorer. Training with missing biological links improved recovery under the tested missing-link conditions. Our new adaptive message gate did not improve the primary outcome. These are development findings; the 125 reserved pathways remain unscored.')+
 p('The research question is: given a small set of supplied proteins and permitted background relationships, can a transferable graph model recover other recorded members of a biological pathway? A pathway is a catalogued biological process represented here by its recorded protein members. This task is an intermediate test of biological knowledge recovery, not a patient-outcome or drug-efficacy study.')+
 table(key)+
 p('<strong>The quotation about graph transfer needs its historical context.</strong> Galkin’s 2023 article first describes the difficulty of transferring between graphs with different names and relation vocabularies, then introduces ULTRA to address it. ULTRA and MOTIF learn structural patterns instead of relying entirely on a fixed lookup table of entity names. That makes transfer possible; it does not guarantee useful performance on every new graph. Our experiments test adaptation on this particular biomedical task. [1–3,9]')+
 p('<strong>Suggested reading order:</strong> read Design, then P18, P19 and P19b, then New architecture and P20. The Audit and Statistics tabs explain what supports the conclusions and what remains uncertain.'))

tab('Design','The experiments before the results',
 p('Every method receives the same query, allowed evidence and retrieved answer pool for a matched comparison. A query is one problem: a pathway, a particular draw of clue proteins and an evidence condition. A model fit is one complete training run for one method and one seed. A seed fixes the randomized training order; it is not another independent dataset.')+
 table(pd.DataFrame([
 ['Data source','Reduced real PrimeKG; 42,646 pathway-membership links, 321,075 unique undirected PPI pairs and 69,530 molecular-function annotations. These are source-array counts. Symmetric and reverse message roles are introduced later; local query graphs contain only a subset.'],
 ['Eligible pathways','1,005 pathways with 10–100 recorded members: 746 training, 134 development and 125 reserved.'],
 ['Grouping','Pathways connected by member-set Jaccard similarity of at least 0.5 form overlap groups. Groups remain intact across splits. These are data-derived overlap groups, not necessarily curated biological families.'],
 ['Answer leakage protection','Only training pathway memberships are available as background. For a training query, all membership rows in its own overlap group are also removed before retrieval and graph construction.'],
 ['Hard clues','Four recorded members and one annotation-matched replacement not recorded in that pathway. Unrecorded does not prove biologically irrelevant. The model is not told which clue was replaced.'],
 ['Shortlist','Union of the top 64 proteins from a fixed pathway vote and the top 64 from a graph walk; at most 128 candidates, sometimes fewer because lists overlap. No hidden answers are inserted.'],
 ['Training','Four epochs with new clue draws 20–23; seeds 11, 17 and 31; AdamW, learning rate 0.0001, weight decay 0.0001 and gradient clipping at 1. Final epoch retained.'],
 ['Evaluation','1,206 query settings across the same 134 development pathways. Seven methods × three seeds yield 25,326 prediction records; these are not 25,326 independent pathways.']
 ],columns=['Design element','Meaning']))+
 p('A fixed vote lets permitted training pathways that share clue proteins support their other members; more similar pathways receive greater weight. A graph walk spreads a score through allowed connections while repeatedly returning to the supplied clues. Both are fixed rules, without learned GNN weights. Protein–protein interaction (PPI) links indicate recorded interactions. Molecular-function annotations describe activities such as binding or catalysis; they are not pathway membership labels.')+
 p('The shortlist is an initial screen of possible answers from 10,849 candidate proteins. The GNN ranks only the shortlisted candidates. A correct target outside the list counts as missed. In this stage, the list is built before a link-removal intervention and then held fixed. Consequently, robustness results describe the scorer with an already available list, not the whole retrieval-and-ranking pipeline under missing data.')+
 p('The objective is a pairwise ranking loss: for each retrieved recorded member and each retrieved unrecorded candidate, penalize the model when the unrecorded candidate scores higher. In code this is the mean of softplus(unrecorded score − recorded score). Labels are incomplete: the latter candidates are not experimentally proven negatives. Each fit has 2,984 training presentations, 2,965 updates and 19 skipped presentations without usable ranking supervision.')+
 table(pd.DataFrame([['Hard','4 recorded + 1 replacement','3','402'],['Clean','5 recorded','3','402'],['Three clues','Only first 3 of the hard query attached','1','134'],['No PPI','Hard query; protein-interaction links absent','1','134'],['No functions','Hard query; molecular-function links absent','1','134']],columns=['Condition','Change','Clue draws','Query settings']))+
 p('The three-clue experiment retains the original pool and background nodes; it changes query attachments. Clean queries may retrieve a different shortlist, so clean versus hard is not a pure ranking-only contrast. “Missing average” is the equal-weight average of no-PPI and no-function results; it is not a sixth independently evaluated condition.'))

tab('P18','Does training the graph model add value',
 p('<strong>Why this test matters:</strong> improved ranking might come entirely from adjusting the final scoring function. If so, calling the gain an improvement in learned graph processing would overstate the evidence.')+
 p('MOTIF first encodes patterns among relation types, then passes messages over the graph of entities. In this implementation, entity representations have 64 numbers and pass through six graph layers. The merged query attaches all supplied clues to one anonymous query node, allowing evidence to interact in one graph. We load the authors’ pretrained checkpoint. [2,3]')+
 table(pd.DataFrame([['Scoring head only','All graph weights fixed; 16,641 scoring-head parameters updated.'],['Adapted MOTIF','First four entity layers and relation encoder fixed; last two entity layers plus scoring head updated, totaling 50,049 parameters.']],columns=['Method','What learns']))+
 p('“Frozen” means a parameter cannot change during training. It does not mean that its output is the same for every graph. When evidence changes, we recompute those outputs. The scoring head converts the final candidate representation into one ranking score. Both arms begin with identical scores and use the same inputs and update schedule.')+
 fig('P18_head_and_graph','P18. Bars show mean hard-query Recall@20; dots show three training seeds. Both methods use the same permitted graph and candidate list. The comparison isolates adaptation of the last two graph layers in addition to the head.')+
 p(f'<strong>Result:</strong> {metric("head_only"):.2f}% with head-only training and {metric("partial"):.2f}% with graph adaptation. Difference: {contrast("partial","head_only","hard")} percentage points.')+
 p('In ordinary language: letting the last two graph layers learn recovered about 1.5 additional recorded members per 100 hidden members on an average pathway. This is a modest but supported component contribution. It does not demonstrate that pretraining was necessary, that all six layers should be trained, or that this advantage persists under every missing-evidence condition. The missing-link average difference from head-only was only +0.21 points, with an interval spanning zero.')+
 p('<strong>Decision:</strong> retain graph adaptation as the reference. Test missing-evidence training next, while holding the architecture fixed.'))

tab('P19','Can training with missing links improve robustness',
 p('If a model always trains with complete evidence, it may rely too heavily on a source that later disappears. We tested graph deletion before the model constructed its representations. This is graph dropout, not merely hiding a few numbers after the GNN has already used the graph.')+
 table(pd.DataFrame([['Ordinary training','Use the intact permitted graph every time.'],['Whole-family deletion','Assign an intact graph with probability 0.50, no PPI with probability 0.25, or no molecular-function annotations with probability 0.25.'],['Random background deletion','Use the same intact/deletion assignments. On a deletion query, remove the same number of message edges at random from background links; protect query attachments.']],columns=['Training policy','What the GNN receives']))+
 p('Across the 2,984 presentations, the shared assignments were 1,491 intact, 761 no-PPI and 732 no-function. The whole-family and random arms use the same architecture as adapted MOTIF. Reciprocal message roles are removed together; symmetric PPI records are also kept together. Relation patterns and frozen graph features are recomputed after deletion. Edge counts match exactly; node degrees, relation composition and topology do not.')+
 fig('P19_training_comparison','P19 and P19b. Performance on intact hard queries and the average of two missing-link tests. Bars are means across pathways and seeds. The stronger biological-only random control is included to make the limitation of the original comparison visible.')+
 p(f'<strong>Original primary result:</strong> whole-family deletion reached {metric("family_drop","missing_links"):.2f}% versus {metric("random_drop","missing_links"):.2f}% for random background deletion. The difference was {contrast("family_drop","random_drop","missing_links")} points. Ordinary training reached {metric("partial","missing_links"):.2f}%.')+
 p('<strong>Why this was not the final answer:</strong> random background deletion could remove background pathway-membership links, whereas whole-family deletion preserved them. Equal edge counts therefore did not make the information loss equivalent. We added P19b to examine that concern.'))

tab('P19b','The stronger control changed the interpretation',
 p('We added a follow-up random-deletion arm restricted to PPI and molecular-function links. It preserves every background pathway-membership link, just as the whole-family arm does. It retains the same message-edge count, reciprocal grouping, training schedule, queries and seeds. All count and membership-preservation checks passed.')+
 p('<strong>This was a follow-up sensitivity analysis after P19, not an independently prespecified confirmation.</strong> The implementation specified the new control before preparation; its protocol record was saved during preparation and before any fit or evaluation of that arm. It does not replace the original result.')+
 table(key[key.Experiment.isin(['P19','P19b'])])+
 p('The gap between whole-family and the stronger random control is only +0.29 points and its interval includes zero. The results do not establish that removing an entire category is superior. However, random biological deletion still improves on ordinary training by +1.66 points, and whole-family deletion improves by +1.95 points. Thus, the more defensible finding is a benefit from practicing with missing biological links under these controlled conditions.')+
 p('Intact hard-query recall was slightly lower with both deletion policies: approximately −0.12 points for whole-family and −0.15 for random biological deletion. Those intervals include zero. This is compatible with small costs or benefits; it is not proof of no tradeoff. A formal noninferiority claim would require a prespecified acceptable loss and appropriate testing.')+
 p('<strong>Decision:</strong> carry both biological deletion policies into a focused robustness comparison. Do not declare whole-family deletion the best policy. The next test should remove links before shortlist retrieval as well as before message passing.'))

tab('New architecture','What we added inside MOTIF',
 p('A message is a numerical contribution passed through a graph connection. In the ordinary model, incoming contributions of the same relation type are combined and then combined with other relation types to update a node. We introduced a small learned gate that can strengthen or weaken each relation-specific incoming aggregate at each receiving node, in the final two graph layers.')+
 fig('message_gate_architecture','The tested architectural extension. The gate acts inside message passing, after messages of one relation type have been aggregated and before relation types are combined. It does not assign a separate coefficient to each individual edge.')+
 p('The adaptive gate sees three normalized 64-number vectors: the receiving node’s current state, its incoming aggregate for this relation, and the relation representation. Concatenating them produces 192 numbers. A network with 16 hidden units produces one scalar. The multiplier is 2 × sigmoid(scalar), so it lies between zero and two. A multiplier below one reduces that aggregate; above one increases it. It is not a probability, and multipliers do not sum to one.')+
 p('We initialized the final gate weights and bias to zero. Therefore every multiplier starts at exactly one and the initial model reproduces ordinary MOTIF. This prevents an arbitrary starting change from being mistaken for a useful architectural contribution. Gradient and parameter-update checks verified that the gates and intended graph layers could learn, while frozen weights remained unchanged.')+
 table(pd.DataFrame([['Ordinary adapted MOTIF','No extra gate','50,049'],['Relation-only gate','Same-sized gate receives only relation features, repeated to match the input width','56,259'],['Adaptive gate','Receives node state, incoming aggregate and relation features','56,259']],columns=['Architecture','Gate information','Trainable parameters']))+
 p('The relation-only control has one coefficient per relation within a query, shared across nodes. Its value can vary between queries because relation representations depend on the graph. The code name static_gate should not be read as a globally fixed coefficient. Matching parameter counts controls added size, but does not make the two gates equally expressive.')+
 p('This extension differs from the earlier clue-output gate: the earlier gate combined already computed clue representations; this gate changes intermediate graph computations. It is also not individual-edge GAT attention, a sequence model, JEPA or a physics-informed neural network. Learned message conditioning has substantial prior art; our contribution is the particular controlled extension and its evaluation here, not a claim to invent graph gating. [6,7]'))

tab('P20','Did the architectural innovation improve predictions',
 p('All gate models were trained on intact hard-query graphs with the same schedule as the ordinary adapted model. We did not combine the new gate with a winning P19 policy, because that would confound architectural and training changes. The primary outcome was hard-query Recall@20; the relation-only gate was a mechanism control.')+
 table(pd.DataFrame([[names[a],f'{metric(a):.2f}%'] for a in ['partial','static_gate','message_gate']],columns=['Method','Hard-query Recall@20']))+
 p(f'<strong>Adaptive gate versus ordinary:</strong> {contrast("message_gate","partial","hard")} points. <strong>Adaptive versus relation-only gate:</strong> {contrast("message_gate","static_gate","hard")} points.')+
 p('The proposed gate did not improve the primary outcome. The first interval is narrow and does not support a one-point gain under the tested conditions. Some secondary conditions show very small positive differences, but they were among many comparisons and do not overturn the primary conclusion. The architecture was implemented and trained successfully; its intended performance benefit was not demonstrated.')+
 p('One possible explanation is that scaling an already aggregated relation message is too coarse: it cannot distinguish helpful from unhelpful individual neighbors within that aggregate. Another is that existing relation projections already provide much of the useful weighting. These are hypotheses, not explanations proved by the experiment. Four epochs and partial adaptation also limit what can be concluded about other training budgets or gate designs.')+
 p('<strong>Decision:</strong> do not carry this gate forward as a successful innovation. Establish robustness of the useful training change before increasing architectural complexity. A more selective edge gate or a latent-prediction objective would need a new, separately specified test.'))

tab('All results','The complete comparison and an illustrative pathway',
 table(full)+
 p('Values are percentages. Read within a column: each column is a different evidence condition. Missing average combines the no-PPI and no-function columns with equal weight. Clean and hard inputs may have different retrieved lists.')+
 fig('all_conditions','Mean pathway Recall@20 across all methods and conditions. Color supports comparison within each column; it does not make different evidence conditions interchangeable.')+
 table(seedtable)+
 p('The hard-query denominator is 8,967 hidden target occurrences per seed across 402 queries. Counts repeat a target when it appears in another clue draw or pathway. Mean pathway recall is a macro-average and is not recovered occurrences divided by 8,967. Both summaries are useful, but they answer different questions.')+
 p(f'<strong>Demonstration chosen without looking for a favorable result:</strong> the first development pathway in the saved split, seed 11, draw 110: <em>{D["pathway"]}</em>. Its supplied clues were {", ".join(D["clues"])}. The shortlist contained {D["retrieved_pool"]} candidates and the scoring denominator was {D["hidden"]} hidden recorded members. Head-only training recovered 15; adapted MOTIF recovered 17. All other fitted variants recovered 17 in this single example.')+
 p('This example demonstrates how a query is scored; it does not establish a pathway-specific biological discovery. The downloadable demo_top20.csv includes all ranked protein names, scores and recorded-member flags. The model is not using patient measurements.'))

tab('Statistics','How to read recall and the intervals',
 p('<strong>Recall@20</strong> is the number of hidden recorded members among the first 20 predictions divided by all scored hidden members of that pathway. If 6 of 15 hidden members appear in the first 20, recall is 40%. Precision would instead divide 6 by 20. Unretrieved targets remain in the recall denominator.')+
 p('We preserve the historical answer mask: all five initially sampled true members, plus the replacement, are excluded from scored answers; the denominator is pathway size minus five. In a hard query, one of those original five is no longer shown, but it is still not scored. Keeping this convention allows comparison with earlier pilots; changing it would define a different task.')+
 p('Shortlist coverage is the fraction of scored hidden targets that enter the pool. The maximum attainable Recall@20 is min(20, number of scored hidden targets in the pool) divided by all scored hidden targets. This ceiling can be lower than coverage because only 20 predictions are allowed. Neither measure is an achieved ranking result.')+
 p('For each pathway we average repeated clue draws and the three fitted seeds, then compare methods on that same pathway. The paired bootstrap samples entire overlap groups, with replacement, 5,000 times. Each sample contains all pathways belonging to each sampled group. We calculate the pathway-weighted mean difference for each sample and use its 2.5th and 97.5th percentiles as the interval.')+
 fig('paired_intervals','Paired differences in percentage points. Dots are estimates; horizontal bars are 95% overlap-group bootstrap intervals. The vertical zero line means equal average recall. The P19b row is a follow-up sensitivity analysis. P18 and P20 use hard queries; P19 and P19b use the missing-link average.')+
 p('An interval crossing zero means the data do not establish the direction of the difference under this analysis. It does not prove the methods are equal. An interval entirely above zero supports a positive development difference, but is not a guarantee about new datasets or clinical performance. These intervals are conditional on the three fitted seeds; they do not fully account for uncertainty from training on new seeds. Seed ranges are shown separately.')+
 p('The 134 development pathways form 93 overlap groups, not 1,206 independent samples. There has been substantial reuse of this development set and many comparisons. The intervals are exploratory, not adjusted for every comparison or prior model decision. The reserved set remains important for a final, prespecified confirmation.'))

tab('Audit','What was checked and what remains uncertain',
 table(pd.DataFrame([
 ['Reserved pathways','No predictions produced for any of the 125 reserved pathways.'],
 ['Group masking','Query overlap-group membership removed before retrieval, graph construction and relation-motif construction.'],
 ['Frozen weights','Maximum change exactly zero in all designated frozen parameters.'],
 ['New gate','Neutral initialization matches the reference; non-neutral gradient checks passed; gate and intended graph parameters changed during training.'],
 ['Random deletions','Removed message-edge counts match every assigned family deletion. Query attachments and reciprocal/PPI symmetry protected. P19b also preserves every membership edge.'],
 ['Archived prediction replay','4,824 archived checkpoint predictions reproduced every per-query hit count; rebuilt node and edge counts matched.'],
 ['Fresh retraining','Fresh ordinary reference 47.82%, archived reference 47.78%. 122 of 3,618 retrained prediction hit counts differ. Exact archived retraining was not achieved.'],
 ['Independent trainer check','The original trainer and new reference trainer produced identical final weights on the rebuilt seed-11 inputs. All new comparisons use the fresh reference.'],
 ['Unresolved numerical issue','The precise source of small archived-versus-fresh training drift was not isolated. Initial gradient differences were tiny; no definitive runtime cause is claimed.']
 ],columns=['Audit item','Finding']))+
 p('An amendment records the reproduction mismatch and the additional checks before the later experiments. We did not combine fresh experimental arms with an old baseline to make a favorable comparison. The exact checkpoint, code, input arrays, logs, predictions and audit records are included in the package.')+
 p('Remaining limits include a single static KG subset, incomplete membership labels, a restricted local graph and shortlist, only four training epochs, three seeds, partial rather than full GNN adaptation, and artificial missing-evidence mechanisms. Whole-source deletion is a useful stress test; it is not a measured model of how biomedical databases lose information. The split limits direct pathway overlap but cannot guarantee complete scientific independence between pathways or data sources. Proteins can be shared across splits: this is held-out pathway completion, not a test requiring entirely unseen protein identities or an independent new knowledge graph.'))

tab('Next steps','The next decision sequence',
 p('<strong>Keep the project objective stable:</strong> improve recovery of recorded pathway members when biological evidence is incomplete, and identify which model or training changes cause a reproducible improvement. These experiments justify continuing the MOTIF pathway task, while narrowing the claims.')+
 table(pd.DataFrame([
 ['1','Test the whole pipeline under missing evidence','Delete PPI/function links before retrieval as well as before message passing. Recompute vote and walk scores and the candidate union. Compare ordinary, family-deletion and biological-random-deletion policies on exactly the same intervention.','Report shortlist coverage, maximum attainable Recall@20, achieved recall, target counts and paired uncertainty. This separates retrieval failure from ranking failure.'],
 ['2','Improve robustness measurement','Use several prespecified clue draws for each missing-link condition, paired across methods. Add partial deletion rates rather than only removing a whole category.','A benefit should persist across draws and realistic levels of missingness without an unacceptable intact-evidence cost. Do not treat extra draws as independent pathways.'],
 ['3','Test one further learning innovation if warranted','A JEPA-inspired student could predict an intact-evidence teacher representation from a graph with missing links, in addition to the existing ranking loss.','Compare against the same graph-dropout model without the latent loss. Teacher and student must both exclude hidden pathway memberships. Fix loss weight and selection rules using training/development only.'],
 ['4','Test transfer separately if it becomes a main claim','Compare pretrained and random initialization under a deliberately matched trainable architecture, update budget and selection procedure.','The current P18 experiment supports adaptation, not a unique benefit of pretrained weights. A frozen random encoder is not a fair substitute for a properly trained random-initialized model.'],
 ['5','Confirm a single selected contribution','Before opening reserved pathways, lock the chosen model, training policy, clue draws, primary contrast, minimum worthwhile gain and acceptable intact-evidence loss.','Use the reserved groups once for confirmation. Report uncertainty and seed variation even if confirmation fails.']
 ],columns=['Order','Question','Planned action','Decision evidence']))+
 p('The JEPA option is future work, not a result. A cautious design would use an exponentially averaged teacher, stop gradients through its targets, and check that representations do not collapse to nearly identical vectors. It must not give the teacher the hidden answers. I-JEPA provides a methodological inspiration from images, not evidence that this objective will help PrimeKG. [8]')+
 p('Medical relevance would require additional work after computational confirmation: checking selected recovered or proposed memberships against independent evidence, then choosing a disease-focused use case and experimental validation. The current results establish an annotation-recovery capability and a robustness hypothesis, not treatment recommendations.'))

refshtml=''.join(f'<li><a href="{url}">{html.escape(title)}</a> {html.escape(note)}</li>' for title,url,note in refs)
tab('Run and references','Reproduce the evidence and teach the experiment',
 p('Unzip the code package into one folder. Open the notebook to inspect and recompute the saved summaries without training a model. Its cells define the metrics, show the primary comparisons, recompute one interval and display the preselected pathway example. The separate HTML file is self-contained and needs no internet connection to show its figures.')+
 '<pre>python3.12 -m venv --system-site-packages .venv\nsource .venv/bin/activate\nbash setup_next.sh\npython next_stage.py prepare --workers 4\npython next_stage.py train --arms partial,head_only\npython analyze_next.py\npython next_stage.py train --arms family_drop,random_drop\npython next_stage.py train --arms static_gate,message_gate\npython prepare_membership_control.py --workers 4\npython next_stage.py train --arms random_bio_drop\npython analyze_next.py\npython run_demo.py</pre>'+
 p('The actual run used Linux x86_64, Python 3.12 and CPU PyTorch. Native Mac execution has not been tested. Allow roughly 12 GB disk and 10 GB RAM for preparation and fitting. Setup downloads pinned dependencies and the official MOTIF checkpoint. Copy the experiment directory before a new scientific run because matching filenames are overwritten. The full KG.csv and a multi-gigabyte cache are not needed for the supplied reduced-data reproduction; the cache is regenerated.')+
 p('The package contains the real reduced graph, model checkpoints, result tables, per-query predictions, training logs, protocols, audits, notebook and source files. README.md explains the command sequence and reproduction checks. Failed checks must be resolved before interpreting a rerun. A separate original-trainer replay was performed for validation; it is not one of the 21 experimental fits.')+
 '<h3>References and their role</h3><ol>'+refshtml+'</ol>')

css='''*{box-sizing:border-box}body{margin:0;background:#f4f7f9;color:#20323e;font:17px/1.58 system-ui,-apple-system,Segoe UI,sans-serif}header{background:#183b56;color:white;padding:32px max(24px,calc((100vw - 1250px)/2))}header h1{font-size:34px;line-height:1.2;margin:4px 0 12px}header p{max-width:1050px;margin:0}.meta{color:#cce1ed;font-size:14px;letter-spacing:.04em}nav{position:sticky;top:0;z-index:5;display:flex;gap:6px;flex-wrap:wrap;padding:13px max(16px,calc((100vw - 1250px)/2));background:white;border-bottom:1px solid #d7e1e8}nav button{background:#eff4f7;border:1px solid #d4e1e9;border-radius:5px;padding:9px 12px;font:600 14px system-ui;cursor:pointer;color:#234457}nav button[aria-selected=true]{background:#235b7c;color:white;border-color:#235b7c}main{max-width:1250px;margin:25px auto;padding:0 22px 70px}.pane{display:none;background:white;padding:30px;border:1px solid #e0e7ec;border-radius:8px}.pane.active{display:block}h2{font-size:28px;line-height:1.25;margin-top:0}h3{font-size:22px}p{max-width:1100px}table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.45;margin:18px 0 24px}th,td{border:1px solid #d5e0e6;text-align:left;padding:12px;vertical-align:top}th{background:#e7f0f6;color:#153c56}tr:nth-child(even)td{background:#f8fafb}.table-scroll{overflow-x:auto}figure{margin:28px 0}figure img{width:100%;height:auto;border:1px solid #e4e9ed}figcaption{font-size:14px;line-height:1.5;color:#4d636f;margin-top:10px}pre{background:#f2f6f8;padding:20px;border:1px solid #dce5ea;border-radius:5px;overflow-x:auto;font-size:14px}a{color:#126486}li{margin:12px 0}footer{font-size:14px;color:#607787;margin:24px 0}.print{margin-left:auto}@media(max-width:720px){header h1{font-size:27px}.pane{padding:18px}nav{position:static}body{font-size:16px}th,td{padding:8px}}@media print{nav{display:none}header{background:white;color:black;padding:0}.meta{color:black}.pane{display:block;break-before:page;border:0;padding:0}main{max-width:none;padding:0;margin:0}figure{break-inside:avoid}body{background:white;font-size:11pt}table{font-size:9pt}a{color:black}footer{display:none}}'''
nav=''.join(f'<button id="tab{i}" role="tab" aria-controls="pane{i}" aria-selected="{str(i==0).lower()}" tabindex="{0 if i==0 else -1}" onclick="show({i})">{label}</button>' for i,(label,_,_) in enumerate(tabs))
panes=''.join(f'<section id="pane{i}" role="tabpanel" aria-labelledby="tab{i}" class="pane {"active" if i==0 else ""}"><h2>{title}</h2>{body}</section>' for i,(_,title,body) in enumerate(tabs))
js='''function show(i){document.querySelectorAll('.pane').forEach((p,k)=>p.classList.toggle('active',k===i));document.querySelectorAll('[role=tab]').forEach((b,k)=>{b.setAttribute('aria-selected',k===i);b.tabIndex=k===i?0:-1});history.replaceState(null,'','#'+i)}document.querySelector('[role=tablist]').addEventListener('keydown',e=>{let bs=[...document.querySelectorAll('[role=tab]')],i=bs.indexOf(document.activeElement);if(i<0)return;let j=i;if(e.key==='ArrowRight')j=(i+1)%bs.length;else if(e.key==='ArrowLeft')j=(i+bs.length-1)%bs.length;else if(e.key==='Home')j=0;else if(e.key==='End')j=bs.length-1;else return;e.preventDefault();show(j);bs[j].focus()});let initial=Number(location.hash.slice(1));if(Number.isInteger(initial)&&initial>=0&&initial<12)show(initial);'''
report='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>PrimeKG MOTIF Experiments P18 through P20</title><style>'+css+'</style></head><body><header><div class="meta">RESEARCH DEVELOPMENT REPORT · NOVEMBER 19 2026</div><h1>Learning from incomplete biological graphs</h1><p>MOTIF experiments P18 through P20 • 21 experimental fits • Real PrimeKG data • Reserved pathways remain unscored</p></header><nav role="tablist" aria-label="Report sections">'+nav+'</nav><main>'+panes+'<footer>Development evidence, not clinical validation. All results derive from the accompanying saved predictions. Use browser Print to print all tabs.</footer></main><script>'+js+'</script></body></html>'
(O/'PrimeKG_MOTIF_Experiments_P18_P20.html').write_text(report)

# A short, deliberately paginated Word briefing complements the detailed tabs.
doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=Inches(.65);sec.bottom_margin=Inches(.65);sec.left_margin=Inches(.72);sec.right_margin=Inches(.72)
for sty in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3']:
    doc.styles[sty].font.name='Calibri';doc.styles[sty].font.color.rgb=RGBColor(0,0,0)
    for border in list(doc.styles[sty].element.iter(qn('w:pBdr'))):
        border.getparent().remove(border)
doc.styles['Normal'].font.size=Pt(11)
doc.styles['Normal'].paragraph_format.space_after=Pt(7)
doc.styles['Normal'].paragraph_format.line_spacing=1.08
doc.styles['Title'].font.size=Pt(26);doc.styles['Heading 1'].font.size=Pt(19);doc.styles['Heading 2'].font.size=Pt(13)
for h in ['Heading 1','Heading 2']:doc.styles[h].paragraph_format.keep_with_next=True
foot=sec.footer.paragraphs[0];foot.alignment=2
foot.add_run('PrimeKG MOTIF development experiments  |  ')
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
def para(s):return doc.add_paragraph(s)
def heading(s):return doc.add_heading(s,level=1)
def sub(s):return doc.add_heading(s,level=2)
def pic(name,caption,width=6.8):
    doc.add_picture(str(R/'figures'/f'{name}.png'),width=Inches(width))
    q=para(caption);q.style='Caption';q.runs[0].font.color.rgb=RGBColor(60,70,75)
def tbl(headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.autofit=False
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for cell,h,w in zip(t.rows[0].cells,headers,widths):cell.text=h;cell.width=Inches(w)
    for row in rows:
        cells=t.add_row().cells
        for cell,x,w in zip(cells,row,widths):cell.text=str(x);cell.width=Inches(w)
    for ri,row in enumerate(t.rows):
        for cell in row.cells:
            pr=cell._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
            for edge in ['top','left','bottom','right']:
                x=OxmlElement('w:'+edge);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'5');x.set(qn('w:color'),'D9D9D9');b.append(x)
            pr.append(b);m=OxmlElement('w:tcMar')
            for edge in ['top','left','bottom','right']:
                x=OxmlElement('w:'+edge);x.set(qn('w:w'),'90');x.set(qn('w:type'),'dxa');m.append(x)
            pr.append(m);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'DCEAF3' if ri==0 else ('F5F8FA' if ri%2==0 else 'FFFFFF'));pr.append(shade)
            for pp in cell.paragraphs:
                pp.paragraph_format.space_after=Pt(2);pp.paragraph_format.space_before=Pt(2)
                for rr in pp.runs:rr.font.size=Pt(10);rr.bold=ri==0
        nr=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(nr)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    para('')
    return t
def page():doc.add_page_break()

doc.add_heading('Learning from incomplete biological graphs',0)
para('MOTIF experiments P18 through P20\nMentor and student briefing   •   November 19 2026')
para('We completed 21 experimental fits on real PrimeKG data. The clearest findings are that adapting the graph layers adds value beyond adapting the final scorer, and that training with missing biological links improves recovery under the tested missing-link conditions. Our new adaptive message gate did not improve the primary outcome.')
sub('The research question')
para('Given a few supplied proteins and permitted background relationships, can a graph model recover other recorded members of a biological pathway? This is a controlled test of biological knowledge recovery. It does not yet establish benefits in diagnosis, treatment or patient outcomes.')
tbl(['Pilot','Main finding','Difference in recall points'],[
 ['P18','Adapt graph layers plus scorer versus scorer alone','+1.53 [95% interval +0.76 to +2.32]'],
 ['P19b','Random biological deletion versus ordinary training under missing links','+1.66 [+0.76 to +2.78]'],
 ['P19b','Whole-family versus random biological deletion','+0.29 [−0.50 to +1.11]'],
 ['P20','Adaptive message gate versus ordinary adapted MOTIF','−0.07 [−0.20 to +0.05]']], [0.72,4.15,1.95])
sub('Why the transfer quotation needs context')
para('Galkin’s statement describes the difficulty of transferring models between graphs with different entity and relation vocabularies. In the same 2023 article, he introduces ULTRA as a way to address that difficulty. MOTIF later extends this line of work with richer structural relation patterns. Transfer is possible; its usefulness on a new biomedical task still requires testing. [1–3,9]')
para('All findings here use 134 development pathways. The 125 reserved pathways remain unscored. The original P19 comparison was positive, but a stronger follow-up control narrowed its interpretation; that change is part of the scientific result.')

page();heading('How the experiments were organized')
para('A pathway is a catalogued process represented by recorded member proteins. A query asks the model to recover hidden members using supplied clues and background links. A fit is one complete training run. Seven methods and three seeds produced 21 fits and 25,326 prediction records across 1,206 query settings. Those settings reuse 134 pathways; they are not independent patients or pathways.')
tbl(['Element','Exact design'],[
 ['Real data','42,646 membership links; 321,075 unique undirected PPI pairs; 69,530 molecular-function annotations. Symmetric and reverse message roles are added later; each query uses a subset.'],
 ['Split','746 training, 134 development, 125 reserved pathways, each with 10–100 recorded members. Membership-overlap groups stay together.'],
 ['Leakage protection','Only training memberships are background. Remove a training query’s entire overlap-group memberships before retrieval and graph construction.'],
 ['Clues','Hard query: four recorded members plus one annotation-matched replacement. Clean query: five recorded members. Unrecorded does not mean biologically disproven.'],
 ['Candidate shortlist','Union of top 64 fixed-vote and top 64 graph-walk candidates from 10,849 proteins; at most 128 outputs are eligible before ranking.'],
 ['Training','Four epochs, clue draws 20–23, seeds 11/17/31, AdamW at 0.0001, weight decay 0.0001, gradient clip 1. Final epoch retained.'],
 ['Evaluation','Hard and clean: 402 queries each. Three clues, no PPI and no functions: 134 each. Missing average combines the last two.']], [1.30,5.52])
para('The loss encourages a retrieved recorded member to score above a retrieved unrecorded candidate. There are 2,984 presentations and 2,965 updates per fit; 19 queries without usable ranking supervision are skipped. Unrecorded candidates are not confirmed biological negatives.')
para('All link-removal comparisons retain the shortlist retrieved before deletion. The present question is whether the scorer tolerates missing links once candidates are already available. The next pipeline test must also delete links before retrieval.')

page();heading('P18 tests whether graph adaptation matters')
para('MOTIF encodes structural patterns among relation types and then passes numerical messages between connected entities. Our merged query connects all clues to one anonymous query node. Evidence can combine inside the graph before the final scoring head ranks proteins. The loaded entity encoder has six layers and 64-number representations. [2,3]')
tbl(['Method','Updated parameters'],[['Head only','16,641 parameters in the final scorer; all graph weights frozen.'],['Adapted MOTIF','50,049 parameters: last two graph layers and scorer; first four graph layers and relation encoder frozen.']], [1.55,5.27])
pic('P18_head_and_graph','Bars show mean hard-query Recall@20; dots show three seeds. Inputs, candidate lists, initial scores and training schedule are matched.',6.5)
para('Recall rose from 46.29% to 47.82%, a gain of 1.53 points [0.76, 2.32]. In plain language, adapting the graph layers recovered about 1.5 more recorded members per 100 hidden members on an average pathway. This supports a real contribution from graph adaptation under the tested schedule.')
para('It does not prove that pretraining is necessary or that adapting all six layers would be better. Under missing links, the same comparison was only +0.21 points with an interval spanning zero. Therefore the benefit is not established in every condition.')
para('Next decision: retain adapted MOTIF as the reference, then change training evidence while holding its architecture fixed.')

page();heading('P19 tests training with missing biological evidence')
para('Whole-family deletion removes a category of relations, such as every PPI link in a query graph. It is different from masking an overlap group of pathways to prevent answer leakage. Training assignments are intact with probability 0.50, no PPI with probability 0.25 and no molecular functions with probability 0.25.')
para('The realized assignments were 1,491 intact, 761 no-PPI and 732 no-function presentations. The random control deletes the same number of directed message edges and preserves reciprocal roles and query attachments. All graph-dependent features are recomputed after deletion. Counts match; topology and node degrees do not.')
pic('P19_training_comparison','The missing-link score averages tests with PPI absent and molecular-function annotations absent. The biological-only random arm is the later P19b control.',6.6)
para('The original result favored whole-family deletion: 45.87% versus 44.85% for random background deletion, a +1.02-point difference [0.31, 1.88]. But random background deletion could remove membership links that the family policy preserved.')
para('P19b corrected that concern by restricting random deletion to PPI and function links. It reached 45.58%. The remaining family advantage was +0.29 points [−0.50, 1.11], which does not establish special superiority of whole-family deletion. P19b was a follow-up sensitivity analysis, not independent confirmation.')
para('Both biological deletion policies beat ordinary training’s 43.92% missing-link score: +1.66 points for random biological deletion and +1.95 for family deletion. Small intact-query decreases do not prove harm or equivalence. Next: test deletion before retrieval and across several clue draws.')

page();heading('P20 tests an addition inside message passing')
para('We added a learned multiplier to each receiving node’s aggregate message from one relation type, in the last two GNN layers. The adaptive gate receives the node state, incoming aggregate and relation representation. Each has 64 numbers; a 192-to-16-to-1 network produces a multiplier between zero and two.')
pic('message_gate_architecture','The gate acts before relation types are combined. It weights an aggregate, not each individual edge. A multiplier of one leaves the original computation unchanged.',6.8)
para('Zero initialization of the final gate layer makes every multiplier initially one. The relation-only control uses the same number of parameters but only relation features. Its coefficient is shared across nodes within a query and can vary across queries. Both gate models have 56,259 trainable parameters, versus 50,049 in ordinary adapted MOTIF.')
tbl(['Method','Hard-query recall'],[['Ordinary adapted MOTIF','47.82%'],['Relation-only gate','47.77%'],['Adaptive gate','47.75%']], [4.8,2.02])
para('The adaptive gate’s primary difference was −0.07 points [−0.20, +0.05]; versus the relation-only control it was −0.03 [−0.10, +0.05]. The architecture was implemented and trained, but its intended benefit was not demonstrated. Small secondary gains do not overturn this result.')
para('A possible explanation is that weighting an already combined message is too coarse to identify useful individual neighbors. This is an untested explanation. Learned graph conditioning also has substantial prior art, so the extension is not a claim to invent gating. [6,7]')

page();heading('How to interpret the results responsibly')
pic('paired_intervals','Dots show paired recall differences; bars are 95% overlap-group bootstrap intervals. Zero means equal mean performance. P18 and P20 use hard queries; P19 and P19b use missing-link queries.',6.8)
para('Recall@20 is the fraction of hidden recorded members among the first 20 predictions. Recovering 6 of 15 hidden members means 40% recall, not 30% precision. Targets missing from the shortlist remain in the denominator. The historical mask excludes all five original true clues and the replacement, giving a denominator of pathway size minus five.')
para('We first average seeds and repeated clue draws within each pathway, then bootstrap the 93 whole overlap groups 5,000 times. This respects grouping and pairing. Intervals are exploratory, conditional on the fitted seeds and not adjusted for all previous comparisons. Extra clue draws do not create new independent pathways.')
para('An interval including zero means the direction is not established. It does not establish equality. An interval above zero supports a development difference but does not guarantee medical benefit. Report absolute recall, paired differences, target counts and seed ranges together.')
sub('A preselected demonstration')
para('The first development pathway in the saved split was ROS and RNS production in phagocytes. On seed 11 and clue draw 110, its pool contained 104 proteins and 29 scored hidden members. Head-only training recovered 15 and adapted MOTIF recovered 17. It was selected by split position, not favorable performance. The package includes the ranked protein names and labels.')

page();heading('Audit findings and an ordered next plan')
para('Archived checkpoints reproduced all 4,824 checked per-query hit counts on rebuilt inputs. Fresh retraining differed slightly from archived training: 47.82% versus 47.78%, with 122 of 3,618 per-query hit counts changed. The precise numerical source remains unresolved. The original and new trainers produced identical final seed-11 weights on the rebuilt inputs; all new comparisons use the fresh reference. The amendment and audit files preserve these facts.')
para('Frozen weights remained unchanged. Neutral gate initialization matched the reference; gradient checks passed. Deletion counts, reciprocal roles, query protection and P19b membership preservation passed. Reserved pathways were never scored. These checks strengthen interpretation but do not remove limitations of incomplete labels, a static graph and repeated development-set use.')
tbl(['Order','Next experiment and decision'],[
 ['1','Delete links before retrieval and message passing. Report shortlist coverage, attainable Recall@20 and achieved recall for ordinary, family and random biological training.'],
 ['2','Repeat missing-link tests across prespecified clue draws and partial deletion rates. Require consistent benefit and quantify intact-evidence cost.'],
 ['3','If justified, test one JEPA-inspired latent-prediction loss against the same supervised graph-dropout architecture. Both teacher and student must exclude hidden pathway memberships.'],
 ['4','If claiming transfer benefit, separately compare pretrained and random initialization with matched trainable architectures and budgets. P18 alone does not answer this.'],
 ['5','Lock the selected model, primary contrast, draws, worthwhile effect and acceptable intact loss before one confirmation on the 125 reserved pathways.']], [0.6,6.22])
para('A future JEPA-inspired model could learn to predict a permitted full-evidence representation from a graph with missing links. An averaged teacher, stopped target gradients and collapse checks are possible design choices. This has not been run here; image-based JEPA is inspiration rather than evidence of biomedical effectiveness. [8]')
para('The project now has a defensible model-adaptation result and a specific robustness direction. It should retain the pathway-recovery objective, reject unsupported success claims for the gate and postpone clinical claims until independent biological validation.')

page();heading('Files reproduction and references')
para('Start with PrimeKG_MOTIF_Experiments_P18_P20.html for the tabbed tutorial. The notebook recomputes saved summaries and a paired interval. The ZIP contains the reduced real graph, source, trained weights, predictions, logs and protocols. README.md gives full training commands. No reserved predictions are included.')
para('Run on Linux with Python 3.12. The executed pilot used CPU PyTorch. Allow approximately 12 GB disk and 10 GB RAM; native Mac execution has not been tested. Copy the directory before rerunning because matching result filenames are overwritten. The separate original-trainer audit replay is not counted among the 21 experimental fits.')
for i,(title,url,note) in enumerate(refs,1):
    pp=para(f'{i}. {title}\n{url}')
    for rr in pp.runs:rr.font.size=Pt(9)
para('References motivate the architecture and experimental controls. They do not supply the numerical pilot results, which come from the accompanying saved predictions. The report distinguishes proposed future work from experiments completed on November 19 2026.')
doc.save(O/'PrimeKG_MOTIF_Mentor_Brief_P18_P20.docx')

# An executed notebook will be written by the separate run command.
nb=nbf.v4.new_notebook();nb.metadata['kernelspec']={'name':'python3','display_name':'Python 3','language':'python'}
md=nbf.v4.new_markdown_cell;code=nbf.v4.new_code_cell
nb.cells=[md('# PrimeKG MOTIF experiments P18 through P20\n\nThis notebook teaches the completed experiments using the saved results. Unzip the full package and open this notebook from its root. The first cells need pandas, NumPy and matplotlib, not PyTorch. They do not train a model or open reserved pathways. Training commands are provided at the end. All intervals are exploratory development intervals.'),
code('''from pathlib import Path
import json
import numpy as np
import pandas as pd
from IPython.display import display, Image

ROOT = Path.cwd()
if not (ROOT / "results" / "summary.csv").exists():
    raise FileNotFoundError("Open this notebook from the root of the unzipped code package.")
summary = pd.read_csv(ROOT / "results/summary.csv")
contrasts = pd.read_csv(ROOT / "results/contrasts.csv")
display(pd.Series(json.loads((ROOT / "results/analysis_audit.json").read_text())))'''),
md('## Read the absolute results\n\nEach cell below is mean pathway Recall@20, expressed as a percentage. A hidden target outside the candidate list still counts as missed. The missing_links column averages no_ppi and no_functions; it is not an additional independent test. All methods use the same candidate pool for a matched query.'),
code('''display(summary.pivot(index="arm", columns="condition", values="recall").mul(100).round(2))
display(Image(filename=str(ROOT / "figures/P19_training_comparison.png")))'''),
md('## Compare methods using the same pathways\n\nP18 tests graph adaptation. P19 tests whole-family deletion against random background deletion. P19b preserves background membership links in the random control and changes the interpretation. P20 tests our new gate. Differences are percentage points, not relative percent improvements.'),
code('''selected = [
    ("hard", "partial", "head_only"),
    ("missing_links", "family_drop", "random_drop"),
    ("missing_links", "family_drop", "random_bio_drop"),
    ("missing_links", "random_bio_drop", "partial"),
    ("hard", "message_gate", "partial"),
    ("hard", "message_gate", "static_gate"),
]
rows = []
for condition, left, right in selected:
    row = contrasts[(contrasts.condition == condition) & (contrasts.left == left) & (contrasts.right == right)].copy()
    row[["difference", "low", "high"]] *= 100
    rows.append(row)
display(pd.concat(rows).round(3))'''),
md('## Recompute the paired bootstrap\n\nWe average seeds and draws within each pathway, then resample whole overlap groups. A group can be selected more than once. All of its pathways move together. We calculate a pathway-weighted difference for each resample. This avoids pretending that repeated queries are independent pathways. This interval is conditional on the three fitted seeds.'),
code('''def paired_group_interval(values, groups, repeats=5000, seed=20261119):
    """Return observed mean and percentile interval for paired pathway effects.

    values: one method difference per pathway, in recall fractions.
    groups: membership-overlap group for each pathway.
    Entire groups are sampled, retaining all their pathways and multiplicity.
    """
    values, groups = np.asarray(values), np.asarray(groups)
    unique = np.unique(groups)
    sums = np.array([values[groups == g].sum() for g in unique])
    counts = np.array([(groups == g).sum() for g in unique])
    index = np.random.default_rng(seed).integers(len(unique), size=(repeats, len(unique)))
    sampled = sums[index].sum(1) / counts[index].sum(1)
    return np.array([values.mean(), *np.quantile(sampled, [.025, .975])])

pathways = pd.read_csv(ROOT / "results/pathway_summary.csv")
wide = pathways[pathways.condition == "hard"].pivot(index=["path", "group"], columns="arm", values="recall")
estimate = paired_group_interval(wide.partial - wide.head_only, wide.index.get_level_values("group"))
saved = contrasts[(contrasts.condition == "hard") & (contrasts.left == "partial") & (contrasts.right == "head_only")].iloc[0]
assert np.allclose(estimate, saved[["difference", "low", "high"]].to_numpy(dtype=float))
print("P18 difference, lower bound, upper bound in percentage points:", np.round(100 * estimate, 3))'''),
md('## Examine the preselected demonstration\n\nThe first development pathway in the saved split was used, rather than searching for a favorable example. A top-20 protein marked false is unrecorded in this pathway, not necessarily biologically disproven.'),
code('''demo = json.loads((ROOT / "results/demo.json").read_text())
print(demo["selection"])
print("Pathway:", demo["pathway"])
print("Supplied clues:", ", ".join(demo["clues"]))
print("Candidates:", demo["retrieved_pool"], "Scored hidden members:", demo["hidden"])
display(pd.DataFrame(demo["results"]))
ranks = pd.read_csv(ROOT / "results/demo_top20.csv")
display(ranks[ranks.arm == "partial"].drop(columns="arm"))'''),
md('## Check seed variation and the reproduction audit\n\nCounts below are target occurrences repeated across queries, not unique biological discoveries. Mean pathway recall does not equal pooled hits divided by pooled hidden counts. Archived checkpoint replay was exact, but fresh training drifted slightly; all new comparisons therefore use the fresh reference.'),
code('''seed_results = pd.read_csv(ROOT / "results/seed_summary.csv")
display(seed_results[seed_results.condition == "hard"])
display(pd.Series(json.loads((ROOT / "results/reproduction_validation.json").read_text())))
assert json.loads((ROOT / "results/analysis_audit.json").read_text())["reserved_predictions"] == 0'''),
md('## Optional actual inference and full training\n\nAfter installing the pinned PyTorch environment using `setup_next.sh`, run `python run_demo.py` in a terminal. It reconstructs this real graph query, loads the seven trained seed-11 models and produces `results/demo_top20.csv`. It does not require the large cache.\n\nFor a full rerun, follow README.md: prepare caches, train the specified arms, build the P19b control, and run the analysis. Copy the folder first to preserve these results. A native Mac installation was not tested; the executed experiments used Linux and CPU PyTorch. The first notebook cells can be used without installing the GNN environment.\n\nDo not select reserved pathways while developing or tuning a model. Future JEPA or retrieval experiments are proposals, not results in this notebook.')]
nbf.write(nb,R/'PrimeKG_MOTIF_Results_Tutorial.ipynb')
(R/'references.json').write_text(json.dumps([dict(title=t,url=u,role=n) for t,u,n in refs],indent=2))
(R/'results/report_key_comparisons.csv').write_text(key.to_csv(index=False))
print('Built HTML, Word brief and notebook source.')
