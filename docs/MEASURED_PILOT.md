# First measured-response pilot: protocol fixed before inference

Date: December 3, 2026. This pilot measures expression-change prediction on actual SciPlex3 responses. It is not an independent external OOD benchmark, a reproduction of the paper's 32 settings, or evidence of toxicity/clinical benefit.

## Data decisions

- Original measured counts: scPerturb record [7041849](https://zenodo.org/records/7041849), `SrivatsanTrapnell2020_sciplex3.h5ad` (2,456,030,368 bytes; published MD5 `d1f51b9f8de35ca07638132539da9a99`), originating in Srivatsan et al. 2020 / GSE139944. Selected byte ranges are downloaded with exact Content-Range validation and individual SHA-256 hashes; the published full-file MD5 is recorded but is **not verified** without downloading the complete file. The exact selected source row indices define cell lineage.
- The initially downloaded [94.2 MB derivative](https://zenodo.org/records/14638780) passes its published MD5. Its expression is excluded: it retains only 5,839 genes, and its `dose` column is tenfold lower than `dose_value` converted from nM. Only unique, normalized-name-matched SMILES annotations are reused. All concentrations come from original `dose_value` and `dose_unit`.
- HGNC approved protein-coding Ensembl identifiers map original features to symbols, restricted to the released SciPlex decoder's gene vocabulary. Raw counts for duplicated mapped symbols are summed. This produces 18,205 genes; no test response is used for feature selection.
- [HGNC](https://www.genenames.org/about/license/) data and the fixed [WikiPathways20190110 human GMT](https://zenodo.org/records/7720670) are CC0. The scPerturb and derivative records carry CC BY 4.0 terms. Source hashes and attribution are retained in the bundle manifest.

## Prespecified sample and split

Use A549, original `rep1`, 24 hours. Eligible drugs have unique derivative SMILES and at least 30 source cells at both 100 and 10,000 nM (0.1 and 10 micromolar). Sort eligible drug names by SHA-256 of `CellGemma-pilot-v1:` plus the original name, independent of expression or predictions. The first two are study-test, the next eight study-train.

Test: **UNC0379**, **Sirtinol**, each at 0.1 and 10 micromolar (4 conditions).

Train: PD173074, PJ34, PF-3845, FLLL32, MK-0752, Daphnetin, Droxinostat and Disulfiram (16 conditions).

Select the first 30 published source rows in each condition, plus the first 30 vehicle-control rows within A549 rep1. This gives 630 unique cells. Selection is not based on measured response magnitude. Source order is a convenience sample and may encode nuisance structure; it is not claimed to be a randomized biological sample.

## Processing and inference

Within each selected condition and the shared control pool, form three balanced 10-cell microbulks using PCA-space assignment. Sum raw protein-coding counts before depth normalization to **1,063**, then natural log1p, matching the reported SciPlex neighborhood size and depth (technical report Table M.4). The implementation uses up to 50 raw-count PCA coordinates, deterministic initial centers, linear-sum assignment to repeated cluster slots and iterative center updates. This is a documented implementation, not a claim of bitwise agreement with unpublished preprocessing code.

The model receives one mean of the three processed control microbulks per test condition; measured targets retain all three microbulks for condition means. Microbulks are technical aggregates within one biological replicate. No test-target-informed OT pairing is used. Controls are pooled within A549 rep1 across plates; plate effects are not isolated. The supplied population-mean control is a pilot approximation to the paper's per-microbulk inference.

Fit the prior and mean-shift baseline using only the 16 study-train condition means, equally weighted. Do not use the released global-mean values, which may contain the test interventions. The released mean file supplies only the gene vocabulary for alignment.

Pin CellGemma and the SciPlex decoder to `6212145e0131d3744171739ea5232afc6aaa7c76`. Use unquantized BF16 weights on empirically checked CUDA GPUs, eager attention, seed 42, temperature 0.7 and a fixed **2,048 new-token budget** per condition. Save the prompt, raw sequence, actual length, EOS/cap state, duplicate audit and runtime before reconstruction. Official-example-compatible last-assignment decoding is explicit and audited. Capped outputs remain a defined budgeted predictor; they do not establish full EOS-terminated performance.

Profiles are computed in float64 and stored in float32 before inference (maximum observed rounding change 2.32e-7). Standard NPZ uses LZMA compression to deduplicate repeated shared-control rows without further numerical loss. This keeps the private notebook below Kaggle API's 1 MB source limit; the original oversized request was rejected before a run was created. All predictors and measurements use this same stored bundle.

## Outcomes and interpretation

Primary descriptive outcomes: per-condition Pearson correlation and RMSE of predicted versus measured expression changes from the same control population, compared with the study-train-only mean-shift baseline. Aggregate equally by compound. With only two test compounds, bootstrap intervals are exploratory and do not establish population generalization or significance.

Secondary: matched observed/model/baseline WikiPathways membership-score changes and adjacent-dose score differences. Map Entrez IDs through HGNC; retain sets of 10–300 protein-coding members with at least 10 measured members. Uniform positive weights describe average RNA response of a gene set. These scores are **not GSEA enrichment, calibrated PROGENy activity, or proof of pathway activation**. Pathway coverage is reported; no favorable pathway selection follows model results.

Tanimoto/Morgan and Murcko annotations remain separate and refer only to the eight study-train compounds. Exact checkpoint compound/condition exposure is unknown because SciPlex3 is a named training corpus and no matching official holdout manifest has been established. Report weak responses and losses as well as gains. No experimental ceiling, Normalized Recovery, or clinical conclusion is estimated.

## Execution

```bash
python scripts/fetch_sciplex_pilot.py
python scripts/remote_sciplex.py
python scripts/build_sciplex_pilot.py
python scripts/build_measured_pilot_notebook.py --output runs/kaggle-measured-pilot
```

`fetch_sciplex_pilot.py` also retrieves the pathway GMT, HGNC mapping snapshot and small fixed-revision decoder files. The HGNC current endpoint is mutable: preserve the retrieved file and recorded SHA-256 to reproduce this exact mapping. `remote_sciplex.py` requires network access; it saves source metadata and a range audit. `prefetch_pilot_counts.py` can optionally warm only the selected CSR vectors with two independent readers after the plan has been written by the builder. Commands refuse to overwrite an existing bundle or notebook directory. Actual execution results are recorded separately after outputs are inspected.
