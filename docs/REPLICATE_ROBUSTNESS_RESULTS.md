# Replicate and control-sampling sensitivity results

Completed December 4, 2026 (Asia/Seoul). These are actual measured-response evaluations under the [frozen follow-up protocol](REPLICATE_ROBUSTNESS_PROTOCOL.md). They extend the first pilot; they do not establish checkpoint-unseen chemical generalization or reproduce the paper's 32 settings.

## Scope and paired results

All protocols evaluate UNC0379 and Sirtinol at 0.1 and 10 uM in A549, 24h, on the same 18,205 genes. Each compound has equal aggregate weight; conditions within each compound have equal weight. The eight-compound/16-condition training profiles and train-only prior are unchanged bitwise. Checkpoint compound exposure remains unknown.

| Protocol | Gene-change Pearson r, model / mean shift | Difference | Gene-change RMSE, model / mean shift | Capped /4 |
| --- | --- | --- | --- | --- |
| Original rep1, pooled 30 controls | 0.672129 / 0.676836 | -0.004707 | 0.045423 / 0.045108 | 0 |
| Rep2, plate-matched 30 controls | 0.096601 / 0.086602 | +0.009999 | 0.058551 / 0.057800 | 2 |
| Rep2, plate-matched 240 controls | 0.049037 / 0.043047 | +0.005989 | 0.048504 / 0.047415 | 2 |

**No aggregate RMSE advantage is observed in any protocol.** The small positive r differences in rep2 do not establish overall predictive superiority. Correlation is not percent accuracy or R-squared. With only two compounds, bootstrap intervals remain descriptive resampling summaries, not population-level significance evidence.

Both rep2 arms use the same 90 treated cells/condition and nested vehicle selections; the 30-cell selection is contained in the 240-cell selection. They are dependent sensitivity conditions. Rep1-to-rep2 also changes source replicate, treated-cell sampling/number, and plate matching; the large score change cannot be assigned to any one factor. Plate assignment is tied to dose. Within rep2, changing control sampling affects both the prompt and the measured reference for change scores. Control well mixture and microbulk aggregation also change, so this is not an isolated causal effect of cell number.

## Generation diagnostics and decoding

All runs used BF16 parameters, the fixed checkpoint and sciplex decoder revision `6212145e0131d3744171739ea5232afc6aaa7c76`, eager attention, seed42, temperature0.7 and a 2,048-token cap. The runtime environments match the first measured pilot. One generation per condition leaves stochastic sampling variability unresolved.

| Arm | Condition | Generated tokens | Reached cap | Repeated gene occurrences | Genes with conflicting signs |
| --- | --- | --- | --- | --- | --- |
| controls30 | UNC0379 0.1 uM | 2048 | yes | 211 | 2 |
| controls30 | UNC0379 10 uM | 345 | no | 7 | 0 |
| controls30 | Sirtinol 0.1 uM | 2048 | yes | 90 | 1 |
| controls30 | Sirtinol 10 uM | 833 | no | 38 | 1 |
| controls240 | UNC0379 0.1 uM | 2048 | yes | 214 | 7 |
| controls240 | UNC0379 10 uM | 2048 | yes | 107 | 2 |
| controls240 | Sirtinol 0.1 uM | 603 | no | 16 | 0 |
| controls240 | Sirtinol 10 uM | 385 | no | 12 | 0 |

The preselected explicit `official-last` policy preserves directional ranks and applies the last assignment for a repeated known gene, including sign conflicts. Counts, conflict identities and raw text are preserved in each fixture. Numerical reconstruction agreement verifies this policy's implementation, not biological correctness of contradictory output. Strict parsing remains the default for the general inference adapter. These scores evaluate a **budgeted, policy-decoded predictor**; capped outputs are not verified complete sequences. No condition was removed because its output or accuracy was poor.

## Pathway responses

| Rep2 arm | Pathway Spearman, model / mean shift | Direction match, model / mean shift | Pathway RMSE, model / mean shift |
| --- | --- | --- | --- |
| controls30 | 0.049255 / 0.045475 | 0.476440 / 0.477094 | 0.013351 / 0.013250 |
| controls240 | 0.033184 / 0.027112 | 0.494502 / 0.495816 | 0.010653 / 0.010337 |

