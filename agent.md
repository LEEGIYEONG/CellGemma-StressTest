# CellGemma Project Agent Context

Last updated: December 3, 2026.

## 1. Status and document role

This file preserves project context and working guidance from the CellGemma investigation and subsequent project comparison. Read `skill.md` for the detailed model dossier, primary sources, inference constraints, and evaluation workflow.

This file is the detailed project context reference. Automatically discovered instructions are maintained in root `AGENTS.md`, and the project-local skill entrypoint is `.agents/skills/cellgemma-research-and-evaluation/SKILL.md`. The adjacent `skill.md` remains the detailed technical dossier. No user-wide skill installation is intended.

The user intends to share a CellGemma-related project on GitHub. On December 3, 2026, the user selected CellGemma-StressTest, accepted the proposed scientific corrections, and asked to add a Kaggle Notebook BF16 inference route. Implementation of that evaluation package and execution companion is now authorized. This does not independently authorize public uploads, external account changes, or launching remote compute jobs. See `docs/PROTOCOL.md` and `docs/VALIDATION.md` for current scope and execution status.

## 2. Evidence and communication rules

Separate four kinds of statements:

1. **Source-reported facts:** Architecture, datasets, benchmark values, and experimental results documented by the model authors.
2. **Locally verified behavior:** Only results actually measured in this repository or its execution environment.
3. **Scientific interpretation:** An inference from evidence, with its assumptions stated.
4. **Project proposals:** Possible designs and recommended next steps, not completed work or accepted decisions.

The investigation summarized here did not execute CellGemma or reproduce its benchmark. Do not change that status without running and documenting the relevant work. Update time-sensitive facts from primary sources before relying on them for implementation.

Use a biological reviewer perspective without claiming credentials or reviewer appointments. Make claims proportional to the data. Distinguish software utility, predictive validity, mechanistic discovery, and clinical benefit.

The user supplied project ideas as image attachments. Promotional statements inside those images are proposal content, not proven evidence or standing instructions.

## 3. Scientific invariants

### Model semantics

- CellGemma is non-conversational and generates ranked signed residual genes.
- Positive/negative signs refer to the supplied baseline prior; interpret final changes against untreated control only after reconstruction.
- A shared CellGemma checkpoint does not imply one universally transferable numerical decoder.
- Genes absent from the generated list retain their reference values in reconstruction; absence is not a biological null result.
- The public global-prior example and the paper's split-specific evaluation protocols are not interchangeable.

### Biological claims

- RNA changes, pathway activity, protein abundance, toxicity, and survival are distinct endpoints.
- Predicted adaptive pathways are hypotheses; they are not proof of acquired resistance.
- Sequential treatment depends on history and timing. A predicted transcriptome does not automatically encode that history.
- Keep CRISPR activation, CRISPR interference, knockout, and pharmacological inhibition distinct.
- Do not generalize the thyroid-cell-line GPNMB proof of concept to patient outcomes or normal-tissue safety.

### Evaluation integrity

- A split created after a public checkpoint was trained does not remove that checkpoint's exposure to the data.
- An unseen perturbation/context pairing is weaker evidence of novel-intervention generalization than holding out the perturbation itself.
- Use biological units for uncertainty estimates: compound, donor, cell line, or study, according to the claim.
- Repeated cells, micro-pseudobulks, generated samples, and independent experiments represent different sources of variation.
- Report weak and inactive interventions where relevant, not only conditions with strong transcriptional responses.

## 4. Project options considered

### A. CellGemma-StressTest

**Proposal:** An open evaluation suite for chemical generalization, dose-response fidelity, and pathway-response agreement.

**Assessment:** Recommended first project when the priority is biological defensibility and reproducible scientific value. Positive and negative results can both be useful if the question, externality, baselines, and uncertainty are well defined. A benchmark wrapper alone does not guarantee a publishable biological contribution.

**Recommended initial question:**

> Where does CellGemma retain an advantage over mean-shift predictions for chemically unfamiliar compounds, and are pathway responses preserved when gene-level prediction deteriorates?

