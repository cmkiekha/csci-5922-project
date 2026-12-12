# Traceable graph evidence for pathway completion

Given five proteins from a biological pathway, one of which may not belong, this code ranks the 10,843 other eligible proteins of a reduced [PrimeKG](https://github.com/mims-harvard/PrimeKG) knowledge graph (Chandak, Huang and Zitnik, *Scientific Data* 2023) so that the pathway's other recorded members appear in the top 20. Two fixed graph rules (vote and walk) build a list of 256 candidates; [MOTIF](https://github.com/HxyScotthuang/MOTIF), a pretrained knowledge-graph foundation model (Huang et al., ICML 2025) whose last two layers and scoring head are fine-tuned on training pathways, scores each candidate on a local query graph; and a 457-weight scorer combines that score with the two rule scores and with counts of eight kinds of short path from each supplied protein to the candidate, so each prediction can be traced to the database records it rests on. In grouped cross-validation over 746 training pathways, with every membership record of the held-out folds withheld, the system reaches 46.14% Recall@20 with one wrong input and 49.75% with none; the 125 reserved pathways have never been scored. The repository holds the system, the per-query results of the recorded runs, and the record `PC-STRICT-V1` from which every number in the accompanying manuscript is regenerated.

```mermaid
flowchart TD
    G[("data/edges.npz<br/>reduced PrimeKG graph")]
    K[("upstream/ckpts/<br/>MOTIF and ULTRA checkpoints,<br/>cloned by setup.sh")]

    subgraph pkg["pathway_completion/ : pipeline.py and __main__.py run crossfit, extend, evaluate"]
        C["config.py<br/>every protocol setting"]
        D["data.py<br/>overlap groups, splits, folds,<br/>five-protein queries, membership masks"]
        R["retrieval.py<br/>vote and walk rules,<br/>candidate list of about 115 or 256"]
        B["backbone.py<br/>local query graph, MOTIF or ULTRA,<br/>last two layers and head fine-tuned"]
        F["fusion.py<br/>standardized network and rule scores,<br/>score combiner"]
        E["evidence.py<br/>counts of eight path kinds,<br/>457-weight scorer"]
        V["evaluate.py<br/>Recall@20, paired<br/>overlap-group bootstrap"]
    end

    RO[("results/reproduced/<br/>regenerated rows and summaries")]
    RR[("results/recorded/<br/>per-query rows of the recorded runs")]
    S[("results/paper/PC-STRICT-V1/sources/<br/>result files of the added experiments")]
    MT["scripts/make_tables.py"]
    REC[("results/paper/PC-STRICT-V1/<br/>paper_numbers.csv, MANIFEST.json")]
    CK["scripts/check_paper_numbers.py"]

    G --> D
    D --> R
    D --> B
    K --> B
    R --> B
    R --> F
    B --> F
    R --> E
    F --> E
    E -->|retained system| V
    F -->|comparison systems| V
    V --> RO
    RO -->|hit counts compared with| RR
    RR --> MT
    S --> MT
    MT --> REC
    REC --> CK
    RR --> CK
    S --> CK
```

## Setup

**Prerequisites.** Linux x86_64, Python 3.12 or newer with `venv`, a C++ compiler (`g++`) and `git`; about 2 GB of disk with the CPU build of PyTorch. No GPU is needed.

**Install.** `setup.sh` creates `.venv`, installs the pinned packages, compiles `torch-scatter` (a few minutes), clones MOTIF at its pinned commit into `upstream/`, and runs the tests.

```bash
git clone https://github.com/cmkiekha/csci-5922-project.git
cd csci-5922-project
TORCH_INDEX=https://download.pytorch.org/whl/cpu bash setup.sh   # or: bash setup.sh   (default CUDA build of PyTorch)
```

**Configure.** Nothing to set for the reported results. Every protocol setting is in `pathway_completion/config.py`; the MOTIF and ULTRA checkpoints are checked against the SHA-256 hashes stored there. The reduced graph (`data/edges.npz`, 1.1 MB) is included; the full PrimeKG `kg.csv` is not needed. `STRICT = False` in `config.py` replays version 1.0, the software before strict withholding was added.

**Run.**

```bash
. .venv/bin/activate
python -m pytest -q tests                  # software checks
python scripts/make_tables.py .            # rebuild every reported number from the recorded results
git diff --exit-code results/paper         # no output: the record is reproduced exactly
python scripts/check_paper_numbers.py .    # base-system contrasts against each experiment's own file
python -m pathway_completion all           # retrain everything and compare with results/recorded/ (about 85 minutes on two CPU cores)
```
