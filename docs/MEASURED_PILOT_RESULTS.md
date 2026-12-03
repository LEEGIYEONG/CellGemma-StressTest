# Measured SciPlex3 pilot: completed results

December 3, 2026. The private [CellGemma SciPlex3 Measured BF16 Pilot](https://www.kaggle.com/code/leegiy/cellgemma-sciplex3-measured-bf16-pilot) completed successfully. The original submission receipt is version 1; subsequent inspection reports current version **4**. All seven executable code cells of the latest source have the same SHA-256 hashes as the submitted notebook. The completed log page reports **434.0 seconds** and script version ID `377610849`. The original submission receipt must not be treated as proof of the version associated with later latest-output downloads. These are separate from the failed official-input Tahoe smoke retry.

**Finding:** On this prespecified two-compound, four-condition A549 pilot, CellGemma did not improve the compound-weighted mean expression-change correlation or RMSE over the training-only mean-shift baseline. This is a descriptive negative result for this protocol, not evidence that CellGemma generally fails or that its published benchmark is incorrect.

## Scope and methods

See [the protocol](MEASURED_PILOT.md) for selection, sources and deviations. Measured counts come from original scPerturb SciPlex3, A549 rep1, 24 hours. Eight study-train compounds define a prior across 16 conditions; UNC0379 and Sirtinol define four test conditions at 0.1 and 10 uM. Selection used a fixed name hash and cell-count eligibility before inspecting expression or predictions.

There are 630 source cells and 18,205 aligned protein-coding genes. Three balanced 10-cell microbulks per source group are summed, normalized to depth 1,063 and log1p transformed. One mean control profile is supplied per condition. The microbulks are technical aggregates within one biological replicate, not three independent experiments. Common controls are reused.

Model and released SciPlex decoder revision: `6212145e0131d3744171739ea5232afc6aaa7c76`. GPU execution records show 7,730,531,328 floating-point parameters in `torch.bfloat16`, without quantization or CPU/disk parameter offload, across two Tesla T4 GPUs. T4 lacks native BF16 acceleration; actual BF16 matmul, SDPA and RMSNorm passed on PyTorch 2.11.0+cu130. Eager attention, seed 42, temperature 0.7 and a maximum 2,048 new tokens were used.

## Measured expression-change accuracy

Pearson r is between predicted and measured changes in natural-log1p normalized expression relative to the shared control mean. It is not percent accuracy, variance explained, or Normalized Recovery.

| Compound | Dose (uM) | CellGemma r | Mean-shift r | Model minus baseline |
| --- | ---: | ---: | ---: | ---: |
| UNC0379 | 0.1 | 0.719454 | 0.721019 | -0.001565 |
| UNC0379 | 10 | 0.609297 | 0.609273 | +0.000025 |
| Sirtinol | 0.1 | 0.682081 | 0.700653 | -0.018572 |
| Sirtinol | 10 | 0.677682 | 0.676398 | +0.001284 |

| Equal-compound aggregate | CellGemma | Mean shift | Interpretation |
| --- | ---: | ---: | --- |
| Gene-change Pearson r | 0.672129 | 0.676836 | Model difference -0.004707 |
| Gene-change RMSE | 0.045423 | 0.045108 | Lower is better; model difference +0.000315 |
| Pathway-response Spearman | 0.571794 | 0.583130 | No aggregate advantage in this pilot |
| Pathway-response direction agreement | 0.693063 | 0.693063 | Same aggregate agreement |

The pathway analysis uses 382 WikiPathways20190110 gene sets, Entrez-to-HGNC mapping and uniform positive membership weights. Both measurements and predictions use the same scoring. These are RNA gene-set response scores, not GSEA enrichment or calibrated pathway activation estimates.

For the 0.1-to-10-uM transition, predicted-versus-measured pathway-score difference Spearman is 0.017759 for UNC0379 and -0.075053 for Sirtinol. The dose-independent mean-shift predictor has a constant zero transition, so its transition correlation is **undefined**, not zero. No universal dose monotonicity rule was applied.

## Output quality and numerical verification

All four sequences stopped using the configured termination tokens before the token cap. Generated token counts were 239, 385, 755 and 241; no truncation was recorded. Known unique generated genes were 113, 180, 351 and 115. Other genes retain the reference prediction under the released reconstruction formulation. Sparse residual corrections and a strong common prior are relevant when interpreting the near-baseline results; they do not by themselves identify a biological failure mechanism.

Same-sign repeated occurrences were 2, 10, 21 and 3. No cross-sign conflicts were observed. Explicit `official-last` reconstruction preserves directional ranks/counts and applies the last decoded residual per gene. Thirteen output tokens in total fell outside the selected assay vocabulary and were discarded with a journal. Successful reconstruction is not a claim that the generated sequence is error-free.

The downloaded prediction sidecar matches all six local bundle hashes and the local study-train-only prior hash. Source mapping files and cached original byte ranges match their recorded SHA-256 values. The complete original source MD5 remains unverified because only selected ranges were downloaded.

**Later source-integrity supplement:** the follow-up completed the original file and verified publisher MD5 `d1f51b9f8de35ca07638132539da9a99`, with SHA-256 `bde2420ce24c8aad00d4b0fcbeb0351334e7cd6945d06030ce47be6bcc63b35f`. All 701 source ranges used in the initial pilot (734,268,576 bytes) match this whole-file-verified source. This strengthens the initial provenance without altering its frozen bundle, input hashes or predictions. See `results/sciplex3-pilot-v1/full-source-supplement.json`.

Local reevaluation agrees with remote metric aggregates to a maximum absolute difference of **6.66e-16**. Independent NumPy Pearson/RMSE recomputation agrees with the evaluator. CPU reconstruction of each raw GPU sequence using the fixed-revision decoder differs from the saved predictions by at most **4.62e-7** (declared tolerance 1e-6), consistent with numerical implementation differences. Bitwise numerical identity is not claimed.

Local verification files:

- `runs/measured-pilot-verified/summary.json`, condition/pathway/stratum/dose CSVs and HTML/Markdown reports.
- `runs/measured-pilot-verified/independent-verification.json` with numerical tolerances, differences and hashes.
- `runs/measured-pilot-verified/measured_accuracy.png` and `.svg`.
- Original remote outputs, logs, raw response journal and prediction arrays under `runs/kaggle-measured-pilot-v3/downloaded-output/`.
- Explicit version4 output under `runs/kaggle-measured-pilot-pinned-v4/downloaded-output/` has matching prediction/journal/summary hashes. Server `last_run_time` metadata is inconsistent with the client/UI chronology; it is retained verbatim and is not used to establish experiment order or independence.

## Limits and next study decisions

1. **Two compounds and one biological replicate cannot establish population performance or superiority.** Bootstrap intervals describe resampling these observed compounds. Although the two compound-mean Pearson differences are negative, their bootstrap range is not a reliable population-level significance test. The local report now labels these intervals exploratory; the original remote report is retained unchanged.
2. **Shared control noise and batch effects matter.** Thirty shared control cells enter both observed and predicted changes. Shared reference error can inflate correlation, including that of mean shift. Controls are pooled across plates within rep1; the high absolute correlations should not be read as isolated drug-specific biology.
3. **Checkpoint exposure is unknown at the tested entity level.** SciPlex3 is a named training corpus. The low study-train Tanimoto values (UNC0379 0.1848, Sirtinol 0.1667) and absent study-train Murcko scaffolds establish differences from the eight study-train compounds only, not checkpoint OOD novelty.
4. **Assay processing is approximate.** Gene intersection, current HGNC mapping, population-mean control inputs, convenience cell sampling and independently implemented balanced clustering differ from a certified reproduction of the original pipeline. No test-response-strength filtering, official split reproduction or matched decoder recalibration was performed.
5. **Further evidence should target robustness before scale.** Freeze a second protocol comparing independently sampled/replicate-matched controls, original rep2, repeated cell samples and repeated generations. Then expand the compound panel and audit official checkpoint holdouts. Do not change splits, remove weak responses or tune on these four test outcomes to manufacture an improvement.

## Relation to the old smoke failure

The old `CellGemma Official BF16 GPU Smoke Retry` version 2 remains failed in Kaggle history at 1,240.7 seconds. Its traceback is `ValueError: Duplicate or conflicting generated gene: PTPRJ`, after BF16 model generation had returned. The saved Tahoe response was previously reconstructed on CPU for 19,720 genes. Its termination status is unknown and it has no matched treated truth, so it is not included in this accuracy table. The new measured run demonstrates that the explicit duplicate policy executes through reconstruction and evaluation successfully.
