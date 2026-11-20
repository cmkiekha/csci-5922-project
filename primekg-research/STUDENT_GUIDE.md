# Student guide to MOTIF and GNN experiments

We know only part of a biological process. Can a model use the surrounding network to find the parts we have hidden—and what makes its answers more trustworthy?

This guide helps you explore the existing results, run real predictions, and begin controlled model development. Start with the first exercise even if you already work with large language models. A successful software run and evidence for a better scientific model are different achievements.

## 1 Start with the question

**A pathway** is a recorded collection of proteins associated with a biological process. We supply a few proteins, hide the other recorded members, and ask a model to rank possible missing members. PrimeKG supplies the background relationships. The medical motivation is to improve how we prioritize biological hypotheses; this experiment does not establish a drug treatment or a causal mechanism.

**MOTIF** means MOTif-Induced Framework for Knowledge Graph Foundation Models. It is our published reference model. It learns how types of relationships occur together and uses those representations when information travels through the graph. The paper is *How Expressive are Knowledge Graph Foundation Models?* (ICML 2025). Our project adds a pathway-completion interface, audited evidence masks, partial fine-tuning and experimental training/model components around that backbone.

| Your first goal | What you will do | What it establishes |
| --- | --- | --- |
| Understand the result | Open the presentation and recompute saved summaries | You can explain the experiment and its measurements |
| Run the model | Run the prespecified MOTIF demonstration | The graph, checkpoint and prediction code work together |
| Learn how training works | Run 12 optimizer updates | Gradients change the intended parameters while frozen weights remain unchanged |
| Test a new idea | Run a planned, matched comparison on many pathways and seeds | Whether the change improves this task within measured uncertainty |

Open `docs/PrimeKG_Student_Presentation.html` for the visual introduction. Open `docs/PrimeKG_Experiment_Register.html` for the central experiment history. The register uses explicit historical namespaces because some earlier packages reused pilot numbers.

## 2 Words and data you need

| Term | Meaning in this project |
| --- | --- |
| Node | One object, such as a protein, pathway or molecular-function annotation |
| Edge | One recorded relationship between two objects |
| Starting protein or clue | A protein supplied as part of the question. Its surrounding connections provide evidence about the missing members |
| Candidate | A protein that could be returned as an answer |
| Shortlist | The proteins selected by the retrieval rules for the neural model to score |
| Ranking | Ordering candidate proteins from highest to lowest model score |
| Message passing | Updating a node’s numerical representation using transformed information from neighboring nodes |
| Scoring head | The final small neural network that turns a candidate representation into one ranking score |
| Frozen weight | A model parameter kept unchanged during training; its computations still run or are exactly cached |
| Model fit | One complete training run for one method and random seed |
| Seed | A number controlling reproducible random choices, including training-example order |
| Evaluation query | One pathway question with one selected set of starting proteins and one evidence condition |
| Teacher | A second model that produces numerical training targets for another model. In P22 its trainable weights follow a moving average of the student’s weights |

The included reduced graph has **42,646 protein–pathway membership pairs, 321,075 undirected protein-interaction pairs and 69,530 protein–molecular-function pairs**. These are source pairs; the computational graph also creates directional message roles, so its edge count is different.

There are **10,849 candidate proteins** with a recorded pathway membership somewhere in the reduced data. Of 2,020 pathways, the pilot uses 1,005 with 10–100 members: **746 training, 134 development and 125 reserved**. These restrictions define the population studied; they do not cover every biological pathway or every human protein.

Strongly overlapping pathways stay in one split. For example, if pathway A contains proteins A, B, C, D and pathway B contains A, B, C, E, testing whether C belongs to pathway A while exposing pathway B’s membership makes the task easier. We group pathways sharing at least half of their combined distinct members, including chains of such overlaps. For each training question, the group’s membership edges are removed **before retrieval, graph construction and cached representations**. Development and reserved membership records are not background evidence.

The usual hard question supplies four recorded members and one protein not recorded as a member of that pathway. The model is not told which protein was substituted. “Not recorded” does not prove that the protein has no biological role. The clean question supplies five recorded members. The five originally selected genuine members remain excluded from scored answers even when one is replaced; the denominator remains pathway size minus five.

**Keep the 125 reserved pathways closed.** Split membership may be inspected for accounting, but do not generate their predictions, choose examples from them, or tune settings using their outcomes.

## 3 Explore results without installing the GNN

Double-click the HTML presentation in Finder or File Explorer. It works locally without a server. GitHub’s ordinary file view shows HTML source; download it or open your cloned local copy to use its tabs.