Both observed and predicted changes use the same frozen WikiPathways membership weights. These are mean RNA response scores, not GSEA enrichment, PROGENy activity, protein effects, viability or clinical outcomes. Small positive rank differences coexist with worse direction agreement and RMSE; pathway plausibility alone does not validate predictions.

## Source and measurement quality checks

The full 2,456,030,368-byte original scPerturb H5AD passed publisher MD5 `d1f51b9f8de35ca07638132539da9a99`. SHA-256 is `bde2420ce24c8aad00d4b0fcbeb0351334e7cd6945d06030ce47be6bcc63b35f`. Previously used cached ranges also match the verified full file. This supplements provenance without changing the original pilot inputs or predictions.

The well audit found one treated source well per condition/replicate. Rep2 controls come from two source wells per plate. Well identity must include replicate and plate because labels are reused. Cells and microbulks do not add independent treated-well replications.

A **post-hoc exploratory** measured-versus-measured agreement check was chosen after seeing rep1 and rep2 controls30 results, before seeing controls240 results. It uses equal 60 treated cells and 120 plate-matched controls in each source replicate, with the same gene space and processing. Gene-change correlations across rep1/rep2 were 0.039437 (UNC0379 0.1 uM), 0.552049 (UNC0379 10 uM), -0.013408 (Sirtinol 0.1 uM), and 0.033623 (Sirtinol 10 uM). All four cases are retained. This highlights response-measurement sensitivity; it is not an experimental ceiling, a normalization denominator, evidence of absent drug response, or a way to excuse model error. Sampling, cultures and plates remain intertwined. See [the assay-quality artifacts](../results/sciplex3-assay-quality/README.md).

## Execution provenance and numerical verification

- [controls30 notebook](https://www.kaggle.com/code/leegiy/cellgemma-rep2-plate-controls30-bf16): completed output pinned to **version1**.
- [controls240 notebook](https://www.kaggle.com/code/leegiy/cellgemma-rep2-plate-controls240-bf16): initial submitted **version1 was canceled**; inspected completed output is pinned to **version4**. All seven executable code-cell hashes match the submitted notebook. No new retry was submitted by the verification workflow. The reason for intervening version changes is not established.
- API server `last_run_time` values are retained verbatim despite inconsistent dates; no chronology or biological-independence claim relies on them.
- Both runs record 7,730,531,328 BF16 parameters distributed across two GPUs, without CPU/disk parameter offload. T4 execution uses empirically working BF16 operations; it does not establish native T4 BF16 hardware capability.
- CPU reconstruction maximum absolute errors: controls30 <=2.98e-7; controls240 <=3.73e-7, both below the declared 1e-6 tolerance.
- Local versus remote aggregate differences: controls30 <=2.78e-17; controls240 <=1.12e-16. Independent NumPy Pearson/RMSE differences are <=1.12e-16. Published-fixture CPU re-scoring reproduced both sets of summary metrics exactly on the local host.

Small public fixtures include the six-file input bundle, predictions, raw responses, generation/dtype records, per-condition/pathway results, source hashes and independent verification. Raw full datasets, model weights and credentials are excluded. Each fixture includes attribution and its own SHA-256 manifest.

```bash
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls30 --output runs/check-c30
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls240 --output runs/check-c240
python scripts/compare_replicate_robustness.py --first runs/check-first/evaluation --small runs/check-c30/evaluation --large runs/check-c240/evaluation --output runs/checked-comparison
```

First create `runs/check-first` with the original published-fixture verifier. The comparison figure and tables are available in [the sensitivity summary](../results/sciplex3-robustness/report.md).

## Next evidence required

A stronger study must resolve generation completeness and sampling variability under a separately frozen generation protocol, increase independently treated compounds/wells, and audit checkpoint exposure before making OOD claims. A token-cap sensitivity experiment should retain the current fixed-budget results, predefine all conditions/seeds and report runtime and termination diagnostics; selecting only successful or favorable generations would bias the comparison. No additional GPU rerun or new biological discovery is claimed here.
