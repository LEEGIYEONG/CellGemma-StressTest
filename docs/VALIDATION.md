# Local validation record

Date: December 3, 2026. Scope: initial implementation and Kaggle execution companion. This record is not a biological benchmark result.

## Scientific and software checks

`python -m pytest -q` passed **17 tests** in the local environment. The tested behaviors include:

- Training-only prior invariance to test treated-expression changes.
- Equal-condition baseline weighting and equal-compound aggregate weighting.
- Missing/constant correlation handling with paired complete-case denominators.
- Shared pathway scoring and explicit missing-gene coverage.
- Directional residual ranks, omitted-gene reconstruction, and released-layout decoder loading with constructed test weights.
- Sample/gene alignment, input hashes, exposure evidence and condition-identity checks.
- BF16 device capacity/native-support guards.
- Source-archive exclusion of credential-named files and private data fixtures.
- A full synthetic evaluation with inspectable output artifacts.

Test decoder weights are constructed fixtures; they are not released CellGemma weights. Import-dependent decoder tests can skip on hosts without PyTorch/Safetensors; the core and chemistry tests run without model weights.

## CLI demonstration

The command below was run with the local `src` directory on `PYTHONPATH`:

```bash
python -m cellgemma_stresstest demo --output runs/demo
```

It evaluated 24 synthetic test conditions, across 8 synthetic test compounds, from a 36-condition/216-profile fixture with 24 genes. It generated HTML/Markdown reports, summary JSON, condition/pathway/stratum/dose-transition CSVs and a saved prior. The synthetic prediction generator uses constructed effects to exercise both successes and failures; its scores are not evidence about CellGemma.

## Notebook checks

- The notebook was generated and schema-validated using `nbformat`.
- All 7 code cells compile as Python.
- `python scripts/run_notebook_check.py` executed the default offline synthetic path top-to-bottom in a fresh in-process namespace and saved a notebook with captured outputs under `runs/notebook-check/`.
- A separate Jupyter-kernel execution attempt did not complete in this local tool environment and was interrupted. Kernel startup compatibility and Kaggle UI rendering are not verified. The helper supports `--kernel` for verification on a suitable host.
- A browser screenshot attempt did not produce an image in this environment. HTML contents and escaping were checked programmatically, but no successful visual-rendering acceptance check is claimed.

To repeat:

```bash
python scripts/validate_notebook.py
python scripts/run_notebook_check.py
# Optional on a host supporting Jupyter kernel startup:
python scripts/run_notebook_check.py --kernel
```

The generated source notebook remains unexecuted for distribution. The executed synthetic notebook lives in ignored run outputs. No model download occurs in its default mode.

## BF16 runtime check

The local host reports an RTX 3060 Laptop GPU with approximately 6 GiB total memory and native BF16 capability. Preflight correctly rejected this execution host because the available memory budget is below the configured threshold and the installed Transformers 4.53.2 does not support `gemma4_text`. Accelerate is also absent locally. No precision fallback, model download, or GPU inference was attempted.

Observed package versions for local checks: Python 3.13.5; NumPy 2.2.6; SciPy 1.16.0; pytest 8.4.1; RDKit 2025.3.3; PyTorch 2.7.1+cu118; Safetensors 0.5.3. These are observations, not the validated real-inference dependency set. The Kaggle notebook requests a newer compatible Transformers release and checks architecture support before downloading weights.

## Packaging

`scripts/package_kaggle.py` produced a source-only archive from an explicit allowlist. Its manifest records SHA-256 digests for included source files. Local tokens, arbitrary root text files, run outputs, models and private study data are excluded. No upload to Kaggle or GitHub was performed. Source content still requires review before public sharing; filename filtering does not certify arbitrary future edits as secret-free.

## Outstanding real-world validation at the initial local-only snapshot

At that snapshot no measured study had been imported, no independent checkpoint-exposure audit completed, no official CellGemma weights loaded, and no Kaggle GPU session launched. Subsequent computational execution evidence is recorded below. Assay-specific decoder calibration, candidate ranking stability and independent biological performance remain unverified.

## Subsequent direct Kaggle push

At the user's explicit request on December 3, 2026, a standalone edition was pushed as private kernel `leegiy/cellgemma-stresstest-bf16-companion`, version 1, with GPU and Internet disabled for the default CPU synthetic check. Kaggle reported `COMPLETE` without a failure message. The remote summary, HTML/Markdown reports, artifact ZIP and log were downloaded and checked. They record 24 synthetic test conditions and 8 synthetic test compounds; neither real-model inference nor biological validation is implied.

The standalone edition embeds 17 allowlisted source/reference files and passed an eight-cell, in-process local execution check before upload. The local test suite subsequently passed 19 tests, including added checks that credential-file example text is treated as data and that token-like substrings are redacted from errors. The first auth attempt exposed a token string in a library formatting error; parsing and error redaction were corrected, and key rotation was recommended to the user. No token is stored in these records, the notebook, or kernel metadata.

Receipts and downloaded remote artifacts are under `runs/kaggle-kernel/`. New versions should not be pushed merely to poll status; use the status operation and inspect the existing receipt first.

