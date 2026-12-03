"""Recover numerical expression from a saved BF16 response without running the LLM."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from huggingface_hub import hf_hub_download
from cellgemma_stresstest.data import sha256, write_json, write_csv
from cellgemma_stresstest.inference import load_decoder, reconstruct_expression
from cellgemma_stresstest.official_smoke import output_audit


def recover(source: Path, output: Path):
    if output.exists():
        raise ValueError("Choose a new recovery output directory")
    if shutil.disk_usage(output.parent.resolve()).free < 300 * 1024**2:
        raise ValueError("At least 300 MiB free disk required for small official recovery inputs")
    provenance = json.loads((source / "input_provenance.json").read_text())
    revision = provenance["model_revision"]
    output.mkdir(parents=True)
    files = {}
    for name in ("controls_sample.json", "decoders/tahoe/config.json", "decoders/tahoe/model.safetensors",
                 "decoders/tahoe/mean_delta_global.json"):
        path = Path(hf_hub_download(provenance["model_id"], name, revision=revision, token=False,
                                  local_dir=output / "official-inputs"))
        if sha256(path) != provenance["input_sha256"][name]:
            raise ValueError(f"Official recovery input hash mismatch: {name}")
        files[name] = path
    controls = json.loads(files["controls_sample.json"].read_text())["tahoe"]
    genes = [gene.upper() for gene in controls["genes"]]
    control = np.asarray(controls["cells"][0]["expression"], dtype=np.float32)
    mean = {gene.upper(): float(value) for gene, value in json.loads(
        files["decoders/tahoe/mean_delta_global.json"].read_text()).items()}
    baseline = np.maximum(0, control + np.array([mean[gene] for gene in genes], dtype=np.float32))
    text = (source / "response.txt").read_text()
    audit = output_audit(text, genes)
    decoder = load_decoder(files["decoders/tahoe/config.json"].parent)
    predicted, discarded = reconstruct_expression(text, genes, baseline, decoder, duplicate_policy="official-last")
    np.savez_compressed(output / "official_prediction.npz", genes=np.array(genes), control=control,
                        reference=baseline, predicted_expression=predicted, predicted_change=predicted - control)
    write_json(output / "duplicate_audit.json", audit)
    write_csv(output / "gene_changes.csv", [
        {"gene": gene, "control": float(control[i]), "reference": float(baseline[i]),
         "predicted_expression": float(predicted[i]), "predicted_change": float(predicted[i] - control[i])}
        for i, gene in enumerate(genes)])
    summary = {"status": "numerical_reconstruction_recovered_on_cpu", "model_revision": revision,
               "llm_rerun": False, "response_sha256": sha256(source / "response.txt"),
               "n_genes": len(genes), "all_finite": bool(np.isfinite(predicted).all()),
               "min_expression": float(predicted.min()), "discarded_tokens": len(discarded),
               "duplicate_policy": "official-last", "repeated_gene_occurrences": audit["repeated_gene_occurrences"],
               "conflicting_genes_count": len(audit["conflicting_genes"]),
               "generation_termination": "unknown; failed version did not persist token/EOS metadata",
               "token_cap_caution": "4096 signed entries with an 8192 token cap suggest possible truncation; not confirmed from raw text alone",
               "biological_validation": False}
    write_json(output / "recovery_summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    recover(args.source, args.output)
