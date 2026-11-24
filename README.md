# Learning missing biological knowledge with PrimeKG

**New readers: [start with the plain-language research guide](primekg-research/START_HERE_FOR_PEOPLE.md).**

The current project asks whether graph learning can recover hidden members of a
biological pathway from a few supplied proteins and trace the records supporting
its predictions. The guide explains the important experiments through P31, their
limitations, and the next architectural question. It also contains a complete
presentation script and a link to the visual slides. P31 keeps the 256-candidate
rule list with the original scorer. The P32 graph-retrieval experiment is proposed.

- [Research folder and technical resources](primekg-research/README.md)
- [Detailed findings through P31](https://github.com/cmkiekha/csci-5922-project/blob/b7cf87fd588fc51556efc0a29afcd68d1e7acc88/primekg-research/CURRENT_FINDINGS.md)
- [Plain-language overview, experiment guide and speaking script](primekg-research/START_HERE_FOR_PEOPLE.md)

## Earlier proposal retained for context

The EvidenceDrop drug-ranking proposal below describes an earlier task. Its
objectives and performance measures should not be confused with the current
pathway-completion experiments. Original content is retained for provenance.

### EvidenceDrop proposal — historical

> **Where the current work is (22 November 2026).** This README is the original course proposal.
> The pathway-completion project that grew out of it lives in three folders:
> [`primekg-pathway-completion/`](primekg-pathway-completion/) is the current, runnable package (start with its README);
> [`alsayed_original/`](alsayed_original/) is version 1.0 of that package exactly as the mentor wrote it;
> [`primekg-research/`](primekg-research/) holds every experiment's plan, code, results and notes, the
> [current findings](primekg-research/CURRENT_FINDINGS.md) and the experiment register.

### Drug ranking when disease biology is incomplete

**Question:** Can a relational GNN recover known drug indications for unseen diseases when protein associations or phenotype annotations are missing?

Train a small GNN on PrimeKG to rank drugs for a disease. During training, occasionally hide an entire family of disease edges. Compare this with ordinary training and random edge dropout. The final demo shows a disease's top ten drugs and how their ranks change when one kind of evidence disappears.

**Contribution:** a controlled study of structured missingness in biomedical graph learning. [TxGNN](https://doi.org/10.1038/s41591-024-03233-x) already studies drug prediction for diseases without treatment labels; this project tests a narrower hypothesis: **dropping whole evidence families during training improves robustness more than removing the same number of random edges.**

## Data and task

Use the deposited [PrimeKG `kg.csv`](https://dataverse.harvard.edu/api/access/datafile/6180620), linked by the [official repository](https://github.com/mims-harvard/PrimeKG). Record the download URL, date, SHA-256, and observed relation counts. Use this fixed snapshot throughout; rebuilding the source databases is outside scope.

Keep four node types: `drug`, `disease`, `gene/protein`, and `effect/phenotype`. Build a reduced message-passing graph:

| Relations | Role |
| --- | --- |
| `drug_protein` | Drug–protein context; preserve target/enzyme/carrier/transporter distinctions in `display_relation` |
| `protein_protein`, `phenotype_protein` | Biological context connecting the two evidence families |
| `disease_protein` | Protein evidence for a disease |
| `disease_phenotype_positive`, `disease_phenotype_negative` | Phenotype evidence; keep presence and absence as different relations |

Use `indication` pairs only as prediction labels. Exclude **all drug–disease relations** from message passing, including training indications, contraindications, and off-label use. Do not use clinical text, which may explicitly name treatments.

The candidate set is every drug with at least one retained drug–protein edge. Eligible diseases have at least one indication within that candidate set and one retained biological edge. Report the fraction of original indication pairs and diseases covered by these rules. Missing indications are **unlabeled**, not evidence of treatment failure.

## Split and leakage controls

1. Canonicalize entities using typed identifiers. Collapse duplicate and reverse copies of each fact before splitting; preserve relation qualifiers. Add bidirectional message edges exactly once, using separate directional relation IDs for different endpoint types.
2. Split eligible disease IDs 70/15/15 into train/validation/test with a fixed seed, stratified by biological-degree bins. All indication labels for a disease stay in one split.
3. Remove validation and test disease nodes **and every incident edge** from the training graph. Other diseases may remain as unlabeled context. Learn no disease-specific ID embeddings.
4. At validation or test time, attach only that split's disease nodes and permitted biological edges to the training graph. Freeze the model. Apply missingness before computing any embeddings; never reuse embeddings computed from the unmasked evaluation graph.

This is induction over disease nodes with a shared drug/protein/phenotype vocabulary. Related diseases can still occur across splits, so it does not establish generalization to entirely unseen disease families. The experiment measures retrospective indication recovery, not prospective drug efficacy.

## Model and objective

Use a two-layer **R-GCN**, 64-dimensional hidden states, relation-wise mean aggregation, and ReLU between layers. Drugs, proteins, and phenotypes receive trainable entity embeddings plus type embeddings. Every disease starts from the same learned disease-type vector; its biological neighborhood supplies its identity. Train the encoder and decoder jointly from scratch.

For masked graph $G_m$, compute $z_v=f_\theta(G_m)_v$ and score drug $a$ for disease $d$ with a DistMult decoder:

$$
s_\theta(a,d;G_m)=z_a^\top\operatorname{diag}(w)z_d.
$$

The important change is the graph mask. At each training epoch, independently for each disease with retained evidence, with probability $p$ choose one nonempty evidence family uniformly and delete **all** its edges:

$$
G_m = G_{\mathrm{train}}\setminus\bigcup_{d:m_d\ne\varnothing} E_{d,m_d},
\qquad m_d\in\{\varnothing,\mathrm{protein},\mathrm{phenotype}\}.
$$

The phenotype family contains both presence and absence relations. Delete reverse message edges together with their canonical facts. This masks evidence, not labels, and can leave a disease isolated.

Optimize the disease-balanced pairwise logistic loss:

$$
\mathcal L(\theta)=
\mathbb E_{m,\,d,\,a^+,\,a^-}
\left[\log\left(1+\exp\left(s_\theta(a^-,d;G_m)-s_\theta(a^+,d;G_m)\right)\right)\right].
$$

Here $d$ is sampled uniformly over training diseases, $a^+$ uniformly over its indications, and $a^-$ uniformly from candidates with no recorded drug–disease relation for that training disease. Use five unlabeled comparisons per positive. Weight each disease equally rather than letting diseases with many indications dominate. The sampled objective is a ranking surrogate; scores are not calibrated treatment probabilities.

Start with AdamW, learning rate $10^{-3}$, weight decay $10^{-4}$, and at most 300 full-batch epochs. Validate every ten epochs; stop after three checks without improvement. Tune only $p\in\{0.25,0.5\}$. Target one 16–24 GB GPU and 32 GB host RAM. Profile the reduced graph first; if full-batch training does not fit, use two-hop neighbor sampling after masking, identically for all GNN variants.

## Experiments

| Method | Purpose |
| --- | --- |
| Drug popularity | Rank by training indication count; detects popularity-driven results |
| Neighbor transfer | Find 20 training diseases with highest Jaccard overlap of relation-tagged protein/phenotype neighbors; sum similarity-weighted indication labels |
| R-GCN | Same encoder and loss, no evidence dropout |
| R-GCN + random dropout | For each disease, remove the same number of edges as the family mask, sampled uniformly across its disease–protein and disease–phenotype edges |
| **EvidenceDrop** | Remove a complete evidence family |

All methods use identical splits, candidate drugs, and evaluation graphs. Pair the two dropout variants' removal counts, optimizer budgets, and hyperparameter budgets. Use three training seeds for the selected configurations; report runtime as well as accuracy.

**Stress test.** Separately remove 0%, 25%, 50%, 75%, and 100% of held-out diseases' protein edges or phenotype edges. Keep training-disease context unchanged. Use three fixed, nested random masks shared across methods. For each family, evaluate only diseases that originally had that family, keeping this cohort fixed across severities. Retain diseases that become isolated and report their results separately.

**Metrics.** Rank the entire candidate set, not a small sampled-negative set. Primary metric: macro Recall@10, the mean over diseases of the fraction of their known indications retrieved in the top ten. Also report macro nDCG@10 and performance by original biological degree. Give both robustness curves with cohort sizes, mean ± standard deviation across training seeds, and paired bootstrap intervals over diseases for method differences.

Select checkpoints and $p$ using validation Recall@10 averaged equally across the two family cohorts and five severities. Lock these choices before test evaluation. Report clean performance alongside robustness: a model that ignores biology and always predicts popular drugs may be stable but inaccurate. Synthetic deletion tests sensitivity to missing graph evidence; it does not reproduce all real-world annotation bias.

**A successful result:** EvidenceDrop improves corrupted-graph retrieval over both GNN controls with a small clean-performance cost. A null result is still useful if the controls show when structured dropout fails. Do not claim efficacy or causal mechanisms from rankings or edge-removal effects.

## Workflow and implementation

```mermaid
flowchart TD
    A[Pin data and audit relations] --> B[Freeze disease splits and candidate set]
    B --> C[Build training graph]
    C --> D[Ordinary R-GCN]
    C --> E[Matched random dropout]
    C --> F[Evidence-family dropout]
    D --> G[Select on validation]
    E --> G
    F --> G
    G --> H[Locked test and missingness curves]
    B --> I[Popularity and neighbor transfer]
    I --> H
    H --> J[Report and disease demo]
```

Uses Python, PyTorch, and PyTorch Geometric. One configuration file and four small modules:

| Planned file | Responsibility |
| --- | --- |
| `src/data.py` | Canonical facts, splits, graph construction, and masks |
| `src/model.py` | R-GCN encoder and indication decoder |
| `src/train.py` | Loss, baselines, checkpoints, and seed control |
| `src/evaluate.py` | Full-candidate ranking, corruption tests, and metric exports |
| `configs/default.yaml` | Data hash, split seed, model settings, and mask settings |
| `notebooks/demo.ipynb` | One disease's top ten drugs and rank changes under evidence removal |

The files above are the implementation plan; this README is the project specification. Save split IDs, mask seeds, configuration, and metrics with each run. Keep raw data and checkpoints out of Git. Test the scientifically consequential invariants: reverse-edge removal, disjoint diseases, absent treatment edges, and correct ranking on a tiny known example. No service, graph database, or web application is needed.

## References

- Chandak et al. (2023). [Building a knowledge graph to enable precision medicine](https://doi.org/10.1038/s41597-023-01960-3). Dataset and relation semantics.
- Schlichtkrull et al. (2018). [Modeling Relational Data with Graph Convolutional Networks](https://arxiv.org/abs/1703.06103). Encoder and link-prediction formulation.
- Rong et al. (2020). [DropEdge](https://arxiv.org/abs/1907.10903). Random edge-removal precedent; the matched control here is an adaptation.
- Huang et al. (2024). [A foundation model for clinician-centered drug repurposing](https://doi.org/10.1038/s41591-024-03233-x). Relevant prior work; this reduced-graph protocol is not directly comparable with its published scores.

