# Generation length and seed sensitivity: frozen protocol v1

Defined December 4, 2026, after inspecting the three existing pilot protocols and before generating new sensitivity outputs. This is an exploratory computational follow-up, not a preregistered biological validation.

## Fixed scope

Use the existing `sciplex3-rep2-plate-controls240-v1` bundle unchanged: UNC0379 and Sirtinol, each 0.1 and 10 uM, A549 24h, 18,205 genes. All four conditions are retained. Preserve the original training profiles, prior, population-mean control inputs and matching sciplex decoder. Model and tokenizer revision: `6212145e0131d3744171739ea5232afc6aaa7c76`. Prior SHA-256: `65ac4b4e8ff85ac0f1b4372734c09c6d11391f8d6ae89db0480a1643d1b0feef`.

Use seeds **42, 1729, 20261204**, reset immediately before each individual condition generation. Iterate seed-major, then condition ID in sorted order. Earlier pilots seeded once per session; their seed42 outputs are historical references, not expected bitwise matches to this per-condition reseeding design. Do not select seeds or omit conditions using new accuracy outcomes.

Run unquantized BF16 with eager attention and temperature0.7. Preserve the resolved full generation configuration and tokenizer hashes. Use the previously tested Torch2.11.0+cu130 / Transformers5.25.1 stack; stop on incompatible runtime rather than silently changing numerical implementation.

## Coupled token budgets

For each of the 12 condition/seed trajectories, request at most **8,192 new tokens**, with official EOS/turn stopping tokens. Reconstruct the same trajectory's prefixes at **2,048, 4,096 and 8,192 tokens**. Truncate token IDs before decoding text; do not truncate a gene list or reuse a long-output decoder result. Each prefix must independently recompute rank/count features and apply the unchanged explicit `official-last` duplicate policy. Save raw token IDs, decoded text, prompt and diagnostics before reconstruction.

This controls sampling draws within a length comparison. It evaluates prefix-budget sensitivity, not independently launched short-budget runs, and does not estimate shorter-run wall time. A prefix is *terminated* only if a recognized stop token occurs within it; otherwise it is budget-censored. Even termination does not establish biological correctness. If the 8,192-token output is censored, complete-generation accuracy remains unresolved. Never extend only unfavorable or truncated cases adaptively in this protocol.

## Outcomes

For each budget and seed, evaluate all four conditions with the same train-only mean-shift baseline and unchanged metric definitions. Report equal-compound Pearson-change correlation and RMSE differences as joint primary descriptive outcomes. Also report individual conditions, matched pathway-response scores, gene coverage, duplicates, sign conflicts, discarded tokens and termination counts.

Report paired within-trajectory budget differences, and seed mean/SD/range across the three compound-weighted summaries. Seeds describe algorithmic variability; they are not independent compounds, wells or biological replicates. Do not average only favorable seeds, treat 36 prefix outputs as 36 biological validations, or infer significance from n=2 compounds. Do not make an ensemble the primary endpoint.

Assess the prior conclusion using all seed/budget metrics: list whether RMSE gain is favorable (model-minus-baseline <0), unchanged (=0), or unfavorable (>0), together with correlation changes. Do not collapse discordant metrics into a superiority claim. Present complete-output-only summaries, if any, strictly as secondary selected-subset descriptions with denominators; they must not replace the full fixed-condition analysis.

## Integrity and resource stopping

Before upload, write an immutable plan containing all six bundle hashes, the prior hash, the three historical fixture-manifest hashes, the exact condition/seed/budget grid, settings and source-code hashes. Refuse overwrite and verify these inputs at runtime. Existing published results are not rewritten.

Available GPU quota at design: approximately3.17h. Submit one private notebook; load the model once. Stop starting new trajectories after7,200 seconds of generation-loop wall time. A trajectory already started may finish at its fixed token limit. Save each completed case immediately and archive partial output on failure or resource stop. Such a run is an incomplete grid, not a completed sensitivity result; report missing cells explicitly and do not use a favorable completed subset to resolve the conclusion. No automatic precision change, seed reduction, outcome-based retry, paid compute or duplicate submission.

## Sources

- [Official inference guide](https://gemma.ai/models/cellgemma/inference/): BF16 loading, signed residual reconstruction and the8,192-token example, checked December4,2026.
- [Original measured results](REPLICATE_ROBUSTNESS_RESULTS.md): fixed-budget performance and censoring that motivate this analysis.

All exposure, sample-size, assay compatibility and control/plate limitations of the original pilot remain. This experiment does not establish independent chemical OOD performance or any functional/clinical endpoint.
