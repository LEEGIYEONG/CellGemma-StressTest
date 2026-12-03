# Official-input GPU smoke: execution protocol

This companion verifies that the released CellGemma model can execute with BF16 weights and reconstruct a continuous expression response on the available Kaggle runtime. It does not measure prediction accuracy, establish chemical OOD generalization, or use independently held-out treatment outcomes.

## External inputs

All biological/model inputs are read from the official `google/cellgemma-e4b` Hugging Face release at a resolved immutable revision:

- `controls_sample.json`: Tahoe sample control, index 0.
- `decoders/tahoe/config.json` and `model.safetensors`: released numerical reconstruction decoder.
- `decoders/tahoe/mean_delta_global.json`: released average response prior.
- Backbone, tokenizer and model configuration from the same revision.

The drug prompt follows the official Panobinostat 0.5 uM example. These are external HTTPS inputs, rather than a newly uploaded Kaggle dataset. No private expression data or credentials are embedded. The model's released prior is intentionally used here; it is not the study-training-only prior used by the separate StressTest evaluator.

## GPU and numerical policy

1. Probe actual BF16 matmul, scaled-dot-product attention and RMSNorm on every visible CUDA GPU.
2. Record native BF16 capability independently. Native acceleration is not inferred from BF16 tensor allocation or output dtype.
3. Require sufficient estimated aggregate GPU memory and dispatch the model with Accelerate.
4. Load `torch.bfloat16` weights without quantization. Reject CPU/disk weight offload.
5. Use eager attention for compatibility; record this deviation from automatic backend selection.
6. Generate with temperature 0.7, seed 42 and a maximum of 8192 new tokens. Record whether EOS was reached before the cap.
7. Preserve the prompt and raw residual sequence before attempting numerical reconstruction.
8. Reconstruct with the released Tahoe decoder and preserve control, mean-reference, predicted expression and predicted change in the processed expression space.

The original project's native-only preflight remains a conservative route for measured-study work. This separate route was added after the user requested the official BF16 dtype on Kaggle and the actual T4 allocation was inspected. It does not silently change dtype, nor does operation-level success guarantee the entire model will run.

## Outputs and interpretation

`bf16_probe.json`, `input_provenance.json`, `loaded_model.json`, `prompt.txt`, `response.txt`, `official_prediction.npz`, `summary.json`, and an artifact ZIP provide the execution record. `loaded_model.json` records parameter dtype counts and GPU placement. The summary records revision, input hashes, token count, truncation and timing.

Without post-treatment ground truth, do not compute Pearson prediction accuracy from these outputs or present a baseline comparison as validated performance. A complete generation is an execution result. Downstream pathway interpretation remains a hypothesis requiring independent validation.

## Live attempt on December 3, 2026

The side-tab accelerator menu offered T4 x2 and TPU v5e-8. The active notebook is [CellGemma Official BF16 GPU Smoke Retry](https://www.kaggle.com/code/leegiy/cellgemma-official-bf16-gpu-smoke-retry), version 2, private, GPU and Internet enabled. The initially created kernel was cancelled and the observed active retry was followed without launching a duplicate job.

The running retry reported PyTorch 2.11.0+cu130, two Tesla T4 GPUs (compute capability 7.5), `native_bf16=false`, and successful finite BF16 outputs for all three operation probes. The log subsequently reported that official inputs and model weights had loaded and Panobinostat generation had started. Final generation/reconstruction results must be added only after completed outputs are downloaded and inspected.

## Failure diagnosis and recovery

Kaggle subsequently reported `ERROR`. The downloaded traceback identifies a local postprocessing guard: `ValueError: Duplicate or conflicting generated gene: PTPRJ`. The model had already returned and written `response.txt`. `loaded_model.json` records 7,730,531,328 floating-point parameters as `torch.bfloat16`, dispatched to GPUs 0 and 1. The log ends at approximately 1240 seconds; this was a Python parsing exception, not a CUDA OOM or a BF16 operation failure. Package compatibility warnings preceded successful generation and are not the terminal exception.

The response contains 4,096 signed entries, 3,488 unique genes, 608 same-sign repeated occurrences, and no cross-sign conflicts. The official inference example preserves repeated entries when forming directional lists; it does not raise this guard. The project now offers explicit `duplicate_policy="official-last"` for the official smoke route, preserving list ranks/counts and using the last decoded residual for each gene. The study evaluator's strict default remains unchanged. Repeats are audited rather than silently removed or summed.

`scripts/recover_official_smoke.py` reconstructed the saved response on CPU without reloading or rerunning the backbone. Four small official input/decoder files were retrieved at revision `6212145e0131d3744171739ea5232afc6aaa7c76` and checked against the original execution's input hashes. Recovery produced finite nonnegative expression for 19,720 assay genes, with zero discarded tokens. Artifacts are in ignored `runs/official-bf16-cpu-recovery/`, including `official_prediction.npz`, `gene_changes.csv`, `duplicate_audit.json` and `recovery_summary.json`.

The failed version did not save generated token IDs or EOS/cap metadata. Exactly 4,096 signed entries under an 8,192-token budget suggest possible cap truncation, but termination cannot be certified from decoded text alone. Recovery does not establish a full EOS-terminated prediction or biological accuracy. Future smoke runs persist `generation.json` and a duplicate audit before decoder work, so later postprocessing errors do not erase generation metadata.

Sources: [official inference guide](https://gemma.ai/models/cellgemma/inference/), [official release](https://huggingface.co/google/cellgemma-e4b), and actual Kaggle execution logs. The original strict preflight's rejection of non-native devices was a project policy, not a requirement stated by the official model guide.
