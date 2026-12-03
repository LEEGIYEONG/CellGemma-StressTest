# Raw-count import and first measured-study milestone

The `import-counts` command converts reviewed single-cell count data into the six-file evaluation bundle. It supports dense NPZ and AnnData H5AD, including sparse matrices. It does not infer experimental metadata from drug names, guess controls, download a dataset, certify a license, or establish decoder compatibility.

## Input preparation

Install `python -m pip install -e ".[data]"` for H5AD. NPZ import uses only core dependencies. Keep source data and mapping tables under ignored `data/`; do not publish cell identifiers or licensed data by default.

Supply raw, nonnegative integer counts. For NPZ, arrays must be named `counts` (cells × genes), `cell_ids`, and `genes`; object arrays/pickle are not supported. For H5AD, choose `X` or an explicit raw count layer with `--layer counts`; gene symbols come from `var_names` or `--gene-column SYMBOL_COLUMN`. Backed reading is used for X, but AnnData may load named layers into memory. No claim of fully out-of-core layer loading is made.

Before import, review QC, source annotations and count provenance. Library sizes are calculated over **all supplied genes**, so a matrix filtered to highly variable genes is not equivalent to whole-transcriptome normalization. Resolve gene identifiers/aliases and duplicate symbols upstream with a documented policy. Integer checks reject many accidentally normalized inputs, but cannot establish that integer-looking values are authentic raw counts.

Create a metadata directory containing the following five files. Every selected cell ID must occur once in `cells.csv` and exist in the input. Source cells absent from this table are excluded and counted in the audit.

### `import.json`

```json
{
  "target_sum": 10000,
  "min_cells_per_profile": 20,
  "split_unit": "compound",
  "counts_provenance": "Source accession, raw count slot, upstream QC and gene mapping decisions",
  "control_matching": "Matched vehicle, experiment/batch, context and collection time; explain any pooling",
  "replicate_definition": "Original experimental replicate identifier, not a random cell partition",
  "manifest": {
    "dataset_id": "REVIEWED_STUDY_VERSION",
    "evidence_kind": "measured",
    "source": "EXACT_SOURCE_URL_OR_ACCESSION",
    "license": "VERIFIED_DATA_LICENSE_AND_TERMS",
    "split_description": "Prespecified compound eligibility and split construction",
    "model_exposure_audit": "Checkpoint overlap evidence and unresolved questions",
    "pathway_resource": "Exact signed signature resource/version, species and identifier mapping"
  }
}
```

These are explanatory placeholders, not a ready-to-run measured-study declaration. Use `evidence_kind: synthetic` for artificial data. Provenance text is a user declaration, not independently verified by software.

### `conditions.csv`

Columns: `condition_id,compound_id,context,dose_um,time_h,split,control_group`.

Each treated condition is one compound/context/dose/time combination. Doses are micromolar, times hours; convert original units explicitly. Both train and test are required. `split_unit=compound` requires disjoint compound IDs; use `condition` only for a deliberately weaker condition-split question. Neither establishes checkpoint novelty. Preserve an original publication's splits where they define the intended evaluation.

### `cells.csv`

Columns: `cell_id,condition_id,role,replicate_id,control_group,context,time_h`.

- Treated cells name their condition; context/time/control group must match its condition row.
- Control cells have **blank** condition_id and role `control`. They are keyed by control_group, replicate_id, context and numeric time_h.
- A treated replicate must have a control with that exact key. Do not rename different experiments to the same replicate ID to bypass matching.
- Encode batch, vehicle and other required matching factors in control_group. The tool cannot discover an omitted confounder.
- Unmatched selected controls, missing treated groups and profiles below the cell minimum cause errors. Filtering must be explicit rather than silently changing the study.

### `compounds.csv` and `pathways.csv`

Use the [standard bundle columns](DATA_CONTRACT.md). Supply reviewed structures and checkpoint exposure evidence. Do not set `unseen` solely because the compound is in the study test split. Signed pathway weights are required inputs; no default biological signature or pathway-activity assertion is invented.

## Run and review

```bash
cellgemma-stresstest import-counts data/study/counts.h5ad --metadata data/study/mapping --layer counts --gene-column gene_symbol --output data/study/bundle
cellgemma-stresstest validate data/study/bundle
```

The command computes `log1p(target_sum * counts / cell_library_size)` for each selected cell, then averages those values within condition/role/replicate. This is **mean cell log-expression**, not log-normalized pooled pseudobulk counts. It does not reproduce the paper's OT matching or micro-pseudobulk algorithm. Check the decoder's expected processing before inference; the default target sum is a software parameter, not a universal assay recommendation.

Shared controls can appear under multiple conditions. Their source cell IDs and the number of control uses are recorded; they are not additional independent biological observations. All source/mapping SHA-256 hashes, selected/excluded cell counts and profile-to-source-cell lineage are embedded in `manifest.json` under `import_provenance`. These data become part of the bundle hash used by inference and evaluation. The output is validated before promotion and existing directories are never overwritten.

Review the generated manifest and condition membership before running the [inference/evaluation commands](../README.md). Current condition means weight replicate profiles equally. Compound bootstrap accounts for compound sampling only; shared batches, donors and correlated experimental errors still require a suitable hierarchical design for stronger claims.

## Candidate-data audit, December 3, 2026

| Candidate | Verified source information | Permitted next use | Unresolved gate |
| --- | --- | --- | --- |
| SciPlex 3 | Named in the official CellGemma training corpus; original accession GSE139944 | Assay integration and overlap-aware descriptive evaluation | Exact checkpoint exposure at compound/condition level; raw count/QC/decoder match |
| Zenodo perturbation-generalization collection, record 14638780 | Lists SciPlex3 A549 94.2 MB gzip (MD5 `6dcf553e0e2026f0945fa2c36e49edca`) and CC BY 4.0 | Candidate processed artifact to inspect before use | This is a derivative collection; normalization, original licensing/attribution, split lineage and metadata need review |
| A new independent chemical screen | No specific eligible study selected | Preferred for a claim of external study generalization | Verified access, rights, structures, matched controls, replication, exposure audit and a compatible decoder |

Sources: [CellGemma model card](https://huggingface.co/google/cellgemma-e4b), [original SciPlex accession](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE139944), [derivative Zenodo record](https://zenodo.org/records/14638780), [AnnData H5AD reading API](https://anndata.readthedocs.io/en/stable/generated/anndata.io.read_h5ad.html).

No candidate file was downloaded or evaluated as a biological benchmark in this import milestone. A small synthetic count fixture verifies the software path; it is not evidence of CellGemma accuracy. The previous official-input BF16 smoke and CPU reconstruction remain computational execution evidence only, documented in [OFFICIAL_GPU_SMOKE.md](OFFICIAL_GPU_SMOKE.md).
