# Fixed generation budget and seed sensitivity

Actual BF16 output pinned to Kaggle `leegiy/cellgemma-generation-sensitivity`, version2. All executable cells match the submitted retry source. All12 trajectories /36 prefixes completed;8/12 trajectories terminated by8192tokens. The remaining4 are budget-censored.

See [results and limitations](../../docs/GENERATION_SENSITIVITY_RESULTS.md), [frozen protocol](../../docs/GENERATION_SENSITIVITY_PROTOCOL.md) and [execution amendment](../../docs/GENERATION_SENSITIVITY_EXECUTION.md). All seed/budget combinations are reported; seeds are computational samples, not independent biological replicates.

The artifact archive preserves raw token IDs/text/prompts, prefix predictions/diagnostics, nine per-seed/budget evaluations, runtime and plan. It contains no checkpoint weights, full original dataset or credentials. Inputs are the unchanged [rep2 controls240 bundle](../sciplex3-rep2-controls240/); data attribution and upstream CC BY4.0/CC0 terms remain [as documented](../sciplex3-pilot-v1/ATTRIBUTION.md).

To independently verify, extract the archive to a fresh directory, obtain the pinned tokenizer JSON and matching sciplex decoder, and run `scripts/verify_generation_sensitivity.py --source EXTRACTED --output runs/check-sensitivity`. The script requires the original bundle and the pinned resources; it independently decodes all tokens, reconstructs all prefixes and recalculates scores. To regenerate the analysis tables, run `scripts/analyze_generation_sensitivity.py --source EXTRACTED --output runs/analysis-sensitivity`.

`verification.json` records numerical checks; these validate computational reproducibility, not biological correctness. Do not interpret the36 prefixes as36 independent biological validations or replace full-grid metrics with favorable completed subsets.
