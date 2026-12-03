# Rep2 and plate-control robustness protocol

This follow-up is fixed after the first two-compound pilot and before inspecting its new response matrices or new CellGemma generations. It is a robustness study motivated by that pilot's control/sample limitations, not a confirmatory test of a preregistered biological discovery.

## Frozen information

Retain the original eight train compounds, 16 train conditions, their expression profiles and train-only mean-shift prior **bitwise**. Retain the two test compounds (UNC0379, Sirtinol), both doses (0.1 and 10 uM), the 18,205-gene order, pathway resource, checkpoint/decoder revision, seed42, temperature0.7, eager attention and 2,048-token cap. The train prior SHA-256 must remain `65ac4b4e8ff85ac0f1b4372734c09c6d11391f8d6ae89db0480a1643d1b0feef` in each new bundle.

Use only original A549 **rep2**, 24h, for new test measurements and controls. Metadata shows both 0.1-uM treatments on plate35 and both 10-uM treatments on plate36. Vehicle controls must match these plates. No rep2 target outcome enters the training prior or split/feature selection.

The [original study](https://pmc.ncbi.nlm.nih.gov/articles/PMC7289078/) describes duplicate treatments randomized across replicate culture plates, with biological replication in Figure3. This supports a held-out source-replicate check; clustered cells and microbulks are still not additional independently treated wells.

## Two dependent arms

Choose 90 treated source cells per test condition without replacement using SHA-256 order with the fixed prefix `CellGemma-rep2-v1-seed20261203`, condition ID and source row. There are at least 96 eligible cells in each condition. Both arms use exactly these same 360 treated cells and the same nine balanced k10 microbulk targets per condition.

Select 240 vehicle cells per plate by the same fixed hash rule. Plate35 has 281 eligible controls; plate36 has 300. The small-control arm takes the first30 rows of the selected240, so controls are nested.

- **controls30:** three k10 control microbulks per plate, one population-mean input per condition.
- **controls240:** 24 k10 control microbulks per plate, one population-mean input per condition.

Both arms use summed raw counts, protein-coding alignment, depth1063 and natural log1p. Their only intended difference is control sample size and the resulting control microbulk aggregation/input. The two arms are **not independent biological experiments**. They share all targets and most controls. Pseudobulks remain technical aggregates, and there are still only two test compounds.

Source row IDs, counts, original training hashes, condition-to-plate mapping and primary endpoints are frozen in `data/sciplex3-pilot/replicate-robustness-plan.json` before count extraction. Scripts refuse replacement of this plan or completed bundles.

## Outcomes and restrictions

Primary descriptive outputs remain per-compound/condition CellGemma-minus-mean-shift Pearson and RMSE, reported separately for each arm. Also report matched pathway-score concordance and generation diagnostics. Do not combine eight generations into eight independent compound validations or use a bootstrap interval to claim population superiority with n=2.

Comparing the original rep1 pilot to these rep2 results changes replicate, treated-cell sampling/number and plate matching together. Any difference is combined protocol sensitivity; it cannot be assigned causally to replicate alone. The within-rep2 arm comparison examines control-sampling sensitivity, but one stochastic generation per condition still leaves model-sampling variability unresolved.

Dose is tied to plate assignment in these data. Matching vehicle controls addresses some additive plate variation, but does not identify drug-by-batch interactions. No monotonicity rule, viability/toxicity endpoint or clinical claim is introduced. Checkpoint compound exposure remains unknown; neither arm is independent chemical OOD validation.

## Source integrity

The original partial-download pilot preserved selected-byte hashes but did not verify the whole-file publisher MD5. The follow-up completes the pinned 2,456,030,368-byte original H5AD, reuses cached ranges and requires publisher MD5 `d1f51b9f8de35ca07638132539da9a99` before using the local full source. Its SHA-256 and the raw-count subset hash are retained. This strengthens source integrity without modifying the first pilot's input bundle or predictions.

## Commands

```bash
python scripts/prepare_replicate_study.py plan
python scripts/fetch_original_sciplex.py
python scripts/prepare_replicate_study.py build
```

Prepare and run each arm as a separate private measured BF16 notebook only after bundle validation and frozen-prior checks pass. Record execution version explicitly rather than relying on a latest-output alias.
