# Kaggle BF16 inference companion

## Uploaded private kernel

On December 3, 2026, the user explicitly requested a direct push. Version 1 was uploaded to [leegiy/cellgemma-stresstest-bf16-companion](https://www.kaggle.com/code/leegiy/cellgemma-stresstest-bf16-companion) as a **private** notebook. Kaggle reported `COMPLETE` for its default CPU synthetic check. Downloaded outputs confirm 24 synthetic test conditions and 8 synthetic test compounds. This is not a real-model BF16 result.

The pushed edition embeds an allowlisted source archive with checksum verification, so its default run needs no code dataset attachment. The source template below retains the external-archive option. Real BF16 mode in either edition still needs measured data, a compatible decoder, supported GPU hardware and appropriate dependencies. Version receipts, remote status and downloaded output are under ignored `runs/kaggle-kernel/`.

`scripts/prepare_kaggle_kernel.py` builds the standalone edition. `scripts/kaggle_kernel.py` performs authenticated operations using a token file only in-process; it does not execute example commands contained in that file. The latest Kaggle client was installed into ignored `runs/kaggle-runtime/`, not the system environment. No credential file or token was included in the kernel.

Use `notebooks/cellgemma_stresstest_kaggle.ipynb` to run a pinned CellGemma snapshot on a compatible Kaggle GPU, then evaluate the saved predictions. Creating the notebook locally does not launch a Kaggle job or consume accelerator quota.

## Hardware is a real prerequisite

### Official-input experimental BF16 route

At the user's request, `notebooks` can also be prepared with `python scripts/build_gpu_smoke.py --output runs/kaggle-official-bf16-new`. This separate official-input smoke notebook empirically tests BF16 CUDA matmul, attention and RMSNorm before loading weights. It records native hardware support separately from actual BF16 operation success. The original study adapter retains its conservative native-BF16 preflight.

The official guide specifies `torch.bfloat16`, not a blanket native-BF16 requirement. Therefore absence of native T4 BF16 acceleration is not by itself treated as proof that every PyTorch BF16 operation must fail. The experimental route attempts the documented dtype only if real operation probes pass. It uses eager attention for compatibility and records that backend, device placement and parameter dtype counts. It never silently substitutes FP16, quantization, or CPU/disk weight offload. A probe passing does not guarantee the complete architecture will execute.

During the December 3 live attempt, the Kaggle UI offered T4 x2 and TPU v5e-8. The active GPU retry reported PyTorch 2.11.0+cu130 on two Tesla T4 devices (compute capability 7.5). BF16 matmul, scaled-dot-product attention and RMSNorm all returned finite `torch.bfloat16` outputs on both devices. Native BF16 was correctly recorded as false. These observations establish operation-level feasibility only; final model generation status must be recorded separately after inspecting completed outputs.

External inputs are the official release's Tahoe sample control, released Tahoe decoder and released global mean shift. They support an execution smoke test, not an independent perturbation benchmark. Their revision and file hashes are recorded. This route has a different prior provenance from the study-training-only evaluator.

The [official inference guide](https://gemma.ai/models/cellgemma/inference/) describes approximately 18 GB of VRAM for BF16 inference. Native BF16 support and memory capacity are separate requirements. T4/P100 allocations are not native-BF16 targets. Two GPUs do not automatically behave as a single combined-memory device; the adapter uses Accelerate model dispatch, and all visible devices must support native BF16.

Actual Kaggle accelerator availability depends on the account/session. This project does not promise an A100/L4 or any specific allocation. The notebook inspects the assigned devices and current Transformers `gemma4_text` support **before** downloading model weights. It requires native BF16 and at least 18 GiB of aggregate estimated free-GPU budget after a 2 GiB/device reserve. This is a conservative heuristic, not a capacity guarantee for an 8K-token generation. CPU/disk offload and quantization are not allowed by this route.

If a Kaggle allocation cannot meet these requirements, retain that failed preflight as a useful setup result and use a compatible GPU host with the same local commands. Do not relabel FP16 or 4-bit results as the BF16 reference.

## Inputs

Attach two inputs to the notebook, following their actual Kaggle mount paths:

1. A clean project archive created with `python scripts/package_kaggle.py --output runs/kaggle-upload.zip`.
2. A preprocessed study bundle conforming to `docs/DATA_CONTRACT.md`.

The archive uses an explicit source-file allowlist and does not include credentials, arbitrary text files, private data, model weights, or local run outputs. Before uploading, inspect its manifest. No upload is performed by the packaging script.

The notebook exposes `PROJECT_ARCHIVE`, `BUNDLE_PATH`, model revision, decoder name, and an assay-compatibility rationale in its parameter cell. It defaults to an offline synthetic pipeline check with `RUN_BF16=False`. Real inference requires setting that flag, supplying a measured bundle and a documented compatible decoder, enabling Internet for model download, and selecting an appropriate GPU.

If authentication is required, use Kaggle Secrets with the name `HF_TOKEN`. Never paste a token in a notebook cell. The notebook does not read this repository's local credential files, print credentials, or persist a Hugging Face login.

## Workflow

1. Import the notebook and attach the project archive and bundle inputs.
2. Review and set paths. Run setup; if dependency installation changes imported packages, restart the notebook session before continuing.
3. Execute the synthetic smoke run to verify local package wiring.
4. Set `RUN_BF16=True`, provide measured data and the assay rationale, and run preflight.
5. Resolve `google/cellgemma-e4b` to an immutable commit SHA, download only model/tokenizer files and the selected decoder, and preserve snapshot provenance.
6. Run inference with a study-training-only global prior, BF16 model weights, temperature 0.7, and up to 8192 generated tokens.
7. Validate prediction coverage and input hashes, then evaluate. Open the HTML report and inspect condition-level CSV results.
8. Download the output artifact zip from `/kaggle/working`. It includes predictions, raw generation journal, metadata, evaluation outputs, and a compact bundle provenance record, but not weights or tokens. Share results only when data/output permissions allow it.

Outputs use fresh run directories to avoid silently overwriting results. Inference journals each generated response. If a generation fails or hits the token limit, the default route stops and keeps the journal; it does not publish completed predictions. Automatic resume is not implemented. For a short setup-only experiment, the CLI permits `--allow-truncated`; resulting metadata and evaluation reports flag truncation, and those results are not comparable to complete-generation benchmarks.

## Validation status

The notebook's structure and Python cells are validated locally. Its synthetic path is executable without GPU/network credentials. BF16 CellGemma loading and generation require a compatible external runtime and a real study bundle; no Kaggle run is implied by committed notebook contents. Check the project validation record for the exact locally executed checks.

Sources: [Kaggle notebook documentation](https://www.kaggle.com/docs/notebooks), [PyTorch BF16 capability API](https://docs.pytorch.org/docs/stable/generated/torch.cuda.is_bf16_supported.html), [NVIDIA Ampere guide](https://docs.nvidia.com/cuda/ampere-tuning-guide/index.html), [Transformers Gemma 4 documentation](https://huggingface.co/docs/transformers/model_doc/gemma4).
