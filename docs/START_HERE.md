# Starting the project as a student

Your first goal is to explain one complete question: which proteins enter the model, which biological links it may use, which answers it considers, and how the result is measured.

## First read the question and explore a result

1. Read the [repository introduction](../README.md) and [research overview](RESEARCH_OVERVIEW.md).
2. Open the local file `primekg-research/docs/PrimeKG_Student_Presentation.html` in a browser. Its early definitions tab explains the terminology.
3. Read the [detailed student guide](../primekg-research/STUDENT_GUIDE.md). Its HTML edition is in the same folder.
4. Open [the saved-results notebook](../primekg-research/docs/PrimeKG_P21_P22_Student_Notebook.ipynb) in VS Code or Jupyter. The saved outputs can be read without fitting a model.

The notebook recalculates summaries from saved results. Running it is different from generating new predictions or fitting new model parameters.

## Run real MOTIF predictions

MOTIF is our published graph-model backbone. The short exercise compares its unchanged pretrained weights with two saved adaptations: training only its final score calculator, and training its last two entity message-passing layers plus that score calculator.

The validated neural environment is Linux x86_64 with Python 3.12. On a Mac, use the presentation/notebook locally and a university Linux machine for the neural exercises unless you independently validate a native installation. Full historical cache preparation needs roughly 12 GB free disk and 10 GB RAM; the short exercise avoids that cache.

Clone the team repository using an account with access, or use your existing clone:

```bash
git clone https://github.com/cmkiekha/csci-5922-project.git
cd csci-5922-project/primekg-research
```

Obtain `PrimeKG_Runtime_Assets.zip` from the shared project collection or a team Release that includes it. Replace the path below with its actual location:

```bash
python3 tools/restore_assets.py /path/to/PrimeKG_Runtime_Assets.zip
cd motif_stage3
python3.12 -m venv .venv
source .venv/bin/activate
bash setup_next.sh
cd ..
python tools/student_lab.py inspect-data
python tools/student_lab.py demo --output runs/my_first_demo
```

Setup needs Internet access for pinned packages and the official upstream MOTIF source. The restoration tool verifies all expected checkpoint contents. The model loader separately verifies the authors' published starting checkpoint. See [data and models](DATA_AND_MODELS.md) for identities and locations.

The demonstration's prespecified pathway is **ROS and RNS production in phagocytes**. In the validated handoff run, the top 20 recovered 13 of 29 hidden members for unchanged MOTIF, 15 for head-only adaptation and 17 for graph-layer adaptation. These are one-example teaching results, not general performance estimates.

Open `runs/my_first_demo/demo.json` to inspect the input proteins and `top20.csv` to inspect the predicted order. Model scores are ranking values, not calibrated probabilities. Pick one recovered member and explain where it appears in each method's list.

## Observe training

With the same environment active and working in `primekg-research`:

```bash
python tools/student_lab.py smoke-train --steps 12 --arm partial --seed 11 --lr 0.0001 --output runs/my_first_training
```

The exercise uses 12 training questions and checks gradients and parameter changes. It does not score development or reserved pathways. Read `training_log.csv` and `training_check.json`. A loss need not decrease at every update because successive questions differ.

For a full comparison, use [the detailed guide's training instructions](../primekg-research/STUDENT_GUIDE.md) in a separate copy or worktree. The original scientific scripts reuse result filenames. The student wrapper instead requires a new output directory.

## Your first contribution

Write a short explanation of one input/output example, record the successful software checks, and propose one comparison using the [experiment-plan template](../primekg-research/templates/EXPERIMENT_PLAN.md). State exactly what will stay fixed and which outcome would make you abandon or revise the idea.

Read [CONTRIBUTING.md](../CONTRIBUTING.md) before scientific runs. The 125 reserved pathways remain closed until the final protocol is fixed.
