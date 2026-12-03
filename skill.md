---
name: cellgemma-research-and-evaluation
description: Analyze CellGemma, prepare compatible inference inputs, and design biologically defensible perturbation-response evaluations using official model documentation and the technical report.
---

# CellGemma Research and Evaluation Skill

Research snapshot: December 3, 2026. This document preserves the investigation performed in this chat. Technical details and results below are reported by the model authors unless explicitly labeled as interpretation or a proposed workflow. No local inference, benchmark reproduction, or experimental validation was performed during that investigation.

This root-level file is the detailed research dossier for the project-local skill registered at `.agents/skills/cellgemma-research-and-evaluation/SKILL.md`. Read `agent.md` for project context and interpretation rules. Root `AGENTS.md` supplies automatically discovered project instructions. The skill is scoped to this repository; no user-wide installation is intended.

## 1. Purpose and scope

Use this skill to explain CellGemma, assess its suitability for a biological research question, prepare an inference or evaluation workflow, or interpret model outputs. Distinguish transcriptional prediction from therapeutic efficacy, mechanistic proof, and clinical utility.

CellGemma is a non-conversational autoregressive model for predicting transcriptional responses to chemical, genetic, cytokine, and clinical perturbations. Its direct output is a ranked sequence of signed residual genes. Continuous post-perturbation expression requires an additional dataset-specific ExpressionDecoder.

It is useful for prioritizing experimental hypotheses, including compound screens, genetic target screens, pathway-response exploration, and research on generalization across conditions. Its published evidence does not establish a general simulator of cellular dynamics or a validated sequential-treatment engine.

## 2. Authoritative sources

Consult these primary sources when refreshing this snapshot:

