"""Official-input BF16 smoke test, distinct from the measured-study benchmark.

Uses released controls, Tahoe decoder and released global prior. CUDA BF16
operation checks are empirical; lack of native BF16 is reported, not disguised
as a different dtype. No precision downgrade or CPU weight offload is performed.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import json
import time
import numpy as np

from .data import sha256, write_json
from .inference import build_prompt, load_decoder, reconstruct_expression


def output_audit(text: str, genes: list[str]) -> dict:
    known = set(genes)
    entries = [token for token in text.split() if token[:1] in {"+", "-"} and token[1:].upper() in known]
    counts = Counter(token[1:].upper() for token in entries)
    signed_counts = Counter(token[0] + token[1:].upper() for token in entries)
    up = {token[1:].upper() for token in entries if token.startswith("+")}
    down = {token[1:].upper() for token in entries if token.startswith("-")}
    return {"n_response_entries": len(text.split()), "n_known_entries": len(entries),
            "n_unique_known_genes": len(counts), "repeated_gene_occurrences": sum(c - 1 for c in counts.values()),
            "same_sign_repeat_occurrences": sum(c - 1 for c in signed_counts.values()),
            "conflicting_genes": sorted(up & down),
            "repeated_gene_counts": {gene: count for gene, count in counts.items() if count > 1},
            "duplicate_policy": "official-last",
            "policy_note": "Preserve repeated entries and directional ranks/counts; last decoded residual wins per gene. No duplicate summation."}


def probe_bf16(output: Path) -> dict:
    import torch
    import torch.nn.functional as functional

    output.mkdir(parents=True, exist_ok=True)
    report = {"torch": torch.__version__, "cuda": torch.version.cuda, "devices": [],
              "all_required_ops_pass": False, "precision": "torch.bfloat16",
              "native_bf16": True}
    for index in range(torch.cuda.device_count()):
        with torch.cuda.device(index):
            major, minor = torch.cuda.get_device_capability()
            item = {"index": index, "name": torch.cuda.get_device_name(),
                    "capability": f"{major}.{minor}", "native_bf16": major >= 8}
            report["native_bf16"] &= item["native_bf16"]
            try:
                x = torch.randn(64, 64, device=f"cuda:{index}", dtype=torch.bfloat16)
                y = x @ x.T
                q = torch.randn(1, 2, 32, 32, device=f"cuda:{index}", dtype=torch.bfloat16)
                attention = functional.scaled_dot_product_attention(q, q, q, is_causal=True)
                norm = functional.rms_norm(x, (64,))
                torch.cuda.synchronize()
                item["ops_pass"] = bool(torch.isfinite(y).all() and torch.isfinite(attention).all()
                                         and torch.isfinite(norm).all())
                item["output_dtypes"] = [str(y.dtype), str(attention.dtype), str(norm.dtype)]
                del x, y, q, attention, norm
            except RuntimeError as exc:
                item["ops_pass"] = False
                item["error"] = str(exc)[:800]
            torch.cuda.empty_cache()
            free, total = torch.cuda.mem_get_info()
            item.update(free_gib=free / 2**30, total_gib=total / 2**30)
            report["devices"].append(item)
    report["all_required_ops_pass"] = bool(report["devices"]) and all(d["ops_pass"] for d in report["devices"])
    write_json(output / "bf16_probe.json", report)
    print(json.dumps(report), flush=True)
    return report


def run_official_smoke(output: Path, *, max_new_tokens: int = 8192, seed: int = 42,
                       probe: dict | None = None) -> dict:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from huggingface_hub import HfApi, hf_hub_download
    from transformers.models.auto.configuration_auto import CONFIG_MAPPING_NAMES

    output.mkdir(parents=True, exist_ok=True)
    if "gemma4_text" not in CONFIG_MAPPING_NAMES:
        raise ValueError("Installed Transformers must support gemma4_text")
    probe = probe or probe_bf16(output)
    if not probe["all_required_ops_pass"]:
        raise RuntimeError("CUDA BF16 operation probe failed; no weights downloaded and no dtype downgrade")
    budgets = {item["index"]: int(max(0, item["free_gib"] - 2) * 2**30) for item in probe["devices"]}
    if sum(budgets.values()) < 18 * 2**30:
        raise RuntimeError("Insufficient aggregate GPU budget after reserve for the official BF16 smoke")
    model_id = "google/cellgemma-e4b"
    revision = HfApi().model_info(model_id, revision="main").sha
    paths = {}
    for name in ("controls_sample.json", "config.json", "decoders/tahoe/config.json",
                 "decoders/tahoe/model.safetensors", "decoders/tahoe/mean_delta_global.json"):
        paths[name] = Path(hf_hub_download(model_id, name, revision=revision))
    controls = json.loads(paths["controls_sample.json"].read_text())["tahoe"]
    genes = [gene.upper() for gene in controls["genes"]]
    control = np.asarray(controls["cells"][0]["expression"], dtype=np.float32)
    mean = json.loads(paths["decoders/tahoe/mean_delta_global.json"].read_text())
    mean = {key.upper(): float(value) for key, value in mean.items()}
    baseline = np.maximum(0, control + np.array([mean[gene] for gene in genes], dtype=np.float32))
    provenance = {"model_id": model_id, "model_revision": revision,
                  "source": "official Hugging Face release, controls_sample.json / tahoe / cell index 0",
                  "decoder": "tahoe", "prior": "released mean_delta_global.json",
                  "input_sha256": {name: sha256(path) for name, path in paths.items()},
                  "biological_validation": False, "independent_external_benchmark": False,
                  "precision": "torch.bfloat16", "native_bf16": probe["native_bf16"],
                  "max_new_tokens": max_new_tokens, "temperature": 0.7, "seed": seed}
    write_json(output / "input_provenance.json", provenance)
    print("Official input files loaded; downloading/loading pinned BF16 model weights.", flush=True)
    set_seed(seed)
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(
        model_id, revision=revision, dtype=torch.bfloat16, device_map="auto",
        max_memory={**budgets, "cpu": 0}, attn_implementation="eager",
    ).eval()
    if getattr(model, "is_quantized", False):
        raise RuntimeError("Unexpected quantized weights")
    device_map = getattr(model, "hf_device_map", {})
    if any(str(device) in {"cpu", "disk"} for device in device_map.values()):
        raise RuntimeError("CPU/disk weight offload is outside this GPU smoke test")
    dtypes = Counter()
    for parameter in model.parameters():
        if parameter.is_floating_point():
            dtypes[str(parameter.dtype)] += parameter.numel()
    write_json(output / "loaded_model.json", {"parameter_dtypes": dict(dtypes),
                                               "device_map": {key: str(value) for key, value in device_map.items()}})
    prompt = build_prompt({"dose_um": "0.5"}, {
        "name": "Panobinostat", "smiles": "Cc1[nH]c2ccccc2c1CCNCc1ccc(/C=C/C(=O)NO)cc1",
    }, genes, control, baseline)
    (output / "prompt.txt").write_text(prompt, encoding="utf-8")
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
    stop_ids = list({tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids("<turn|>")})
    if any(value is None or value == tokenizer.unk_token_id for value in stop_ids):
        raise ValueError("Missing official EOS/turn token")
    if inputs["input_ids"].shape[1] + max_new_tokens > 16384:
        raise ValueError("Prompt and token budget exceed 16K context")
    started = time.monotonic()
    print("Starting official Panobinostat 0.5 uM generation in BF16.", flush=True)
    with torch.inference_mode():
        result = model.generate(**inputs, do_sample=True, temperature=0.7,
                                max_new_tokens=max_new_tokens,
                                pad_token_id=tokenizer.pad_token_id, eos_token_id=stop_ids)
    tokens = result[0, inputs["input_ids"].shape[1]:]
    text = tokenizer.decode(tokens, skip_special_tokens=True).strip()
    (output / "response.txt").write_text(text, encoding="utf-8")
    # Persist generation success before any parsing/decoder work can fail.
    generation = {"generation_returned": True, "n_generated_tokens": len(tokens),
                  "truncated": bool(len(tokens) and int(tokens[-1]) not in stop_ids),
                  "generation_seconds": time.monotonic() - started,
                  "response_sha256": sha256(output / "response.txt")}
    write_json(output / "generation.json", generation)
    audit = output_audit(text, genes)
    write_json(output / "duplicate_audit.json", audit)
    decoder = load_decoder(paths["decoders/tahoe/config.json"].parent)
    prediction, discarded = reconstruct_expression(text, genes, baseline, decoder, duplicate_policy="official-last")
    np.savez_compressed(output / "official_prediction.npz", genes=np.array(genes), control=control,
                        reference=baseline, predicted_expression=prediction, predicted_change=prediction - control)
    provenance.update(status="completed", **generation,
                      n_discarded_tokens=len(discarded), n_genes=len(genes),
                      parameter_dtypes=dict(dtypes), attention_backend="eager", duplicate_policy="official-last",
                      repeated_gene_occurrences=audit["repeated_gene_occurrences"])
    write_json(output / "summary.json", provenance)
    print(json.dumps(provenance), flush=True)
    print("Generated residual genes (preview):", text[:400], flush=True)
    return provenance
