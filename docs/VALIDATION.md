# Validation record

Updated December 4, 2026. This record separates software checks, real model execution and measured-response evaluation. The pilot results do not establish independent OOD performance or reproduce the full CellGemma benchmark.

## Software and reproducibility checks

The local test suite passed **38 tests** at the measured follow-up milestone. Coverage includes:

- Training-only prior invariance to test treatment outcomes and correct condition/compound weighting.
- Sample/gene alignment, input hashes, split leakage and control lineage.
- Undefined/constant correlations and paired complete-case denominators.
- Shared pathway weights, mapped-gene coverage and adjacent-dose comparisons.
- Directional residual ranks, omitted-gene reconstruction, repeated-gene handling and decoder layout.
- Dense/sparse raw-count validation, normalization order and actual NPZ/H5AD round trips.
- Balanced microbulk construction, deterministic sampling and nested control selections.
- BF16 capacity guards, safe source packaging and interrupted-download recovery.

The default notebook passes schema validation and compilation. Its offline synthetic path was executed in process. That check is distinct from a Jupyter-kernel execution or real inference.

```bash
python -m pytest -q
python scripts/validate_notebook.py
python scripts/run_notebook_check.py
```

CI also verifies file hashes and recomputes scores from all three published measured fixtures:

```bash
python scripts/verify_published_pilot.py --output runs/check-first
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls30 --output runs/check-c30
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls240 --output runs/check-c240
```

These checks require no LLM weights or GPU. They validate the distributed inputs and saved prediction scores, not a fresh model generation. Decoder tests use constructed weights where specified; those fixtures are not released model weights.

## BF16 smoke execution and recovery

Private Kaggle notebook `leegiy/cellgemma-official-bf16-gpu-smoke-retry` loaded the actual model and generated a response before failing on strict duplicate-gene parsing (`PTPRJ`). Its records show **7,730,531,328 BF16 parameters across two GPUs**. The terminal error was postprocessing, not model loading.

The saved response contained 4,096 signed entries, 3,488 unique genes, 608 repeated occurrences and no cross-sign conflicts. CPU reconstruction using hash-verified official inputs and decoder files recovered 19,720 finite, nonnegative expression values. The original Kaggle run remains failed. Termination versus token-cap exhaustion is unknown because that version did not save the necessary generation metadata before failing.

An explicit `official-last` decoding option preserves directional ranks and applies the last assignment for repeated genes. Regression tests cover same-sign repeats and sign conflicts. The general inference adapter retains strict parsing by default. Current runners save raw text and generation diagnostics before reconstruction.

T4 execution demonstrates empirically working BF16 operations, not native T4 BF16 capability. The native-only preflight remains a separate conservative route. No precision fallback is applied.

## Measured-response executions

| Protocol | Pinned Kaggle output | Generations | At 2,048-token cap | Maximum CPU reconstruction error |
| --- | --- | --- | --- | --- |
| Rep1 pooled controls30 | `cellgemma-sciplex3-measured-bf16-pilot`, v4 | 4 | 0 | 4.62e-7 |
| Rep2 plate controls30 | `cellgemma-rep2-plate-controls30-bf16`, v1 | 4 | 2 | 2.98e-7 |
| Rep2 plate controls240 | `cellgemma-rep2-plate-controls240-bf16`, v4 | 4 | 2 | 3.73e-7 |

All seven executable source-cell hashes match the submitted notebook for each inspected version. The first pilot was initially submitted as v1; its inspected output is v4. Controls240 v1 was canceled; completed output is pinned to v4. Reasons for intervening version changes are not established. API server timestamps are preserved verbatim despite date inconsistencies and are not used to establish chronology or independence.

All studies evaluate four A549 conditions on 18,205 genes, using eight study-train compounds and two test compounds at two doses. Rep2 retains the original training profiles and prior bitwise. The two rep2 arms share treated targets and nested vehicle controls.

Local/remote aggregate differences were at most 6.66e-16 for the first pilot, 2.78e-17 for rep2 controls30 and 1.12e-16 for rep2 controls240. Independent NumPy Pearson/RMSE calculations also matched within numerical tolerances. All three published fixtures reproduced their stored summary metrics exactly on the local host.

See [first-pilot results](MEASURED_PILOT_RESULTS.md) and [follow-up results](REPLICATE_ROBUSTNESS_RESULTS.md) for metrics, generation/sign-conflict diagnostics and biological limitations. No aggregate RMSE advantage was observed in any of these protocols.

## Source integrity

The complete original scPerturb H5AD, 2,456,030,368 bytes, passed publisher MD5 `d1f51b9f8de35ca07638132539da9a99`. Its SHA-256 is `bde2420ce24c8aad00d4b0fcbeb0351334e7cd6945d06030ce47be6bcc63b35f`. Cached byte ranges used in the initial partial download also match the full file. The supplementary record improves provenance without changing first-pilot predictions or inputs.

The source-well audit and post-hoc measured-versus-measured concordance analysis are preserved in [assay-quality results](../results/sciplex3-assay-quality/). They describe measurement stability, not CellGemma accuracy or an experimental upper bound.

## Runtime and remaining gaps

Measured GPU execution used Python 3.13.16, NumPy 2.1.3, SciPy 1.16.3, RDKit 2026.9.3, PyTorch 2.11.0+cu130, Transformers 5.25.1, Accelerate 1.16.0 and Safetensors 0.8.0. Per-run environment records accompany each public fixture. The local verification environment differs; tolerances and independent calculations are reported explicitly.

Outstanding work includes generation-length/seed sensitivity, more independent compounds and treated wells, checkpoint-exposure auditing and new-assay decoder calibration. One stochastic generation per condition, two compounds, population-mean control prompts and unknown training exposure limit current claims. RNA-response scores do not validate protein effects, toxicity, sequential therapy or clinical benefit.
