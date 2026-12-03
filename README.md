# CellGemma-StressTest

Reproducible evaluation of chemical-response predictions, with explicit checkpoint-exposure labels, mean-shift comparisons, pathway-response concordance, and compound-level uncertainty.

**Status: first measured-response pilot completed.** Real BF16 inference and evaluation ran on four SciPlex3 A549 conditions. Compound-weighted Pearson change correlation was 0.6721 for CellGemma versus 0.6768 for train-only mean shift; no aggregate advantage was observed. Two compounds, one replicate, shared controls and unknown checkpoint exposure limit this to descriptive pilot evidence. See [results and verification](docs/MEASURED_PILOT_RESULTS.md) and [the prespecified protocol](docs/MEASURED_PILOT.md). This repository is an independent research tool, not an official Google benchmark implementation.

## Research question

**Follow-up completed:** two plate-matched rep2 control-sampling arms were evaluated with the frozen training prior. Pearson r was 0.0966 / 0.0866 (CellGemma / mean shift) with 30 controls and 0.0490 / 0.0430 with 240 controls. RMSE was worse for CellGemma in both arms; two of four generations in each arm reached the token cap. These are dependent, two-compound sensitivity results. See [full follow-up results and diagnostics](docs/REPLICATE_ROBUSTNESS_RESULTS.md), including sign conflicts and a post-hoc measurement-concordance check. CPU-only scoring fixtures for all three protocols are included and checked in CI.

> Where does CellGemma retain an advantage over a mean-shift baseline for chemically unfamiliar interventions, and are pathway responses preserved when gene-level prediction deteriorates?

This question does not assume a favorable answer. Structural similarity is computed against the **evaluation study's training compounds**; it is not a reconstruction of CellGemma's full training corpus. Checkpoint exposure is recorded separately as seen/unseen/unknown with evidence notes.

## Quick start

From the project root, use a Python 3.10+ environment:

```bash
python -m pip install -e ".[chemistry,dev]"
cellgemma-stresstest demo --output runs/demo
python -m pytest -q
```

Open `runs/demo/evaluation/report.html`. Its inputs and predictions are synthetic and explicitly labeled. To exercise only the core NumPy/SciPy pipeline, install `.[dev]` and add `--skip-chemistry` to the demo command.

## Implemented

- A strict CSV/NPZ bundle contract with gene/sample alignment and finite-value validation.
- Raw-count NPZ/H5AD import with explicit control matching, replicate aggregation, compound split checks and source-cell provenance.
- A global mean-shift baseline fitted only on study TRAIN conditions, equally weighted by condition.
- Gene-level Pearson change correlation and RMSE; undefined correlations stay missing.
- Identical signed-weighted pathway-response scoring for observed/model/baseline changes, with coverage reporting.
- Paired, equal-compound aggregates and compound bootstrap intervals.
- Morgan/Tanimoto distance and Murcko scaffold annotations as separate descriptors.
- Descriptive failure strata by chemistry, exposure, context, and measured response strength.
- Observed-versus-predicted adjacent-dose pathway changes, without universal monotonicity assumptions.
- Source/version/input-hash provenance, raw prediction journals, CSV/JSON/Markdown and self-contained HTML outputs.
- Native BF16 hardware/architecture preflight, a local-checkpoint inference command, and a Kaggle companion notebook.

## Evaluate a measured study

For raw counts, follow [the import guide](docs/DATA_IMPORT.md). It specifies the five reviewed mapping/configuration files, normalization and assay compatibility checks:

```bash
python -m pip install -e ".[data]"
cellgemma-stresstest import-counts data/my-study/counts.h5ad --metadata data/my-study/mapping --layer counts --output data/my-study/bundle
```

Alternatively prepare the six-file bundle described in [the data contract](docs/DATA_CONTRACT.md). Run:

```bash
cellgemma-stresstest validate data/my-study/bundle
cellgemma-stresstest evaluate data/my-study/bundle --predictions runs/predictions.npz --output runs/evaluation
```

Prediction sidecars declare the model/decoder revisions, assay compatibility, training-only prior hash and input hashes. They are checked for consistency, not independently certified as truthful. Keep separate assays separate until their normalization and calibration are demonstrably compatible.

## BF16 inference and Kaggle

The [Kaggle companion guide](docs/KAGGLE.md) explains setup and the notebook's gates. Start with:

```bash
cellgemma-stresstest preflight
python scripts/package_kaggle.py --output runs/kaggle-upload.zip
```

The local checkpoint adapter never downloads weights itself:

```bash
cellgemma-stresstest infer data/my-study/bundle --model-directory models/cellgemma-snapshot --decoder-directory models/cellgemma-snapshot/decoders/tahoe --model-revision RESOLVED_40_CHARACTER_COMMIT_SHA --decoder-id tahoe --decoder-revision SAME_SNAPSHOT_SHA --assay-compatibility "Documented matching assay and normalization" --output runs/predictions.npz
```

Install compatible inference dependencies on the GPU host, not necessarily on your local machine. The notebook can resolve/download a pinned Hugging Face snapshot after preflight. T4/P100 allocations do not satisfy the native-BF16 route; no automatic precision downgrade occurs. New Transformers versions must recognize `gemma4_text`. See the official [CellGemma inference guide](https://gemma.ai/models/cellgemma/inference/) and [Transformers documentation](https://huggingface.co/docs/transformers/model_doc/gemma4).

## Scientific boundaries

This first version uses condition means and a study-global prior. It does not reproduce all 32 paper settings, estimate experimental ceilings or Normalized Recovery, implement full GSEA/PROGENy inference, prove mechanism, measure toxicity, or validate sequential therapy. Simple weighted pathway signatures are explicitly identified as such. New assay/decoder transfer and checkpoint-training overlap need independent review.

Original SciPlex3 measured counts were imported for the completed pilot. Tahoe/SciPlex/EmeraldBay/L1000 are already named in CellGemma's training/evaluation sources: downloading them does not create an independent external benchmark. Checkpoint exposure audits, control/replicate sensitivity and assay processing remain study-design requirements before stronger claims.

The original research dossier is [skill.md](skill.md), with [project context](agent.md) and project-local instructions in `AGENTS.md`. See [the study protocol](docs/PROTOCOL.md) for planned analysis and explicit limitations.

## Sharing

The project repository is [LEEGIYEONG/CellGemma-StressTest](https://github.com/LEEGIYEONG/CellGemma-StressTest). Its existing [Apache2.0 software license](LICENSE) is preserved. Third-party datasets retain their own terms; see [pilot artifact attribution](results/sciplex3-pilot-v1/ATTRIBUTION.md). Credential files, raw datasets, weights and local run directories are excluded from publication. Only explicitly selected code, documentation, tests and the small verified public-data pilot fixture are prepared for repository review.
