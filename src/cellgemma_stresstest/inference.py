"""BF16-only local-checkpoint inference, following the official global-prior example.

This module never downloads weights. Kaggle's notebook explicitly downloads a
pinned snapshot first; the same local interface is usable on another GPU host.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import re
import time

import numpy as np

from .data import (array_digest, bundle_hashes, fit_mean_shift, load_bundle,
                   read_json, sha256, write_json)
from .runtime import preflight


PREAMBLE = (
    "Examine how the single-cell sample, captured in 'Source:', responds "
    "transcriptionally to the perturbation under the stated experimental "
    "conditions. You are given the dataset-wide average prediction in 'Mean "
    "Global prediction:' and you need to predict the residual from that mean "
    "to the true final expression."
)


def top_genes(expression: np.ndarray, genes: list[str], k: int = 1000) -> str:
    order = np.argsort(-expression, kind="stable")
    return " ".join([genes[i] for i in order if expression[i] > 0][:k])


def build_prompt(condition: dict, compound: dict, genes: list[str],
                 control: np.ndarray, baseline: np.ndarray) -> str:
    for value in (compound["name"], compound["smiles"], condition["dose_um"]):
        if any(character in str(value) for character in ("\n", "\r", "<", ">")):
            raise ValueError("Perturbation fields cannot contain newlines or turn-token delimiters")
    task = (f"Drug name: {compound['name']}\nDrug SMILES: {compound['smiles']}\n"
            f"Concentration: {float(condition['dose_um']):g} uM")
    prompt = (f"{PREAMBLE}\n\n{task}\n\nSource: {top_genes(control, genes)}\n\n"
              f"Mean Global prediction: {top_genes(baseline, genes)}\nTarget: ")
    return f"<bos><|turn>user\n{prompt}<turn|>\n<|turn>model\n"


def parse_signed_genes(text: str, genes: list[str], *, duplicate_policy: str = "error") -> tuple[list[str], list[str], list[str]]:
    if duplicate_policy not in {"error", "official-last"}:
        raise ValueError("duplicate_policy must be error or official-last")
    known, seen, up, down, discarded = set(genes), set(), [], [], []
    for token in text.split():
        gene = token[1:].upper()
        if token[:1] not in {"+", "-"} or gene not in known:
            discarded.append(token)
            continue
        if gene in seen and duplicate_policy == "error":
            raise ValueError(f"Duplicate or conflicting generated gene: {gene}")
        seen.add(gene)
        (up if token[0] == "+" else down).append(gene)
    return up, down, discarded


def reconstruction_features(text: str, genes: list[str], baseline: np.ndarray, *, duplicate_policy: str = "error"):
    up, down, discarded = parse_signed_genes(text, genes, duplicate_policy=duplicate_policy)
    indices, features, values = [], [], []
    lookup = {gene: i for i, gene in enumerate(genes)}
    for sign, ordered in ((1.0, up), (0.0, down)):
        for rank, gene in enumerate(ordered):
            index = lookup[gene]
            indices.append(index)
            values.append(baseline[index])
            features.append([sign, float(rank), float(len(up)), float(len(down))] + [0.0] * 7 + [1.0])
    return indices, np.asarray(features, dtype=np.float32).reshape(-1, 12), np.array(values, dtype=np.float32), discarded


def load_decoder(directory: Path):
    import torch
    from torch import nn
    import safetensors.torch

    class ExpressionDecoder(nn.Module):
        def __init__(self, input_dim, hidden_dims, max_exp_arg=88.0):
            super().__init__()
            self.max_exp_arg = max_exp_arg
            self.bn0 = nn.BatchNorm1d(input_dim + 1)
            layers, width = [self.bn0], input_dim + 1
            for hidden in hidden_dims:
                layers += [nn.Linear(width, hidden), nn.ReLU()]
                width = hidden
            self.mlp = nn.Sequential(*layers, nn.Linear(width, 1))

        def forward(self, features, control_expression):
            eps, ctrl = 1e-6, control_expression.view(-1, 1)
            raw = self.mlp(torch.cat([features, ctrl], dim=1))
            ctrl_safe = ctrl - torch.where(raw >= 0, eps, -eps)
            exp_term = (raw / ctrl_safe).clamp(max=self.max_exp_arg)
            neg_delta = ctrl_safe * (torch.exp(exp_term) - 1.0)
            return torch.where(raw > 0, raw, neg_delta) + eps

    config = read_json(directory / "config.json")
    if config["input_dim"] != 12:
        raise ValueError("Expected official mean-global compatible decoder input_dim=12")
    decoder = ExpressionDecoder(config["input_dim"], config["hidden_dims"])
    decoder.load_state_dict(safetensors.torch.load_file(str(directory / "model.safetensors")))
    return decoder.eval()


def reconstruct_expression(text: str, genes: list[str], baseline: np.ndarray, decoder, *, duplicate_policy: str = "error"):
    """Keep omitted genes at the prior; apply the released decoder features."""
    import torch

    indices, features, values, discarded = reconstruction_features(text, genes, baseline,
                                                                  duplicate_policy=duplicate_policy)
    prediction = baseline.copy()
    if indices:
        with torch.inference_mode():
            residual = decoder(torch.from_numpy(features), torch.from_numpy(values)).numpy().ravel()
        # The official example preserves repeats in directional lists and
        # assigns decoded residuals by gene index. Make its last-write behavior
        # explicit without adding multiple residuals for repeated genes.
        residual_vector = np.zeros_like(baseline)
        for index, value in zip(indices, residual):
            residual_vector[index] = value
        prediction += residual_vector
    if not np.isfinite(prediction).all() or np.min(prediction) < -1e-5:
        raise ValueError("Invalid reconstructed expression; inspect decoder and normalization")
    return np.maximum(0, prediction), discarded


def infer(bundle_path: Path, model_directory: Path, decoder_directory: Path, output: Path, *,
          model_revision: str, decoder_id: str, decoder_revision: str,
          assay_compatibility: str, seed: int = 42, max_new_tokens: int = 8192,
          allow_truncated: bool = False) -> dict:
    runtime = preflight()
    if not runtime["ready"]:
        raise ValueError("BF16 preflight failed: " + "; ".join(runtime["reasons"]))
    if not re.fullmatch(r"[a-fA-F0-9]{40}", model_revision):
        raise ValueError("model_revision must be a resolved 40-character commit SHA")
    if not decoder_id.strip() or not decoder_revision.strip() or not assay_compatibility.strip():
        raise ValueError("Decoder identity/revision and assay compatibility rationale are required")
    if max_new_tokens < 1:
        raise ValueError("max_new_tokens must be positive")
    if output.suffix != ".npz":
        raise ValueError("Prediction output must use .npz extension")
    raw_path = output.with_suffix(".raw.jsonl")
    if any(path.exists() for path in (output, raw_path, output.with_suffix(".metadata.json"))):
        raise ValueError("Prediction artifacts already exist; choose a new output stem")
    bundle = load_bundle(bundle_path)
    config = read_json(model_directory / "config.json")
    if config.get("model_type") != "gemma4_text":
        raise ValueError("Expected CellGemma's gemma4_text local checkpoint")
    if config.get("quantization_config"):
        raise ValueError("Quantized checkpoint configuration cannot be used as the BF16 reference")
    prior = fit_mean_shift(bundle)
    decoder = load_decoder(decoder_directory)
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    import torch

    set_seed(seed)
    tokenizer = AutoTokenizer.from_pretrained(str(model_directory), local_files_only=True)
    # Exclude CPU/disk fallback from the advertised GPU BF16 route.
    max_memory = {int(index): int(budget * 2**30)
                  for index, budget in runtime["max_memory_gib"].items()}
    max_memory["cpu"] = 0
    model = AutoModelForCausalLM.from_pretrained(
        str(model_directory), local_files_only=True, dtype=torch.bfloat16,
        device_map="auto", max_memory=max_memory,
    ).eval()
    device_map = getattr(model, "hf_device_map", {})
    if any(str(device) in {"cpu", "disk"} for device in device_map.values()):
        raise ValueError("CPU/disk offload detected; this route requires GPU-resident BF16 inference")
    if getattr(model, "is_quantized", False):
        raise ValueError("Quantized model is not a BF16 baseline")
    end_id = tokenizer.convert_tokens_to_ids("<turn|>")
    if end_id is None or end_id == tokenizer.unk_token_id:
        raise ValueError("Tokenizer is missing Gemma turn-end token")
    stop_ids = list({token for token in (tokenizer.eos_token_id, end_id) if token is not None})
    context_limit = min(16384, int(getattr(model.config, "max_position_embeddings", 16384)))
    ids, outputs, discarded_count, truncated_count = [], [], 0, 0
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with raw_path.open("x", encoding="utf-8") as journal:
        for key, condition in bundle.conditions.items():
            if condition["split"] != "test":
                continue
            sample_ids, controls = bundle.profiles_for(key, "control")
            for sample_id, control in zip(sample_ids, controls):
                baseline = np.maximum(0, control + prior)
                prompt = build_prompt(condition, bundle.compounds[condition["compound_id"]],
                                      bundle.genes, control, baseline)
                inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
                if inputs["input_ids"].shape[1] + max_new_tokens > context_limit:
                    raise ValueError("Prompt plus generation budget exceeds CellGemma context limit")
                with torch.inference_mode():
                    generated = model.generate(**inputs, do_sample=True, temperature=0.7,
                                               max_new_tokens=max_new_tokens,
                                               pad_token_id=tokenizer.pad_token_id,
                                               eos_token_id=stop_ids)
                tokens = generated[0, inputs["input_ids"].shape[1]:]
                text = tokenizer.decode(tokens, skip_special_tokens=True).strip()
                truncated = bool(len(tokens) and int(tokens[-1]) not in stop_ids)
                journal.write(json.dumps({"sample_id": sample_id, "condition_id": key,
                                          "response": text, "n_generated_tokens": len(tokens),
                                          "truncated": truncated}) + "\n")
                journal.flush()
                if truncated and not allow_truncated:
                    raise ValueError("Generation reached its token budget; raw output retained. No completed prediction artifact written")
                truncated_count += int(truncated)
                prediction, discarded = reconstruct_expression(text, bundle.genes, baseline, decoder)
                discarded_count += len(discarded)
                outputs.append(prediction)
                ids.append(sample_id)
    metadata = {"model_id": "google/cellgemma-e4b", "model_revision": model_revision,
                "decoder_id": decoder_id, "decoder_revision": decoder_revision,
                "assay_compatibility": assay_compatibility, "prediction_origin": "cellgemma",
                "prior_sha256": array_digest(prior), "prior_source": "evaluation-study training conditions only",
                "input_hashes": bundle_hashes(bundle), "precision": "bfloat16", "seed": seed,
                "temperature": 0.7, "max_new_tokens": max_new_tokens,
                "truncated_samples": truncated_count, "discarded_output_tokens": discarded_count,
                "n_predicted_controls": len(ids), "runtime": runtime,
                "device_map": {name: str(device) for name, device in device_map.items()},
                "elapsed_seconds": time.monotonic() - started,
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "decoder_hashes": {name: sha256(decoder_directory / name)
                                   for name in ("config.json", "model.safetensors")}}
    np.savez_compressed(output, genes=np.array(bundle.genes), sample_ids=np.array(ids), expression=np.array(outputs))
    write_json(output.with_suffix(".metadata.json"), metadata)
    return metadata
