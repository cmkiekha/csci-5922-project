# Recovering Missing Biological Knowledge with Graph Neural Networks

**CSCI 5922 research project · PrimeKG · Pathway completion**

> We know only part of a biological process. Can a model use the surrounding network to find the parts we have hidden—and what makes its answers more trustworthy?

A biological pathway is a recorded collection of proteins involved in a process. In this project, we supply a few proteins, hide the pathway's other recorded members, and ask a model to rank possible missing members using a biomedical knowledge graph. **PrimeKG** provides that graph: objects such as proteins and pathways connected by recorded biological relationships.

Our goal is to develop and evaluate **graph neural networks (GNNs)**—models that learn how information should pass along those connections. The medical motivation is better prioritization of biological hypotheses. The current experiments measure recovery of recorded pathway memberships; they do not establish clinical efficacy or causal disease mechanisms.

## Start here

| I want to… | Open this |
| --- | --- |
| Understand the question and the plan | [Research overview](../docs/RESEARCH_OVERVIEW.md) |
| Join the project as a student | [Student starting page](../docs/START_HERE.md) and [detailed student guide](../primekg-research/STUDENT_GUIDE.md) |
| See the presentation | [Student presentation](../primekg-research/docs/PrimeKG_Student_Presentation.html)—download or open the local HTML file to use its tabs |
| Review the experiments and conclusions | [Experiment index](../docs/EXPERIMENTS.md) and [central experiment register](../primekg-research/docs/Experiment_Register.csv) |
| Run a model or a training exercise | [First runnable exercises](../docs/START_HERE.md#run-real-motif-predictions) |
| Find a file or decide where to save one | [Folder and file map](../docs/FOLDER_MAP.md) |
| Get data and saved model weights | [Data and model files](../docs/DATA_AND_MODELS.md) |
| Make a contribution | [Team workflow](../CONTRIBUTING.md) |

GitHub renders Markdown (`.md`) and notebooks. Our interactive HTML presentations are designed to open locally in a browser; the ordinary GitHub file page displays their source.

## What we are testing

1. **Can learning improve the ordering of possible answers?** Compare trained graph models with strong rules and with a model whose graph computations remain frozen.
2. **Which information makes the model useful?** Separate the selection of candidates from their ranking, and remove specified evidence while keeping the comparison fair.
3. **Can a specific innovation improve the model?** Test message weighting and training objectives against matched controls, then use the results to choose the next experiment.

**MOTIF** stands for *MOTif-Induced Framework for Knowledge Graph Foundation Models*. It is a published architecture that represents relationships using recurring graph patterns. We use it as a reference backbone and adapt parts of it for the pathway task. MOTIF is the model we build on and compare against; the research question is broader than one model.

```mermaid
flowchart TD
    A["Starting proteins and permitted graph evidence"] --> B["Select candidate proteins"]
    B --> C["Rank using fixed graph rules"]
    B --> D["Rank using learned graph computations"]
    C --> E["Compare recovery of the same hidden members"]
    D --> E
```

The neural ranker cannot recover a hidden member that never enters its candidate list. For that reason, retrieval and ranking changes are tested separately. The historical fixed rules use the full permitted background, while MOTIF scores a smaller question-specific graph; their practical comparison does not make those graph views identical.

## Data and fair testing

The included reduced PrimeKG input contains **42,646 protein–pathway memberships, 321,075 undirected protein-interaction pairs and 69,530 protein–molecular-function pairs**. The candidate universe contains **10,849 proteins** with a recorded pathway membership somewhere in the reduced data.

We study 1,005 pathways with 10–100 recorded members:

| Split | Pathways | Purpose |
| --- | ---: | --- |
| Training | 746 | Fit the models |
| Development | 134 | Compare and diagnose exploratory variants |
| Reserved | 125 | Final confirmation after the protocol is fixed; **not yet scored** |

Pathways with strongly overlapping membership stay in the same split. For each training question, its entire overlap group's membership records are removed before candidate retrieval and graph computation. See the [research overview](../docs/RESEARCH_OVERVIEW.md) for an example of the shortcut this prevents.

The primary measurement is **Recall@20**: the fraction of hidden recorded members found among the first 20 predictions. It is not prediction accuracy. Members outside the shortlist still count as misses. We report absolute recall, recovered-member counts, paired differences, uncertainty intervals and variation across training seeds.

## What the experiments have established so far

All findings below are exploratory development results. Differences are in **percentage points** of mean pathway Recall@20. The paired 95% bootstrap intervals resample whole pathway-overlap groups after averaging prescribed seeds and clue draws; they are not adjusted for the full history of comparisons.

| Experiment | Main comparison | Difference and 95% interval | Interpretation |
| --- | --- | --- | --- |
| P18 | Adapt graph layers and scoring head vs scoring head alone | **+1.53** [+0.76, +2.32] | Adapting graph computations helped on the hard-input condition |
| P19b | Whole-family deletion training vs count-matched biological random deletion | **+0.29** [−0.50, +1.11] | The structured deletion policy was not established as superior |
| P20 | Adaptive message gate vs the same ungated model | **−0.07** [−0.20, +0.05] | This added component did not improve the primary hard-input result |
| P21 | Family-deletion training vs ordinary training, with retrieval rebuilt after evidence removal | **+0.87** [+0.10, +1.85] | Some benefit persisted when missing information also affected retrieval |
| P22 | Aligned latent-target training vs ranking-only training | **−0.03** [−0.12, +0.05] | The tested JEPA-inspired objective did not meet its progression criterion |

An interval containing zero means this comparison does not establish which method is better at that confidence level. These experiments use different conditions; their differences should not be added together or plotted as one cumulative improvement.

P21's family-deletion method also differed from its biological-random-deletion control by only +0.36 points [−0.21, +1.03]. See [experiment details and source tables](../docs/EXPERIMENTS.md) before drawing conclusions about the deletion policy itself.

## Try the model

Start with the [student instructions](../docs/START_HERE.md), which separate viewing saved results, running predictions and fitting a model. The tested neural environment is **Linux x86_64, Python 3.12, PyTorch 2.8.0 CPU**. Native macOS neural installation has not been validated; the HTML and saved-results notebook can be explored on a Mac.

After restoring the companion checkpoint asset and activating the prepared GNN environment, run from `primekg-research`:

```bash
python tools/student_lab.py inspect-data
python tools/student_lab.py demo --output runs/my_first_demo
python tools/student_lab.py smoke-train --steps 12 --output runs/my_first_training
```

The prediction demo uses one prespecified development example. The 12-update exercise checks that intended weights change and frozen weights remain unchanged. Neither exercise is a new confirmatory scientific study, and neither scores reserved pathways.

## Repository organization

| Location | Role |
| --- | --- |
| `README.md` | Project introduction and navigation |
| `docs/` | Short explanations, experiment index and file-management guidance |
| `primekg-research/docs/` | Detailed reports, presentation, proposal, notebooks and central experiment register |
| `primekg-research/motif_stage3/` | Audited model code and P18–P20 experiments, including P19b |
| `primekg-research/primekg_project/pilots/` | P21 and P22 implementations, protocols and saved results |
| `primekg-research/tools/` | Student exercises, checkpoint restoration and Git file-size check |
| `primekg-research/templates/` | Experiment-plan and results-note templates |
| `primekg-research/validation/` | Executed handoff checks; distinct from scientific evaluation |

Keep existing experiment paths intact. Large archives, full raw data, model binaries and generated caches belong in the supplied project collection or suitable Release assets; they are not needed in ordinary Git history. No new license is assigned by this repository organization; retain the source acknowledgements and applicable terms.

## Next scientific step

Before expanding the latent model, test whether its teacher provides useful information that distinguishes candidate proteins. A teacher is a second network producing numerical targets for the learner. If that diagnostic supports a specific change, compare it with ranking-only training and shuffled-target controls under the same evidence, retrieval and training budget. This diagnostic is planned, not a completed result.

## References

- Huang et al. **How Expressive are Knowledge Graph Foundation Models?** ICML 2025. [Paper](https://proceedings.mlr.press/v267/huang25a.html) · [MOTIF implementation](https://github.com/HxyScotthuang/MOTIF)
- Chandak, Huang and Zitnik. **Building a knowledge graph to enable precision medicine.** Scientific Data, 2023. [Paper](https://doi.org/10.1038/s41597-023-01960-3) · [PrimeKG data documentation](https://zitniklab.hms.harvard.edu/projects/PrimeKG/)
- Skenderi et al. **Graph-level Representation Learning with Joint-Embedding Predictive Architectures.** [Graph-JEPA paper](https://arxiv.org/abs/2309.16014)

Graph-JEPA already exists in the literature. Our P22 experiment is a JEPA-inspired extension to this pathway model, not an exact reproduction of Graph-JEPA or a claim to have invented latent prediction on graphs.