For a runnable results lesson, open `docs/PrimeKG_P21_P22_Student_Notebook.ipynb` in VS Code or Jupyter. Saved outputs are already included. Its calculations use saved results and do not train a GNN or score reserved pathways.

From the `primekg-research` folder, an optional separate analysis environment is:

```bash
python3 -m venv .venv-analysis
source .venv-analysis/bin/activate
python -m pip install numpy pandas matplotlib ipython jupyterlab
python -m jupyter lab docs/PrimeKG_P21_P22_Student_Notebook.ipynb
```

The activation command above is for macOS/Linux. On Windows use the environment’s `Scripts/activate` equivalent. A fresh installation needs Internet access. This analysis environment is separate from the pinned neural-model environment below.

**Recall at 20** is the fraction of hidden recorded members found in the first 20 predictions. If there are 29 hidden members and 17 are returned, Recall@20 is 17/29 = 58.62%. That is different from precision, which would be 17/20 = 85% for a list of 20. Hidden members outside the shortlist still count as misses.

Across pathways we average pathway recall, giving each pathway equal weight. We also report recovered-member counts, seed variation and paired uncertainty intervals. Repeated questions about the same pathway are not independent biological discoveries.

Student checkpoint: explain why a model cannot recover a protein that never entered its candidate list, and why changing that list while changing the neural model prevents a clean attribution of the gain.

## 4 Run real MOTIF predictions

**Tested neural environment:** Linux x86_64, Python 3.12, PyTorch 2.8.0 CPU. Native macOS and Apple Silicon neural installation have not been validated. Mac users can inspect the HTML/notebook locally and use a university Linux machine for the GNN. The short demo avoids the large cache. Full historical preparation needs approximately 12 GB free disk and 10 GB RAM; these are working estimates, not minimum guarantees.

First restore the saved trained checkpoints. From `primekg-research` in the complete collection:

```bash
python3 tools/restore_assets.py ../large_files/PrimeKG_Runtime_Assets.zip
```

For a GitHub clone, download that asset from the team’s Release and provide its actual local path. The restoration tool verifies all 48 expected checkpoint files before writing any. An existing different file is not overwritten.

Then install the neural environment. Run from `primekg-research`:

```bash
cd motif_stage3
python3.12 -m venv .venv
source .venv/bin/activate
bash setup_next.sh
cd ..
python tools/student_lab.py inspect-data
python tools/student_lab.py demo --output runs/my_first_demo
```

`setup_next.sh` downloads the official MOTIF source and published checkpoint, pins the source to commit `30b2ff3c64892a14f1715b3e929855fc1abd2c81`, and runs implementation checks. `motif_core.py` also verifies the published checkpoint’s SHA256 identity before loading it. These downloads require access to GitHub, PyTorch and PyG package servers. The authors’ complete upstream repository is not copied into this handoff.

The demo uses the **first development pathway in the fixed split**, “ROS and RNS production in phagocytes,” with clue draw 110 and training seed 11. This selection was made by position, not by choosing a favorable outcome.

| Method in the demo | What changes from the published model | Hidden members recovered in top 20 |
| --- | --- | --- |
| `pretrained` | No parameters adapted to this pathway task | 13 of 29, or 44.83% |
| `head_only` | Only the final score calculator was trained | 15 of 29, or 51.72% |
| `partial` | Last two entity message-passing layers and score calculator were trained | 17 of 29, or 58.62% |

These counts were reproduced when preparing this handoff. They illustrate prediction behavior on **one question**, not evidence that these differences hold across pathways. The broader experiments in the register answer that scientific question.

Read `runs/my_first_demo/demo.json` for the inputs and counts. Read `top20.csv` for protein names, scores and recorded-member flags. Scores are ranking values, not calibrated probabilities. The input contains 104 retrieved candidates before eligibility exclusions and 29 scored hidden members.

Student checkpoint: compare the three top-20 lists. Identify which recorded members moved into the list after adaptation, without interpreting a high score as proof of a causal role.

## 5 Train and trace one update

Training adjusts numerical parameters so recorded hidden members tend to score above eligible candidates that lack that membership annotation. For each training question, the loss averages `softplus(negative_score - positive_score)` over its positive–negative pairs. “Negative” here means unrecorded in the benchmark, not biologically disproven.

An update computes scores, computes that loss, propagates gradients backward, clips the gradient norm at 1, and applies AdamW. Historical partial fine-tuning used learning rate 0.0001, weight decay 0.0001, four epochs and seeds 11, 17 and 31. Each epoch uses one of the four prespecified starting-protein draws 20–23. The final epoch is evaluated, rather than selecting the best development checkpoint.