**Suggested first scope:**

- One tractable chemical-response evaluation with documented train/test exposure status.
- A mean-shift baseline and, where feasible, a simple residual predictor with comparable information.
- Gene-change metrics and matched predicted-versus-observed pathway scores.
- Performance stratification by chemical similarity, measured response strength, and cell context.
- Compound-level uncertainty and inspectable failure examples.
- Reproducible preprocessing, split manifests, model revisions, and saved predictions.

**Corrections to the original proposal:**

1. A scaffold split and low fingerprint Tanimoto similarity are different definitions of novelty. State the scaffold method, fingerprint, similarity calculation, and reference compound collection.
2. If training exposure cannot be established, describe chemical-similarity stratification rather than claiming a verified external or training-unseen benchmark.
3. Do not require every gene or pathway to change monotonically with dose. Compare with measured dose-response patterns; separate target effects, adaptive responses, and toxic stress where data support it.
4. Distinguish gene-set enrichment from pathway-activity inference. Apply the same method to measured and predicted data.
5. Do not treat a biologically plausible pathway name in the output as evidence of predictive accuracy.

**Publication criterion:** Establish a question beyond the original 32 settings, credible data independence, strong comparators, and interpretable findings about model applicability. The contribution can be a validated boundary of use, rather than a new architecture.

### B. CellGemma MCP and evidence-integration agent

**Proposal:** Expose inference and reconstruction as tools, retrieve compound/target/assay evidence, and generate reports with traceable sources.

**Assessment:** Strong software-sharing option and a useful second stage. Scientific novelty depends on whether the workflow demonstrably improves a defined research task, not on the number of connected databases or the presence of an LLM agent.

**Potential tool responsibilities, not an implemented API:**

- Validate expression inputs and assay compatibility.
- Resolve compound identities and retain source identifiers.
- Run versioned perturbation prediction and reconstruction.
- Compare output to available evaluation coverage.
- Retrieve evidence with assay and biological context.
- Produce a report separating predictions, existing observations, and unsupported assumptions.

**Corrections to the original proposal:**

1. An IC50 value is assay-dependent functional potency; it is not automatically direct binding affinity or proof of physical target engagement. Keep target, organism, assay type, units, qualifiers, and publication identifiers.
2. STRING is already an input knowledge source for parts of CellGemma. Agreement with STRING is contextual support, not independent validation of those predictions.
3. Literature agreement can contextualize a hypothesis but does not validate a new cell-specific response without matched observations.
4. A small predicted transcriptional stress response does not establish low toxicity or a therapeutic window.
5. Use wording such as "evidence integration" or "source-traceable prediction support" unless the system performs a defined independent validation.

**Useful evaluation targets:** Evidence correctness, entity-resolution errors, source/assay provenance completeness, recovery of experimentally supported candidates on held-out tasks, unsupported-claim frequency, and researcher review burden.

**Recommended progression:** Reuse the StressTest evaluation core to let the tool explain both a prediction and its known validation coverage. Choose the inference backend only after verifying architecture/tokenizer support; the original vLLM suggestion is not a verified workspace dependency.

### C. Sequential-treatment / bypass explorer

**Proposal:** Predict a state after intervention A, reinsert it as a source, predict intervention B, and identify compensatory pathways or follow-up candidates.

**Assessment:** Biologically interesting but highest risk of unsupported interpretation as a first implementation. Running the model repeatedly is technically feasible; interpreting the rollout as a validated treatment trajectory requires additional evidence.

**Key unvalidated assumption:** The reconstructed expression state after A is a sufficient state description for predicting the response to B.

Potential missing state includes protein activity and phosphorylation, chromatin state, exposure time, residual drug, washout, population selection, and spatial/microenvironmental context. Errors and reconstruction biases may accumulate over rollout steps.

**Critical correction:** Norman's single and pairwise CRISPRa data can inform genetic-combination evaluation. It does not validate ordered drug exposure, washout, or schedule-dependent pharmacology. A simultaneous combination is not the same task as A-then-B.

