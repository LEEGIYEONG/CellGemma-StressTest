---
name: cellgemma-research-and-evaluation
description: Research CellGemma, prepare assay-compatible inference, and evaluate perturbation-response predictions with biologically defensible baselines and interpretations. Use for CellGemma-specific work in this project.
---

# CellGemma Research and Evaluation

This is a project-local skill. Its research snapshot and sources are maintained in [the root research dossier](../../../skill.md); project context and proposal assessments are in [agent.md](../../../agent.md). Resolve these relative paths from this skill directory. Do not interpret the dossier's historical status as an assertion about later work.

## Choose the relevant reference sections

Read only the sections needed for the current task:

| Task | Root `skill.md` sections |
| --- | --- |
| Explain or assess the model | 1-4, 7-8, 11-12 |
| Prepare or implement inference | 3-6, 9, 11 |
| Design an evaluation or stress test | 4-7, 10-12 |
| Interpret biological results | 4-5, 7-8, 10-11 |
| Compare project directions or MCP evidence design | Relevant model sections plus root `agent.md` sections 3-6 |

Consult the primary source links in dossier section 2 when verifying current behavior. The technical report governs paper-specific methods and metrics; current official inference documentation and repository files govern implementation compatibility.

## Preserve the model's semantics

CellGemma predicts a signed ranked residual sequence relative to a reference expression profile. Continuous expression is reconstructed with a dataset-specific ExpressionDecoder. A positive residual is not necessarily an increase from untreated control, and omitted genes retain the reference value.

Before inference, establish compatible gene identifiers, micro-pseudobulk and normalization conventions, the appropriate decoder, and an admissible training-derived prior. Preserve intervention type, units, prompt structure, and directional rank ordering. Distinguish a successful public-example run from replication of the paper's split-dependent protocols.

## Make the evaluation claim explicit

Define what is unseen: a perturbation/context pair, compound, chemical scaffold, mechanism, donor, cell context, study, or assay. Verify training exposure where possible. A post-hoc split of already-seen data is not a new unseen-data benchmark.

Use mean-shift and suitable simple comparators with the same available information. Keep prior estimation and calibration out of test outcomes. Evaluate expression changes and matched measured-versus-predicted pathway responses. Quantify uncertainty at the biological unit appropriate to the claim; do not treat many cells or stochastic samples as independent compound validations.

Do not impose universal gene-level dose monotonicity. Do not use combination datasets as proof of sequential-treatment fidelity. Preserve negative and weak-response results when they matter to the intended use.

## Interpret evidence conservatively

Separate RNA predictions, pathway inference, protein effects, functional endpoints, and clinical outcomes. STRING support is not independent validation when STRING context was supplied to the model. IC50 values need assay, target, organism, unit, and source context; they are not automatically binding measurements.

Explain Normalized Recovery and Benchmark Score using their original definitions. The reported 0.489 recovery is not prediction accuracy or automatically an R-squared value. Compare shared supported settings as well as coverage, and distinguish reported results from local measurements.

## Deliver reviewable work

For research, provide source-linked findings and state unresolved assumptions. For experiments, preserve model revisions, decoder/configuration, preprocessing, splits, sampling settings, outputs, baseline predictions, and metric definitions. For implementation, verify the actual backend rather than relying on generic model-host serving snippets.

Update root `skill.md` for maintained technical facts and root `agent.md` for project context. Keep this entrypoint focused on routing and decision rules rather than copying the dossier. Follow the user's current task; this skill does not select a project or authorize additional external actions.