The reference has six relation-representation layers and six entity message-passing layers of width 64. Partial fine-tuning leaves the relation encoder and first four entity layers frozen. It trains entity layers five and six plus the existing scoring head: **50,049 trainable parameters**. This is direct parameter fine-tuning, not LoRA. The frozen computations depend on the graph, so graph edits require their cached outputs to be rebuilt.

Run this small exercise from `primekg-research`, with the GNN environment active:

```bash
python tools/student_lab.py smoke-train --steps 12 --arm partial --seed 11 --lr 0.0001 --output runs/my_first_training
```

The exercise uses 12 training questions, writes a loss/gradient log and saves an exercise-only checkpoint. It evaluates neither development nor reserved pathways. During handoff validation it completed all 12 updates, changed 20 parameter tensors and left every frozen parameter exactly unchanged. A decreasing loss is not required at each successive step because each step sees a different question.

Repeat with `--arm head_only` and a new output directory to observe which parameters can change. Do not compare these tiny exercises as if they were completed scientific fits. The wrapper refuses to reuse an output directory, protecting earlier exercise outputs.

| Code location | What to inspect |
| --- | --- |
| `motif_stage3/data/pilot/common.py` | Reduced arrays, candidate identities and fixed group split |
| `motif_stage3/motif_core.py` | Checkpoint loading, group masks, frozen prefix, trainable suffix and ranking loss |
| `motif_stage3/stage2.py` | Starting-protein questions, retrieval and local graph construction |
| `motif_stage3/next_stage.py` | Trainable modules, graph deletions, optimizer and evaluation |
| `primekg_project/pilots/P22/run_p22.py` | Moving-average teacher, aligned/shuffled targets and auxiliary objective |
| `tools/student_lab.py` | Short demonstrations with separate outputs |

The `.pt` files are serialized model parameters. Load only files from trusted project sources; the companion manifest checks identity but is not a universal safety guarantee for arbitrary checkpoints.

## 6 Develop and optimize a GNN fairly

**The first full comparison is head-only versus partial fine-tuning.** This asks whether adapting graph computations adds value beyond retraining the score calculator. It is more informative than merely comparing a trained neural network to an untrained rule.

For exact historical reproduction, first make a separate copy of the working folder or use a separate Git worktree. The original scientific scripts reuse result filenames. The short student wrapper is safer for initial exercises; it does not replace the full protocol.

With the GNN environment active and working from that separate copy:

```bash
cd motif_stage3
python next_stage.py checks
python next_stage.py prepare --workers 4
python next_stage.py train --arms partial,head_only
python analyze_next.py
```

Preparation constructs all required training/development views and can create several GB of cache. The training command fits each of the two methods for all three prescribed seeds. Inspect `results/` for per-query predictions, training logs, frozen-parameter checks and statistical summaries. `next_protocol.json` describes the original experiment; `reproduction_amendment.json` explains the historical retraining drift. New comparisons must share a freshly reproduced reference.

**For a new experiment**, create a branch and complete `templates/EXPERIMENT_PLAN.md` before running it. Tune only within training-group subdivisions; keep overlapping groups together there too. The existing 134 development pathways have already informed many decisions, so more results on them remain exploratory. Open the 125 reserved pathways only after the team fixes the final protocol.

| Stage | Change only this | Keep matched | Decision |
| --- | --- | --- | --- |
| Reproduce | Nothing scientific | Data, masks, checkpoint, seeds and evaluation | Resolve parity problems before comparing ideas |
| Tune optimization | A small declared learning-rate grid, such as 0.00003, 0.0001 and 0.0003 | Architecture, examples, updates and inner validation | Carry forward a stable setting, not the best lucky seed |
| Test graph adaptation | Which graph layers are trainable | Starting checkpoint, candidates and schedule | Does graph learning add value beyond the head? |
| Test a mechanism | One message-weighting or target change | Information, retrieval and comparable budget | Does the mechanism beat its simplest matched control? |
| Test robustness | A declared missing-evidence process | Deletion severity and candidate policy | Is the gain preserved under missing information? |
| Confirm | Apply the fixed protocol to reserved groups | No further outcome-driven changes | Report the planned comparison with uncertainty |

The historical vote and graph-walk rules can use the full permitted background, while MOTIF scores a smaller graph around the question and its retrieved candidates. Their comparison measures practical performance and does not make their graph views identical. The head-only versus partial comparison isolates adaptation within the same neural input construction.

