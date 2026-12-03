# Data and attribution

This is a small transformed subset of public **cell-line** data, not private study or patient data.

- scPerturb harmonized source: Peidli, Stefan; Green, Tessa D.; Shen, Ciyue; Gross, Torsten; and colleagues. *scPerturb Single-Cell Perturbation Data: RNA and protein h5ad files*, https://doi.org/10.5281/zenodo.7041849. Source file `SrivatsanTrapnell2020_sciplex3.h5ad`; **CC BY 4.0**, https://creativecommons.org/licenses/by/4.0/ . Original study: Srivatsan and colleagues, 2020, GEO **GSE139944**, https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE139944 .
- Chemical SMILES annotations only: Wei, Zhiting, *Perturbation generalization H5ad datasets*, https://doi.org/10.5281/zenodo.14638780, **CC BY 4.0**. Its expression and rescaled `dose` column are not used.
- Gene identifiers: HGNC complete approved protein-coding mapping snapshot, https://www.genenames.org/download/statistics-and-files/ , **CC0**, https://www.genenames.org/about/license/ .
- Pathway membership: WikiPathways, *GMT file for Homo sapiens pathways*, version20190110, https://doi.org/10.5281/zenodo.7720670 , **CC0**.
- Model and SciPlex decoder: Google DeepMind, https://huggingface.co/google/cellgemma-e4b , revision6212145e0131d3744171739ea5232afc6aaa7c76. Model/decoder weights are downloaded separately under their upstream terms and are not included here.

Changes to source data: A549/rep1/24h selection; fixed compound split and source-row convenience sample; HGNC/decoder-vocabulary alignment; sum duplicate mapped features; balanced k10 microbulking; depth1063 and natural log1p normalization; float32 storage; shared population-mean control profiles; selected WikiPathways membership weights. Complete source selection and hashes are inside study-bundle.zip/manifest.json.

The processed data retain the applicable upstream data terms and attribution. The repository's Apache2.0 software license does not replace third-party data licenses. Predictions and reports are computational research outputs; they establish no toxicity, mechanism or clinical conclusion.
