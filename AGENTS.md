# CellGemma Project Instructions

These instructions apply to this project directory and its descendants. They do not install user-wide configuration or apply to unrelated projects.

## Project context

The user selected CellGemma-StressTest with the proposed scientific corrections on December 3, 2026, and requested a Kaggle Notebook path for BF16 inference. The active scope is the reproducible evaluation package, reporting, and guarded Kaggle/local-checkpoint inference companion. MCP evidence integration and sequential-treatment modeling remain possible later work. Follow the user's current instructions when scope or priorities change.

Read [agent.md](agent.md) when planning biological research, evaluating project options, implementing CellGemma workflows, or preparing scientific claims. Read the relevant sections of [skill.md](skill.md) for detailed model facts, sources, inference requirements, and benchmark definitions. Simple unrelated maintenance does not require loading both documents.

## Project-local skill

The repository skill is [cellgemma-research-and-evaluation](.agents/skills/cellgemma-research-and-evaluation/SKILL.md). Use it for CellGemma research, compatible inference preparation, perturbation-response evaluation, and scientific interpretation. It may be invoked explicitly as `$cellgemma-research-and-evaluation` and permits implicit invocation for matching requests.

Keep this skill under this project's `.agents/skills/`; do not install it in user-wide skill directories unless requested. The detailed research dossier remains in root `skill.md` to avoid maintaining duplicate technical facts.

## Scientific requirements

- Separate author-reported results, locally reproduced results, scientific interpretations, and proposals.
- Do not claim a benchmark was reproduced or inference was tested unless it actually ran and its configuration and results were recorded.
- Interpret signed gene outputs relative to the supplied reference prior. They are not automatically changes relative to untreated controls.
- Match the ExpressionDecoder, normalization, gene mapping, and training-derived priors to the assay and evaluation protocol.
- Distinguish transcription, inferred pathway activity, protein effects, viability, toxicity, and clinical benefit.
- Do not call database agreement independent validation when the same source informed model inputs.
- Do not infer validated sequential-treatment dynamics from repeated single-step prediction or from simultaneous genetic-combination data.
- Match split design and uncertainty estimates to the biological generalization claim. Check training exposure before describing data as external or unseen.

## Reproducibility and source maintenance

Refresh time-sensitive implementation details from official sources before use. Treat `skill.md` as a dated research snapshot. Record model and tokenizer revisions, decoder identity, preprocessing, split manifests, generation settings, and metric definitions for actual experiments. Update the dossier when a verified finding changes it; keep recommendations distinct from accepted decisions.

## Credentials and publication

Keep local credentials out of code, notebooks, documentation, logs, fixtures, and published artifacts. Do not read credential files for research or documentation tasks that do not need authentication. Before staging or publishing, inspect the exact files included and exclude secrets. This instruction does not itself authorize publication or external account changes.