Report trainable-parameter count, optimizer updates and wall-clock time. Equal epoch counts do not imply equal computation: five separate clue views can cost more than one merged view. Keep retrieval fixed when studying the ranker; study retrieval changes separately. Include hidden targets outside the shortlist in the recall denominator.

For paired comparisons, compute each pathway’s difference between methods after averaging its prescribed clue draws and fitted seeds. Resample whole overlapping-pathway groups, recompute the mean difference and take the 2.5th and 97.5th percentiles from 5,000 bootstrap repeats. This preserves grouping; it does not turn repeated queries into independent patients. A difference interval including zero means the observed data do not establish which method is better at that confidence level. Report that result openly.

Suggested student division: one student owns evidence masks and retrieval; one owns training/architecture and parameter audits; one owns paired analysis and the experiment register. Cross-review one another’s code. Change roles if the team’s interests suggest a better arrangement.

## 7 Let the evidence choose the next innovation

| Completed result | What it tells us | Next useful question |
| --- | --- | --- |
| P18 graph adaptation exceeded head-only training by about 1.53 points | Adapting graph computations contributed on these development questions | Can a specific architectural change improve the same backbone? |
| P19b whole-family deletion exceeded matched biological random deletion by 0.29 points, with an interval crossing zero | The structured deletion policy was not established as superior | Test realistic partial/source-block missingness with appropriate controls |
| P20 adaptive message weighting changed recall by about −0.07 points | That gate did not improve the matched reference | Diagnose what signal a proposed gate would add before enlarging it |
| P21 removing evidence before retrieval reduced attainable coverage | Missing information can prevent answers from reaching the ranker | Separate candidate retrieval from ranking in every ablation |
| P22 aligned latent training changed recall by about −0.03 points versus ranking alone | The tested JEPA-inspired objective did not meet its progression criterion | Inspect whether teacher targets contain useful candidate-specific information |

The next recommended innovation study begins with a **teacher-information diagnostic**, not an automatic increase in model size. On training/inner-validation groups, compare an intact-evidence teacher’s candidate representations with those of the missing-evidence student. Check whether targets differ meaningfully across candidates, whether the difference predicts useful ordering information, and whether auxiliary and ranking gradients align or conflict. Similarity statistics alone do not establish useful target information.

If that diagnostic supports one change, test it against ranking-only training, aligned targets and a shuffled-target control using the same architecture and budget. An improvement over shuffled targets without an improvement over ranking alone is insufficient. Label this as a future experiment; it has not been run as part of this handoff.

JEPA means Joint-Embedding Predictive Architecture: a model predicts another view’s numerical representation rather than reconstructing each raw graph edge. Such an objective is not guaranteed to remove noise or identify causal mechanisms. Graph-JEPA already exists in the literature; any novelty claim must identify our specific extension and its demonstrated benefit.

## 8 Report and collaborate

For each scientific run, retain the question, protocol version, source commit, data/checkpoint hashes, seed, trainable modules, parameter count, training budget, per-query predictions, intervals, seed range and interpretation. Complete `templates/RESULTS_NOTE.md`, and add the experiment to `docs/Experiment_Register.csv` and `.json` with the same identifier. Do not overwrite an old experiment with a more favorable rerun.

Recommended first student deliverable: a one-page explanation of the input and output; the three demo lists; a training log proving that intended weights changed; and one proposed comparison stating exactly what stays fixed. A software exercise may be successful even when a scientific extension has no benefit.

The `runs/`, checkpoints, large caches and upstream checkout are ignored by Git. Commit code, protocols, compact result tables and the interpretation. Put larger checkpoints in a versioned Release asset with checksums. The complete historical collection remains in `archive/`; old reports may describe superseded assumptions, so use the current register to interpret their status.

References and source code:

- MOTIF paper: https://proceedings.mlr.press/v267/huang25a.html
- Official MOTIF implementation: https://github.com/HxyScotthuang/MOTIF
- PrimeKG paper: https://doi.org/10.1038/s41597-023-01960-3
- PrimeKG project and data documentation: https://zitniklab.hms.harvard.edu/projects/PrimeKG/
- Graph-JEPA preprint: https://arxiv.org/abs/2309.16014
- Exact project methods: `motif_stage3/next_protocol.json` and the P21/P22 protocol files

Published architecture claims come from the papers. Numerical project findings come from the saved experiment packages, not the published MOTIF benchmark. This handoff adds teaching/packaging checks, not a new confirmatory scientific experiment.
