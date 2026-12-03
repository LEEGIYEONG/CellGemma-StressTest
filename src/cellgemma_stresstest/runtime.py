"""Hardware and library checks without downloading any model files."""

from __future__ import annotations

from importlib.util import find_spec
from .evaluate import environment


def assess_devices(devices: list[dict], architecture_supported: bool,
                   reserve_gib: float = 2.0) -> dict:
    reasons = []
    if not devices:
        reasons.append("No CUDA GPU is available")
    if any(not device["native_bf16"] for device in devices):
        reasons.append("Every visible GPU must support native BF16; T4/P100 are not native-BF16 targets")
    budgets = {str(device["index"]): max(0.0, device["free_gib"] - reserve_gib) for device in devices}
    if sum(budgets.values()) < 18:
        reasons.append("Less than 18 GiB aggregate GPU budget after reserve; use a larger compatible GPU")
    if not architecture_supported:
        reasons.append("Installed Transformers does not recognize gemma4_text; install a compatible release and restart")
    return {"ready": not reasons, "reasons": reasons, "devices": devices,
            "max_memory_gib": budgets, "reserve_gib_per_gpu": reserve_gib,
            "note": "Heuristic capacity check, not a guarantee that a long-context run will fit. No precision fallback."}


def preflight() -> dict:
    try:
        import torch
    except ImportError as exc:
        return {"ready": False, "reasons": [f"PyTorch unavailable: {type(exc).__name__}"],
                "devices": [], "environment": environment()}
    devices = []
    for index in range(torch.cuda.device_count()):
        with torch.cuda.device(index):
            free, total = torch.cuda.mem_get_info()
            major, minor = torch.cuda.get_device_capability()
            try:
                supported = torch.cuda.is_bf16_supported(including_emulation=False)
            except TypeError:
                supported = major >= 8 and torch.cuda.is_bf16_supported()
            devices.append({"index": index, "name": torch.cuda.get_device_name(),
                            "compute_capability": f"{major}.{minor}", "native_bf16": bool(supported),
                            "free_gib": free / 2**30, "total_gib": total / 2**30})
    try:
        from transformers.models.auto.configuration_auto import CONFIG_MAPPING_NAMES
        architecture_supported = "gemma4_text" in CONFIG_MAPPING_NAMES
    except ImportError:
        architecture_supported = False
    result = assess_devices(devices, architecture_supported)
    for dependency in ("accelerate", "safetensors"):
        if find_spec(dependency) is None:
            result["reasons"].append(f"Missing inference dependency: {dependency}")
            result["ready"] = False
    result["environment"] = environment()
    result["torch_cuda_version"] = torch.version.cuda
    return result
