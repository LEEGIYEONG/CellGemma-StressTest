# Initial study protocol and development status

## Accepted direction

On December 3, 2026, the user selected CellGemma-StressTest and accepted the scientific corrections discussed in the project comparison. The first question is chemical-response generalization and failure characterization. Kaggle BF16 inference was added as the intended remote execution companion. MCP and sequential treatment remain possible later work, not current implementation goals.

## Analysis decisions implemented in v0.1

1. Keep checkpoint exposure distinct from evaluation-study train/test membership.
2. Fit a global prior using only train condition means, weighting each condition equally. Use that prior for built-in model prompts and baseline prediction. Decoder knowledge is an additional learned prior, so cross-assay transfer must be documented.
3. Evaluate condition-mean expression changes using all supplied genes. Primary descriptive comparison: paired compound-weighted Pearson change correlation and model-minus-baseline difference. Also report RMSE because correlation does not establish magnitude calibration.
4. Score identical pathway weights on observed, model, and baseline changes. Report score Spearman, direction agreement, RMSE, and mapped-gene coverage. These are signed signature response metrics, not significance tests or full PROGENy/GSEA implementations.
5. Bootstrap compounds, preserving pairing; average conditions equally within compound. Do not treat profile count as compound-level replication. Study/donor effects require further design rather than being claimed by this bootstrap.
6. Report chemical similarity (Morgan radius 2, 2048 bits, chirality enabled) and Murcko scaffolds separately. Distances are to the study's train compounds only. The current implementation annotates a supplied split; it does not train a new scaffold-split CellGemma checkpoint.
7. Describe performance by context, exposure, structural strata, and observed response strength. Response bands use training RMS tertiles but test membership uses test observations; this is retrospective characterization.
8. Compare adjacent measured doses within compound/context/time. Do not require biological monotonicity or infer toxicity from RNA stress signatures.
9. Preserve null correlations as missing and disclose eligible paired counts. No experimental upper bound or normalized recovery is estimated.

All strata and dose analyses are exploratory. No confirmatory p-value or multiple-testing claim is implemented. A real study should fix its scientific question, eligibility, primary metric and cutoffs before examining model results.

## Data milestone still required

The first overlap-aware measured SciPlex3 pilot has now completed; see [its results](MEASURED_PILOT_RESULTS.md) and [fixed protocol](MEASURED_PILOT.md). The following requirements still apply to a larger or independent generalization study. The completed two-compound pilot does not resolve them.

The raw-count import path is now implemented; see [DATA_IMPORT.md](DATA_IMPORT.md) for matching, normalization, lineage and candidate-source audit. This is software readiness, not completion of measured-study selection. Import uses replicate means of per-cell log-normalized counts and does not reproduce OT pairing or the paper's micro-pseudobulk procedure.

Select a tractable chemical-response study with source access, explicit licensing, controls, compound structures, doses/times, biological replication and compatible processing. Audit overlap with CellGemma's published corpora and checkpoint. If overlap cannot be established, use `unknown` and restrict the novelty claim. Data from the named training benchmarks are not automatically external.

Before a biological result is promoted, inspect representative conditions, control matching, weak/no-response cases, pathway coverage, decoder transfer and repeated-generation sensitivity. Consider an additional simple residual model once an adequate training dataset exists.

## Computational scope

The local implementation supplies validation, evaluation, reports, chemistry annotation, a BF16 preflight and local-model adapter, and a Kaggle notebook. The synthetic demo tests software only. No real weights are required for unit tests or demo execution.

The adapter follows the official global-mean inference format with the supplied study's training-derived global prior, not the complete benchmark's split-dependent formulation. It supports chemical perturbations only. It expects already processed profiles and does not implement the paper's OT pairing or micro-pseudobulk pipeline. Hardware/library checks and decoder unit checks do not establish real-model numerical fidelity until a compatible run is performed.

## Source references

- [Official CellGemma inference guide](https://gemma.ai/models/cellgemma/inference/)
- [Official model card](https://huggingface.co/google/cellgemma-e4b)
- [Technical report](https://storage.googleapis.com/deepmind-media/gemma/cellgemma-report.pdf)
- [PROGENy original study](https://www.nature.com/articles/s41467-017-02391-6)

The detailed research dossier in root `skill.md` preserves the December 3 snapshot. See `docs/VALIDATION.md` for actual local execution records and outstanding verification gaps.
