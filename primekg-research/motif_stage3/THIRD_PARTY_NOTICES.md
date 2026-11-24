# Source acknowledgements

The model backbone and published starting checkpoint are from Huang and colleagues' MOTIF repository, https://github.com/HxyScotthuang/MOTIF, pinned to commit 30b2ff3c64892a14f1715b3e929855fc1abd2c81. The setup script retrieves that dependency; its original license and notices remain in the downloaded repository. The new experimental gates and deletion policies are separate extensions, not claims about code released by the MOTIF authors.

The reduced graph arrays derive from PrimeKG by Payal Chandak, Kexin Huang and Marinka Zitnik, described in Building a knowledge graph to enable precision medicine, Scientific Data 10, 67 (2023), https://doi.org/10.1038/s41597-023-01960-3. Original data and source documentation are linked at https://zitniklab.hms.harvard.edu/projects/PrimeKG/. Retain the original dataset and constituent-source terms when reusing or redistributing the data.

This package carries forward the graph extraction, pathway split and audited implementation from the preceding P15–P17 project package. It does not contain synthetic performance data. The P18–P20 results, the explicitly identified P19b follow-up, and their audit records were generated in this stage. See references.json for methodological sources and results/environment.json for the exact code and input identities.