## Real GPU smoke failure and CPU-only recovery

The subsequent private GPU retry `leegiy/cellgemma-official-bf16-gpu-smoke-retry` completed model loading and returned a real BF16 gene sequence, then failed on the project's strict duplicate-gene parser (`PTPRJ`). Downloaded dtype/device records verify 7,730,531,328 BF16 parameters across two GPUs. The terminal error was in postprocessing, not BF16 support or model loading.

The response contains 4,096 signed entries, 3,488 unique genes, 608 repeated occurrences in the same direction and zero cross-sign conflicts. An explicit official-example-compatible last-assignment reconstruction option was added without weakening the measured-study parser default. Two regression tests cover directional-rank preservation and agreement with the official indexed-assignment pattern, including conflicting-sign fixtures. The suite now passes **21 tests**.

The saved GPU response was reconstructed locally on CPU using hash-verified original-revision official inputs and decoder files. Output covers 19,720 genes; all values are finite and nonnegative. The GPU model was not rerun. Recovery outputs live under `runs/official-bf16-cpu-recovery/`. The original Kaggle version remains failed; no new kernel execution was started during diagnosis.

Token-cap versus EOS termination remains unknown because the failed version wrote raw text before parsing but deferred generation metadata until afterward. The source now saves generation metadata and duplicate audit before reconstruction. These outputs demonstrate actual model execution and recoverable numerical reconstruction, not a validated external benchmark.

## Raw-count import milestone, December 3, 2026

Implemented `import-counts` for raw NPZ and AnnData H5AD. Explicit cell mapping supplies context/time/replicate/control groups; the importer refuses unmatched controls, sparse profiles, invalid counts and overlap in a declared compound split. It preserves input hashes, exclusion counts, original cell IDs and control reuse within the bundle manifest. Processing is per-cell library normalization and log1p followed by replicate means, not paper OT pairing or an asserted assay-compatible decoder protocol.

Validation used a project-local `runs/data-venv` with system packages plus AnnData 0.12.19. Editable package installation and the installed CLI succeeded. Windows sandbox temporary paths containing braces initially caused a setuptools substitution error; placing TEMP/TMP under `runs/pip-tmp` resolved installation. The final full suite passed **34 tests** with no skips. Added checks cover dense/sparse normalization order, invalid/fractional/zero counts, row permutation, shared-control lineage, replicate/time matching, compound split leakage, minimum counts, atomic rejection, NPZ CLI import and actual H5AD layer/backed-X round trips. A regression test also confirms that equivalent numeric time labels (`24` and `24.0`) retain the same adjacent-dose comparisons.

Persisted artificial importer fixtures are under `runs/counts-import-validation-v1/`. Both NPZ and H5AD generated bundles passed the installed CLI validator (3 genes, 3 conditions, 6 profiles). The installed CLI also generated `runs/counts-import-demo-v1/evaluation/report.html` for 24 synthetic test conditions. Notebook schema validation passed with 7 compilable Python cells; no additional GPU run was started. A source archive was produced with the existing allowlist.

The candidate-source audit is in [DATA_IMPORT.md](DATA_IMPORT.md). No measured candidate dataset was downloaded or imported in this milestone. No predictive biological result or independent OOD claim follows from these checks.

## First measured-response execution

The subsequent SciPlex3 A549 measured pilot completed on private Kaggle notebook `leegiy/cellgemma-sciplex3-measured-bf16-pilot`. Initial submission was v1; inspected completed output is pinned to **v4**, with all seven executable code-cell hashes identical to the submitted source. Version-pinned prediction, raw-response and summary hashes match the earlier latest-output download. The UI records script version `377610849` and 434.0 seconds. It used 630 original source cells, 18,205 protein-coding genes, eight train compounds and two test compounds at two doses. Four BF16 generations completed with configured termination tokens before the 2,048-token cap. Local input/prior hash checks, source-range checks and CPU reconstruction passed; local/remote aggregates differ by at most 6.66e-16 and reconstruction by at most 4.62e-7. The suite passed 36 tests before execution. Full results, limitations and artifact locations are in [MEASURED_PILOT_RESULTS.md](MEASURED_PILOT_RESULTS.md). This is descriptive measured accuracy, not independent OOD validation or statistical superiority.

## Rep2 control-sampling follow-up

Both frozen rep2 arms completed actual BF16 inference and numerical verification. Controls30 output is pinned to Kaggle v1; controls240 output to v4 after initial v1 cancellation, with all executable code cells identical to the submitted notebook. Each arm retains the original training prior and all four test conditions. Two predictions per arm reached the 2,048-token cap. Duplicate/sign-conflict diagnostics, CPU reconstruction and independent NumPy metrics are preserved. The full original source passed publisher MD5, and previously cached byte ranges match it. All 38 local tests passed. Both new small published fixtures reproduced their summary metrics exactly on CPU. See [the complete results and limits](REPLICATE_ROBUSTNESS_RESULTS.md); the post-hoc measured-versus-measured analysis is explicitly distinguished from predictive validation.