1. [Launch announcement, December 1, 2026](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/cellgemma/)
2. [Hugging Face model card and weights](https://huggingface.co/google/cellgemma-e4b)
3. [Technical report: Predicting Transcriptional Responses to Diverse Perturbations with CellGemma](https://storage.googleapis.com/deepmind-media/gemma/cellgemma-report.pdf)
4. [DeepMind model overview](https://deepmind.google/models/gemma/cellgemma/)
5. [Official model documentation](https://gemma.ai/models/cellgemma/model-card/)
6. [Official inference guide](https://gemma.ai/models/cellgemma/inference/)
7. [Official Colab notebook](https://colab.research.google.com/github/google-gemma/docs/blob/main/docs/notebooks/cellgemma-inference.ipynb)
8. [Released repository files](https://huggingface.co/google/cellgemma-e4b/tree/main)

Use the technical report's Methods and supplementary tables for evaluation definitions, priors, ablations, and split design. Use the inference guide and current repository files for executable loading and preprocessing details. A launch-blog summary is insufficient to establish benchmark semantics or runtime support.

## 3. Architecture and representation

| Property | Reported value |
| --- | --- |
| Backbone | Gemma 4 E4B, dense decoder-only Transformer |
| Effective parameters | Approximately 4.5 billion |
| Total parameters | Approximately 8 billion including embeddings |
| Layers | 42 |
| Context length | 16K tokens |
| Local sliding window | 512 tokens |
| Attention layout | Local and global attention interleaved at a 5:1 ratio |
| Vocabulary | Approximately 282K tokens |
| Added gene vocabulary | 19,881 canonical protein-coding gene tokens |
| Direct modality | Text, including serialized expression ranks and perturbation descriptors |
| Direct output | Ranked signed residual genes |

E4B uses Per-Layer Embeddings (PLE). Effective parameter count is not total stored weight count and should not be used alone to estimate memory. The model also inherits local/global attention, proportional RoPE on global layers, and associated Gemma 4 architectural features. See report M.1.2 and the model card.

### Cell sentences

For a processed control profile, select genes with expression greater than zero, sort by descending expression, and serialize the top 1,000 as space-separated gene symbols. This is a rank representation, not a vector of explicit numeric counts. It preserves relative ordering while discarding much absolute magnitude information from the language-model input.

Dedicated gene tokens reduce fragmentation of gene symbols and improve sequence efficiency. Genes outside the extended vocabulary may fall back to the base tokenizer; that does not establish validated coverage for those genes.

### Perturbation descriptors

- Small molecules: drug name, SMILES, concentration, and explicit concentration units.
- Genetic interventions: intervention type and target, with the released knowledge-graph sentence where applicable. Preserve activation versus knockdown semantics.
- Cytokines: canonical ligand gene identity and associated knowledge-graph context.
- Clinical interventions: the treatment description supported by the training format.
- Combinations: explicit constituent interventions; do not silently replace a combination with an unrelated single-target descriptor.

For gene-defined interventions, the report constructs STRING-derived context from the top 20 interaction partners and relationships among them, under a 500-word budget. High-confidence interactions are preferred, with a lower-confidence fallback for sparsely annotated targets. This supplies prior biological knowledge; it is not independent experimental evidence for a prediction.

## 4. Residual prediction and baseline priors

The conceptual prediction is:

```text
reference_expression = max(0, control_expression + training_derived_mean_shift)
predicted_expression = reference_expression + predicted_residual
```

The residual is relative to the reference expression, not necessarily relative to the untreated control. For example, a positive residual can mean less downregulation than the mean response, while the final expression is still below control.

The report describes several priors:

| Prior | Meaning | Relevant availability condition |
| --- | --- | --- |
| Perturbation-specific | Mean response to a perturbation across observed contexts | The perturbation was observed in training |
| Context-specific | Mean response of a cellular context across observed interventions | The context has suitable training observations |
| Global | Dataset-wide mean shift across observed condition pairs | A compatible training-derived global estimate exists |
| Additive combination | Sum of constituent single-intervention shifts | Constituents were measured individually in training |
| Zero shift | Control-only reference | Used when the selected formulation does not supply a mean shift |

Priors must be computed from the permitted training partition. Test treatment outcomes cannot be used to construct an inference prior. The report uses split-dependent prior selection; the public getting-started example uses a global-mean formulation. Reproducing that example is not sufficient to claim reproduction of every reported benchmark setting.

### Signed output sequences

The model generates genes prefixed by `+` or `-`, ordered within the response representation by residual magnitude. The report interleaves positive and negative ranked genes and appends remaining genes when one direction is exhausted. Preserve directional rank order for reconstruction.

An omitted gene receives zero reconstructed residual and therefore retains its reference expression. Omission does not prove biological inactivity or a statistically insignificant response.

## 5. ExpressionDecoder

The reconstruction decoder converts signed gene ranks into continuous residual changes. It is a small MLP rather than a second general language model.

Reported inputs per generated gene are:

- Four sequence features: direction, rank, number of upregulated genes, and number of downregulated genes.
- An eight-dimensional conditioning-task encoding.
- One scalar reference expression value, giving 13 input dimensions in total.

The report specifies BatchNorm, three hidden layers of 32 units, ReLU activations, and a scalar output. A bounded exponential transformation limits negative changes so reconstructed expression stays non-negative. The training objective is asymmetric MSE with an overprediction penalty of 50. These choices are relevant to magnitude calibration and conservative effect estimates.

Decoders are dataset-specific, including cell-line-specific decoders within the Nadig/Replogle screens. The model card explicitly advises retraining a decoder on matched data when moving to an assay with incompatible technology or normalization.

Do not assume a decoder trained for bulk L1000 is interchangeable with one trained on single-cell drug data. Do not assume that a small decoder removes the need for assay-specific calibration.

The released model-card example labels `predicted_expression - control_expression` as an LFC output in its processed expression space. Document the exact transformation and subtraction convention; do not silently present it as a log2 ratio of raw counts.

## 6. Training data and preprocessing

The report describes approximately 564 million single-cell and bulk profiles represented by approximately 500 billion tokens. This includes foundational biological training and perturbation fine-tuning; it is not a count of independent matched treatment experiments.

The perturbation corpus spans 15,905 interventions, 235 cell lines, and 20 tissue lineages. The training curriculum includes continued pretraining on non-perturbed atlases and biological text, followed by supervised perturbation training with next-token loss on target sequences and masked prompt tokens.

| Category | Sources |
| --- | --- |
| Foundational expression data | CZ CELLxGENE/Human Cell Atlas and scBaseCount |
| Biological text | WikiCrow gene-function summaries |
| Chemical perturbations | Tahoe-100M, EmeraldBay, SciPlex 3, LINCS L1000 |
| Genetic perturbations | Nadig/Replogle, Virtual Cell Challenge, Norman |
| Cytokine responses | Parse PBMC and Dong PBMC |
| Clinical tumor cohorts | TISCH2 |

The report's curriculum figure gives approximately 445 million continued-pretraining cell sentences and 118 million perturbation profiles. Rounded counts should not be treated as an exact accounting identity.

### Preprocessing invariants

1. Map identifiers and aliases to canonical uppercase HGNC protein-coding symbols.
2. Validate gene alignment before combining matrices or loading decoder priors.
3. Apply the dataset-appropriate micro-pseudobulk procedure when reproducing the published pipeline.
4. Use the correct library-size normalization target and `log1p` convention.
5. Serialize positive expressed genes by descending expression.
6. Keep preprocessing metadata with each prediction and evaluation artifact.

The reported micro-pseudobulks aggregate approximately 3-20 cells depending on the dataset. Normalization targets vary substantially across assays. A universal normalization target should not be substituted without evaluating the resulting distribution shift.

Optimal transport is used to pair treated and control profiles for training targets. At evaluation, predictions receive controls and training-derived priors, while metrics compare condition-level means or unordered populations. The authors argue this avoids outcome leakage through pairings and report similar held-out accuracy with random pairing. This is an authors' methodological claim, not an independently reproduced finding here.

Some datasets apply response-strength filters. Analyze whether evaluation favors transcriptionally responsive conditions before generalizing results to inactive treatments or weak effects.

## 7. Benchmark interpretation

The benchmark covers 10 perturbation datasets and 32 held-out settings across new perturbations, mechanisms of action, cell lines, donors, cell types, combinations, and clinical cohorts.

The report synchronizes held-out entities across co-trained datasets to reduce leakage. It also reports a January 2025 base-model pretraining cutoff and n-gram overlap checks. These checks support the authors' contamination analysis; they do not make every newly assembled public dataset an independent external validation set.

### Key aggregate results

| Method | Pearson-delta Normalized Recovery | Supported settings |
| --- | --- | --- |
| CellGemma | 0.489 | 32 |
| Mean-shift baseline | 0.327 | 32 |
| TxPert | 0.308 | 30 |

Normalized Recovery rescales performance between an unperturbed-control reference and an empirical split-half replicate ceiling, then averages across applicable settings. A value of 0.489 is not 48.9% prediction accuracy, is not automatically an R-squared value, and does not establish recovery of every biological mechanism.

The difference from mean shift is 0.162, or 16.2 percentage points on this normalized scale. The relative increase is approximately 49.5%. Keep absolute and relative improvements separate.

Benchmark Score averages raw scores across all 32 settings and assigns zero to unsupported settings. It measures coverage together with predictive performance. For metrics with non-zero chance levels, such as ROC-AUC, this can penalize unsupported settings more than random guessing. Compare common supported splits as well as overall coverage.

### Selected raw Pearson-delta results

These are reported model-card means; consult the source for uncertainty estimates and exact split definitions.

| Dataset and setting | CellGemma | Mean shift |
| --- | --- | --- |
| Tahoe, unseen drug | 0.56 | 0.26 |
| Tahoe, unseen mechanism | 0.56 | 0.30 |
| EmeraldBay, unseen drug | 0.25 | 0.05 |
| L1000, unseen cell line | 0.15 | 0.13 |
| VCC, unseen genetic perturbation | 0.16 | 0.11 |
| Norman, both genes unseen | 0.55 | 0.48 |
| TISCH, cross-study | 0.28 | 0.05 |

The authors report improvement over mean shift in all 32 Pearson-delta settings. This does not mean equally strong absolute performance, statistical significance in every pairwise comparison, or superiority on every evaluation metric.

Across a 19-metric suite, CellGemma leads the stated aggregate comparisons on 13 metrics, including major magnitude, directional, top-gene, and distributional measures. It does not lead every broad ranking metric. Sparse/truncated sequence outputs create limitations for genome-wide ranking, including ROC-AUC and PR-AUC.

### Ablations and data-scaling evidence

Report A.3.2 compares CellGemma with an MLP given residual priors. The MLP's average raw Pearson delta improves from 0.164 to 0.352 when given residual inputs; CellGemma reaches 0.426. Thus, the task formulation contributes materially, and the autoregressive model adds further improvement within this experiment.

The report also evaluates STRING conditioning and asymmetric decoder loss. Data-scaling experiments suggest that intervention/context diversity matters more than increasing observations of existing conditions within the studied regime. Avoid presenting that as a universal law or as a model-parameter scaling study.

## 8. Prospective biological validation

The reported proof of concept targets GPNMB expression in thyroid carcinoma lines with low or undetectable baseline antigen. Virtual gene-knockdown and 15,000-compound screens were combined to prioritize experimental candidates.

- NVP-BHG712 increased surface GPNMB across the three tested thyroid lines and enhanced GPNMB CAR T-cell killing in B-CPAP and IHH-4.
- Marimastat and DMH-1 showed selective effects in B-CPAP.
- Effects varied by cell line.

This provides stronger evidence than an in-silico benchmark alone because prospective candidates were tested with protein and functional readouts. It does not establish patient benefit, normal-tissue safety, or a clinically effective regimen. The report explicitly leaves questions about mechanism, healthy tissue effects, and therapeutic window unresolved.

## 9. Practical inference workflow

Before implementation, refresh the official inference guide and resolve actual library/model compatibility. The snapshot lists Transformers, PyTorch, Accelerate, Safetensors, and huggingface_hub. Record tested versions rather than inventing a version pin.

The official guide reports roughly 18 GB VRAM for full BF16 inference. It offers 4-bit loading for smaller GPUs but states that quantized accuracy has not been formally benchmarked. This is not a measured throughput guarantee for this workspace or a maximum-batch specification.

For a reproducible run:

1. Pin the model revision and identify the exact decoder and prior files.
2. Validate control data, gene alignment, and preprocessing compatibility.
3. Load the matching decoder configuration and `mean_delta_global.json` or other supported prior.
4. Build the task-specific prompt and rank-ordered control/reference sequences.
5. Follow the documented Gemma turn format without duplicating the BOS token.
6. Use the official example as the starting configuration: sampling enabled, temperature 0.7, and `max_new_tokens=8192`, subject to total context limits.
7. Preserve raw output and directional gene ranks; validate unknown, duplicate, or conflicting tokens before reconstruction.
8. Reconstruct expression with the matching decoder and save provenance.
9. Evaluate repeated generations when downstream candidate ordering is sensitive to sampling.

Do not add a conversational system prompt, thinking token, or free-form question and assume equivalent behavior. Do not assume the Hub's generic serving snippets establish full compatibility of every backend with this architecture, tokenizer, and reconstruction pipeline.

## 10. Evaluation workflow and reporting

Define the intended generalization claim before selecting data or splitting observations. An unseen drug/context pair, unseen compound, unseen scaffold, unseen mechanism, and unseen assay are different claims.

- Establish mean-shift and suitable simple baselines using the same admissible information.
- Fit priors, calibration, and preprocessing decisions on permitted training data.
- Keep compound identities, related structures, contexts, donors, and study batches aligned with the claim.
- Evaluate expression-change prediction, not only absolute-expression correlation dominated by baseline identity.
- Compare predicted and observed pathway responses with the same analysis procedure.
- Retain negative results and characterize weak-response conditions.
- Quantify uncertainty at the appropriate biological unit, such as compound or donor; do not count many cells as independent tests of new-drug generalization.
- Record decoder compatibility and report sampling variability separately from biological variability.

Use explicit evidence labels in reports: author-reported, independently reproduced, external experimental evidence, and proposed interpretation. Store source URLs, access dates, model/data revisions, preprocessing, split manifests, and metric definitions with results.

## 11. Scientific interpretation boundaries

- Transcript abundance is not a direct measurement of protein activity, surface protein abundance, viability, or toxicity.
- A pathway enrichment result is not automatically a measurement of pathway activation.
- A model-generated change is not a causal mechanism.
- Database agreement is not independent validation when the same knowledge source informed model inputs.
- Combination perturbations do not validate sequential treatment schedules.
- Reusing a predicted state as the next source introduces a new, unvalidated modeling assumption.
- Research outputs should not be presented as validated clinical recommendations; the model card specifies research use and excludes clinical diagnosis or patient-care decisions.

## 12. Known gaps from this investigation

At the original research-snapshot stage, no local inference, external benchmark, MCP implementation, or new wet-lab result was tested. The user subsequently selected CellGemma-StressTest and requested a Kaggle BF16 companion. Local software verification and current runtime checks are recorded in `docs/VALIDATION.md`; they do not establish a real-model benchmark. Exact external dataset availability, contamination status, redistribution permissions, and decoder transfer remain data-selection milestones. Keep later verified implementation findings distinct from this author-reported model dossier.
