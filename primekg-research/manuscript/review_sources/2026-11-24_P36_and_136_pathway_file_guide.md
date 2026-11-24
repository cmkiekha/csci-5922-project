# Files for the 136-pathway run and P36

Recovered and checked November 24, 2026. This packet preserves the original research files and adds this index and a recovery-check record. No model was retrained during recovery.

## Which studies these are

| Requested material | Identified study | Population and status |
|---|---|---|
| “136-pathway run” | P41 direct individual-protein ranking follow-up, evaluated on P40's outer fold 3 | Completed exploratory ranking study: 136 pathways, 87 overlap groups, three seeds; 544 queries each for one-substitute and five-genuine conditions |
| “P36 files” | Proposed intermediate-protein / expanded-graph experiment and completed feasibility diagnostic | Diagnostic on the P35 reconstructed reference: 132 pathways, 88 overlap groups, 528 hard queries, three seeds; the recovered notebook does not report fitting the proposed bridge GNN |

These are separate studies. The 136 pathways are not P36's population, and are not the 125 reserved confirmation pathways.

## 136-pathway run: where to start

Open `136_pathway_run/RESULTS.md`, followed by `PROTOCOL.md`.

| File or folder | Contents |
|---|---|
| `PROTOCOL.md` | Original plan for the direct-ranking follow-up |
| `transfer.py` | Pretraining, ranking fine-tuning, evaluation and analysis implementation |
| `verify.py` | Original model/membership replay checker; requires the P40 dependency package |
| `results/summary.csv` | Absolute recall by method and input condition |
| `results/contrasts.csv` | Paired differences and group-bootstrap intervals |
| `results/query_scores.csv.gz` | 32,640 query–method–seed records, including comparator hits and denominators |
| `results/pathway_scores.csv.gz`, `by_seed.csv` | Pathway-level and seed-level summaries |
| `results/rank_keys.csv.gz`, `ranks.npz` | Row identities and complete 256-candidate rankings for all 8,160 newly scored lists |
| `results/*_warm.pt`, `*_final.pt` | Six pretraining and six final-ranking checkpoints: true/shuffled fixed targets, seeds 11, 17, 31 |
| `results/train_transform.npz` | Training-derived target transformation and donor assignments |
| `dependency_extracts/protein_index.csv.gz` | Original P40 candidate-index mapping for interpreting the saved rankings |
| `SHA256SUMS` | Original archive's checksum list, retained unchanged |

The main result with one substituted input was **44.88%** recall for fixed-target pretraining versus **46.16%** for the established static ranker and **45.48%** for moving-target pretraining. Fixed minus established was **−1.28 percentage points [−2.02, −0.60]**. The paired figures come from the saved tables. This was a completed exploratory follow-up, not confirmation on reserved pathways.

### Correction to the original dependency link

The original `136_pathway_run/README.md` labels a link “P40 repository archive” but that link points to **P41_Repository_Package.zip**. That is the earlier hidden-set recognition package, not the cached P40 ranking experiment required by `transfer.py`.

Use **P40_Repository_Package.zip** (about 312 MB), which extracts to a `P40/` directory containing the required `code/pilots/P40/`, original candidate caches, comparator rankings, data, and models. Its file was located and its contents inspected during this recovery. It is supplied as a separate download to keep this review packet small:

[P40_Repository_Package.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-92da43997dd881919a2df630efb56674_8add34c022108191ab83cfa7ec3dbc15&account_id=personal)

That link uses the owner's existing access. For a colleague to rerun the experiment, download the archive and transfer the actual file through your shared research storage. The compact packet alone is enough to review the protocol, implementation, result tables, and new checkpoints. It is not the complete dependency environment for refitting or model replay.

With the correct dependency and compatible project environment, the original commands are:

```bash
python transfer.py ../P40 fresh_results all
python verify.py ../P40 fresh_results
```

The first command deliberately refits models. It is not needed merely to inspect the reported study. Consult the original README for saved-checkpoint evaluation stages.

## P36: where to start

Open `P36/P36_Plan_and_Feasibility.md` or the original notebook.

| File | Contents and provenance |
|---|---|
| `P36_Bridge_Experiment_and_Feasibility_Check.ipynb` | Original notebook, unchanged: proposed arms, rationale, diagnostic code, saved output |
| `P36_Plan_and_Feasibility.md` | Notebook narrative exported for easy reading; not a new preregistration |
| `P36_Feasibility_Check.py` | Original code cell exported as a script, with a short recovery header |
| `P36_Saved_Feasibility_Output.txt` | Original saved console output; not a newly executed result |

P36 proposed adding up to 16 intermediate proteins that can carry graph messages but cannot become answers. The 256 candidate identities and top-20 output budget would stay fixed. Its completed diagnostic asked how many previously unsupported candidates gained connections through those intermediate proteins.

The notebook reports a median of **51 newly supported candidates** and a **+3.65-point ideal targeted gain**. The latter assumes perfect knowledge of which newly supported missed proteins are recorded members and promotes them perfectly. **It is an opportunity calculation, not achieved performance of a trained GNN.** The proposed expanded-graph, rewired, and simple-scorer comparisons remain prospective in this recovered document.

The diagnostic requires the reduced graph and original P35 reconstructed query caches, `half0.pt` and `half1.pt`. The notebook hard-codes `primekg-pathway-completion/cache/p35_fold0_v1`. Those caches and separate row-level P36 diagnostic outputs were not included in the recovered notebook. The P35 reference provenance and saved parameter files were supplied in the separate P37 documentation package; they do not by themselves substitute for the query caches. No P36 trained bridge-model weights are contained in this packet.

## Checks performed during file recovery

- All 26 files listed in the original direct-ranking archive's checksum manifest matched.
- The individual-ranking tables contain exactly 136 pathways and 87 groups.
- All 32 absolute summary values and all 28 paired recall contrasts were recomputed from stored query-level values.
- The 8,160 new ranking arrays each contain 256 unique candidate IDs.
- P36's extracted script was syntax-checked. Its graph calculation was not rerun.
- No neural forward pass, model fitting, or independent biological-membership reconstruction was run here. The original report's stronger model-replay checks remain attributed to that report.

See `RECOVERY_CHECK.json` and the packet-level `SHA256.json`. Original study files were retained; new recovery notes and exports are clearly labeled.