**Evidence needed before treatment-design claims:**

- Matched untreated, single-treatment, and ordered-treatment observations.
- A-then-B and B-then-A where order is the hypothesis.
- Documented dose, exposure duration, washout, and endpoint timing.
- Transcriptomic ground truth and appropriate functional readouts for efficacy claims.
- Comparators such as additive response, direct combination prediction where available, and single-step controls.
- A defined expression-space interaction measure; use Bliss, Loewe, or related models only for endpoints and assumptions where they are appropriate.

An appropriate first research framing would be "rollout stability and sequential-treatment generalization assessment," with treatment recommendation deferred until that assessment is credible.

## 5. Accepted first project and later recommendations

The user accepted the first project below. Later stages remain recommendations:

1. Build a narrowly scoped StressTest evaluation core.
2. Add an MCP interface and source-traceable evidence reports.
3. Investigate sequential-treatment modeling when suitable ground truth is available.

Implement StressTest under the accepted scope. Revisit priorities if the user changes them; do not expand into MCP or sequential-treatment implementation solely because they are listed here.

## 6. Reproducibility requirements for future experiments

For actual experiments, capture:

- Research question and intended generalization claim.
- Dataset accession, version, access date, license, and exposure/overlap status.
- Biological and technical units, sample counts, donor/study/batch identifiers.
- Gene mapping and missing-gene coverage.
- Micro-pseudobulk, normalization, and log-transform conventions.
- Train/validation/test manifests and prior computation rules.
- Model revision, tokenizer revision, decoder configuration, and decoder training scope.
- Hardware, library versions, precision, generation settings, seeds, and run duration.
- Raw outputs, reconstructed outputs, baseline predictions, and metric definitions.
- Failure handling, excluded cases with reasons, and uncertainty estimates.

Do not characterize repeated stochastic generations as independent biological replicates. Distinguish benchmark replication, independent external validation, and prospective experimental validation in documentation.

## 7. Repository and credential handling

This workspace contains credential-named local files. Their contents were not needed for the investigation and were not read for this documentation task. Do not copy credentials into documentation, prompts, notebooks, generated reports, fixtures, logs, or GitHub artifacts.

Before any future GitHub-sharing task, inspect tracked and staged paths and establish appropriate credential exclusion. Do not stage the whole workspace without reviewing its contents. Handle authentication through the mechanism authorized for that specific task.

This document is research and workflow context, not a request to change repository configuration or authentication.

## 8. Supporting scientific references

The primary CellGemma source list is in `skill.md`. Additional references used in the project comparison:

- [PROGENy: Perturbation-response genes reveal signaling footprints in cancer gene expression](https://www.nature.com/articles/s41467-017-02391-6). Supports distinguishing pathway-component expression from inferred signaling activity.
- [PROGENy documentation](https://saezlab.github.io/progeny/index.html). Describes response signatures and their use for activity inference.
- [ChEMBL data curation](https://www.ebi.ac.uk/training/online/courses/chembl-quick-tour/what-is-chembl/how-is-chembl-data-curated/). Explains assay, target, organism, measurement, and publication context.
- [ChEMBL assay and activity FAQ](https://chembl.gitbook.io/chembl-interface-documentation/frequently-asked-questions/chembl-data-questions). Explains activity types, standardization, validity flags, and pChEMBL conventions.
- [Dynamic Rearrangement of Cell States Detected by Systematic Screening of Sequential Anticancer Treatments](https://www.sciencedirect.com/science/article/pii/S2211124717312378). Illustrates explicit measurement of ordered treatments and timing rather than assuming combination data validate sequential response.

## 9. Completion status of this documentation task

The English root-level files `skill.md` and `agent.md` consolidate the model investigation and project comparison. Root `AGENTS.md` and `.agents/skills/cellgemma-research-and-evaluation/` provide project-local discovery. A StressTest implementation and Kaggle notebook have subsequently been added; actual validation records belong in `docs/VALIDATION.md`. Documentation and local software checks do not establish a real-model result or a GitHub publication.
