# Study bundle contract (v1)

This format accepts already preprocessed, nonnegative log1p library-normalized expression. It does not normalize raw counts, map aliases, or implement micro-pseudobulk construction. Those operations and study/batch matching must be performed and documented upstream. The evaluator compares **condition means**, not paired-cell counterfactuals or distributional fidelity.

Create a directory with these six files. `cellgemma-stresstest demo` generates a complete small example; every value in that example is synthetic.

## manifest.json

Required keys:

```json
{
  "schema_version": 1,
  "dataset_id": "study-accession-and-version",
  "evidence_kind": "measured",
  "source": "Accession, URL, release and retrieval date",
  "license": "Dataset license or redistribution conditions",
  "expression_space": "log1p_library_normalized",
  "preprocessing": "Gene mapping; count aggregation; target library depth; log base; batch matching",
  "split_description": "Exact train/test rules and intended generalization claim",
  "model_exposure_audit": "Evidence and limitations of checkpoint-training overlap checks",
  "pathway_resource": "Resource name, version, source, weight definition and applicable license"
}
```

`evidence_kind` is `synthetic` or `measured`. Descriptions are mandatory, but the software cannot independently certify their accuracy. Gene symbols must already be uppercase and aligned. A `measured` bundle is not automatically external or checkpoint-unseen.

## compounds.csv

Columns: `compound_id,name,smiles,training_exposure,exposure_evidence`.

`training_exposure` means exposure in the **CellGemma checkpoint training data**, not this study's train partition. It is `seen`, `unseen`, or `unknown`. Known claims require a nonempty evidence note. Use stable canonical compound identities upstream, resolving salts and aliases as appropriate; this tool does not claim identity resolution or deduplication from SMILES alone.

## conditions.csv

Columns: `condition_id,compound_id,context,dose_um,time_h,split`.

- `split` is `train` or `test`. Both must occur.
- Doses are strictly positive micromolar; time is strictly positive hours.
- Each condition is a unique compound/context/dose/time combination. Combine replicate profiles under that condition. Do not split a single biological condition across train and test.
- The first version expects a single compatible assay and processing scale per bundle. Keep incompatible studies separate.

## profiles.csv

Columns: `sample_id,condition_id,role,replicate_id`.

`role` is `control` or `treated`; every condition needs both. A profile may be a processed cell or micro-pseudobulk. `replicate_id` records the supplied grouping but is not assumed to represent an independent biological experiment. v0.1 does not estimate donor/study random effects. Match controls by biological and technical design upstream. Profile identifiers are unique even if an upstream control pool is shared; disclose reused controls.

## expression.npz

Use NumPy's pickle-free Unicode and numeric arrays:

```python
np.savez_compressed(
    "expression.npz",
    genes=np.asarray(gene_symbols, dtype=str),
    sample_ids=np.asarray(sample_ids, dtype=str),
    expression=np.asarray(processed_expression, dtype=float),
)
```

`expression.shape == (n_profiles, n_genes)`. IDs must exactly match `profiles.csv`. Gene and sample IDs must be unique, with at least three genes. Values must be finite and nonnegative. Object/pickled arrays are not supported.

## pathways.csv

Columns: `pathway,gene,weight`. Each pathway/gene pair is unique; signed weights are finite and nonzero. Every pathway must map at least one gene. Coverage is reported, not hidden. Fix the resource and coverage rules before interpreting results.

The current scorer calculates:

```text
score(pathway, delta) = sum(weight[g] * delta[g]) / sum(abs(mapped_weight[g]))
```

Exactly the same scoring transformation is applied to observed, model, and baseline deltas. This is a simple signed weighted signature response. It is **not GSEA**, not a significance test, and not a claim of calibrated PROGENy activity. If using a PROGENy weight resource, document this scoring difference explicitly. Missing genes cause renormalization on mapped weights; inspect `coverage.csv`.

## Prediction interchange

`predictions.npz` contains `genes`, `sample_ids`, `expression`. Genes and their order must exactly match the bundle. Each **test control sample** must have exactly one predicted post-treatment expression vector; no extra samples are accepted. Separate stochastic repetitions into separate prediction files and evaluate/report their variability separately. Treated test profiles are never inputs to prediction.

The sidecar is `<stem>.metadata.json`. Required fields:

- `model_id`, `model_revision`, `decoder_id`, `decoder_revision`.
- `assay_compatibility`: justification that the decoder/normalization/context match.
- `prediction_origin`: `cellgemma`, `imported`, or `synthetic`.
- `prior_sha256`: `array_digest(fit_mean_shift(bundle))`.
- `input_hashes`: `bundle_hashes(bundle)`.

Import helpers are available from `cellgemma_stresstest.data`. Metadata is a declared provenance record, not proof that an external model producer used the stated prior. The built-in inference command writes it automatically. Do not fill it with inaccurate values simply to pass validation.

## Baseline and metrics

Each train condition contributes `mean(treated)-mean(control)` equally to a single global mean shift. Per-control baseline expression is `max(0, control+mean_shift)`; the final baseline is its condition mean. The model and baseline share this prior in the built-in inference route. This is a study-specific global-prior protocol, not replication of the paper's full split-dependent baseline selection.

Evaluation deltas subtract the same condition-specific untreated mean from observed, model and baseline expressions. Pearson correlation across genes is undefined for constant vectors and is retained as missing, not set to zero. RMSE is always reported. Across pathway scores, Spearman correlation requires at least three nonconstant values. Direction match excludes observed pathway scores at or below a declared numerical threshold; that threshold is not biological significance.

Aggregate comparisons use paired complete conditions, average equally within each compound, then average equally across compounds. A percentile paired bootstrap resamples compounds. CIs are descriptive, with no multiple-testing claim or donor/study generalization. A single compound receives no interval. Low/high response strata use train-derived tertiles but classify test conditions by **observed** response strength: this is retrospective description, not prospective failure detection.

Adjacent-dose comparisons are restricted to the same compound/context/time, and compare changes in measured and predicted pathway scores. They do not enforce monotonicity, establish synergy, or measure toxicity. No replicate ceiling, Normalized Recovery, whole-transcriptome GSEA, DEG significance, or distributional benchmark is implemented in v0.1.
