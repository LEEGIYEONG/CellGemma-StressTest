"""Strict, pickle-free interchange for already processed condition-level studies."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_csv(path: Path, required: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path.name} requires columns: {', '.join(sorted(required))}")
        rows = list(reader)
    if not rows or any(any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"{path.name} must have complete, nonempty rows")
    return rows


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    if columns is None:
        columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_unique(values: list[str], label: str) -> None:
    if not values or any(not value.strip() for value in values) or len(set(values)) != len(values):
        raise ValueError(f"{label} must be nonempty and unique")


def load_matrix(path: Path) -> tuple[list[str], list[str], np.ndarray]:
    with np.load(path, allow_pickle=False) as archive:
        genes_raw = archive["genes"]
        ids_raw = archive["sample_ids"]
        if genes_raw.ndim != 1 or ids_raw.ndim != 1:
            raise ValueError(f"{path.name}: genes and sample_ids must be one-dimensional")
        genes = genes_raw.astype(str).tolist()
        ids = ids_raw.astype(str).tolist()
        matrix = np.asarray(archive["expression"], dtype=float)
    require_unique(genes, "genes")
    require_unique(ids, "sample_ids")
    if any(gene != gene.upper() or any(c.isspace() for c in gene) for gene in genes):
        raise ValueError("Genes must be uppercase symbols without whitespace; map aliases upstream")
    if matrix.shape != (len(ids), len(genes)) or len(genes) < 3:
        raise ValueError(f"{path.name}: expression shape must be (samples, >=3 genes)")
    if not np.all(np.isfinite(matrix)) or np.any(matrix < 0):
        raise ValueError(f"{path.name}: expression must be finite and nonnegative")
    return genes, ids, matrix


@dataclass
class Bundle:
    root: Path
    manifest: dict
    compounds: dict[str, dict]
    conditions: dict[str, dict]
    profiles: list[dict]
    genes: list[str]
    sample_ids: list[str]
    expression: np.ndarray
    pathways: list[dict]

    def profiles_for(self, condition_id: str, role: str) -> tuple[list[str], np.ndarray]:
        selected = [i for i, row in enumerate(self.profiles)
                    if row["condition_id"] == condition_id and row["role"] == role]
        return [self.sample_ids[i] for i in selected], self.expression[selected]


def load_bundle(root: str | Path) -> Bundle:
    root = Path(root).resolve()
    manifest = read_json(root / "manifest.json")
    if manifest.get("schema_version") != 1:
        raise ValueError("Expected manifest schema_version=1")
    if manifest.get("evidence_kind") not in {"synthetic", "measured"}:
        raise ValueError("evidence_kind must be synthetic or measured")
    for field in ("dataset_id", "source", "license", "preprocessing", "split_description",
                  "model_exposure_audit", "pathway_resource"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ValueError(f"manifest requires nonempty {field}")
    if manifest.get("expression_space") != "log1p_library_normalized":
        raise ValueError("v0.1 supports declared log1p_library_normalized expression only")
    compounds = read_csv(root / "compounds.csv", {"compound_id", "name", "smiles",
                                                   "training_exposure", "exposure_evidence"})
    conditions = read_csv(root / "conditions.csv", {"condition_id", "compound_id", "context",
                                                     "dose_um", "time_h", "split"})
    profiles = read_csv(root / "profiles.csv", {"sample_id", "condition_id", "role", "replicate_id"})
    for rows, key in ((compounds, "compound_id"), (conditions, "condition_id"), (profiles, "sample_id")):
        require_unique([row[key] for row in rows], key)
    compound_map = {row["compound_id"]: row for row in compounds}
    for row in compounds:
        if row["training_exposure"] not in {"seen", "unseen", "unknown"}:
            raise ValueError("training_exposure must be seen, unseen, or unknown")
        if row["training_exposure"] != "unknown" and not row["exposure_evidence"].strip():
            raise ValueError("Known exposure claims require exposure_evidence")
        if not row["name"].strip() or not row["smiles"].strip():
            raise ValueError("Every compound requires a name and SMILES")
    condition_map = {row["condition_id"]: row for row in conditions}
    for row in conditions:
        if row["compound_id"] not in compound_map or row["split"] not in {"train", "test"}:
            raise ValueError("Condition references unknown compound or unsupported split")
        if not row["context"].strip():
            raise ValueError("Condition context cannot be empty")
        for key in ("dose_um", "time_h"):
            number = float(row[key])
            if not np.isfinite(number) or number <= 0:
                raise ValueError(f"{key} must be finite and positive")
    if {row["split"] for row in conditions} != {"train", "test"}:
        raise ValueError("Both train and test conditions are required")
    identities = [(row["compound_id"], row["context"], float(row["dose_um"]), float(row["time_h"]))
                  for row in conditions]
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate compound/context/dose/time conditions; pool replicates before splitting")
    for row in profiles:
        if row["condition_id"] not in condition_map or row["role"] not in {"control", "treated"}:
            raise ValueError("Profile references unknown condition or unsupported role")
        if not row["replicate_id"].strip():
            raise ValueError("replicate_id is required; it is not assumed to be a biological replicate")
    genes, ids, expression = load_matrix(root / "expression.npz")
    if set(ids) != {row["sample_id"] for row in profiles}:
        raise ValueError("profiles.csv and expression.npz sample IDs must match exactly")
    by_id = {row["sample_id"]: row for row in profiles}
    profiles = [by_id[sample_id] for sample_id in ids]
    for condition_id in condition_map:
        roles = {row["role"] for row in profiles if row["condition_id"] == condition_id}
        if roles != {"control", "treated"}:
            raise ValueError(f"{condition_id} needs both matched control and treated profiles")
    pathways = read_csv(root / "pathways.csv", {"pathway", "gene", "weight"})
    pairs = [(row["pathway"], row["gene"]) for row in pathways]
    if len(set(pairs)) != len(pairs):
        raise ValueError("Duplicate pathway/gene pairs are ambiguous")
    for row in pathways:
        if not row["pathway"].strip() or not row["gene"].strip():
            raise ValueError("Pathway names and genes cannot be empty")
        if row["gene"] != row["gene"].upper():
            raise ValueError("Pathway genes must use uppercase symbols")
        if not np.isfinite(float(row["weight"])) or float(row["weight"]) == 0:
            raise ValueError("Pathway weights must be finite and nonzero")
    return Bundle(root, manifest, compound_map, condition_map, profiles, genes, ids, expression, pathways)


def fit_mean_shift(bundle: Bundle) -> np.ndarray:
    """Each training condition has equal weight; test treated profiles never enter."""
    shifts = []
    for key, condition in bundle.conditions.items():
        if condition["split"] == "train":
            _, control = bundle.profiles_for(key, "control")
            _, treated = bundle.profiles_for(key, "treated")
            shifts.append(treated.mean(axis=0) - control.mean(axis=0))
    return np.mean(shifts, axis=0)


def array_digest(values: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


def bundle_hashes(bundle: Bundle) -> dict[str, str]:
    names = ["manifest.json", "compounds.csv", "conditions.csv", "profiles.csv",
             "expression.npz", "pathways.csv"]
    return {name: sha256(bundle.root / name) for name in names}


def load_predictions(bundle: Bundle, path: Path) -> tuple[dict[str, np.ndarray], dict]:
    genes, ids, matrix = load_matrix(path)
    if genes != bundle.genes:
        raise ValueError("Prediction gene order must match the bundle exactly")
    expected = {row["sample_id"] for row in bundle.profiles
                if row["role"] == "control"
                and bundle.conditions[row["condition_id"]]["split"] == "test"}
    if set(ids) != expected:
        raise ValueError("Predictions must cover every test control sample exactly once")
    meta = read_json(path.with_suffix(".metadata.json"))
    for field in ("model_id", "model_revision", "decoder_id", "decoder_revision",
                  "assay_compatibility", "prior_sha256", "prediction_origin"):
        if not isinstance(meta.get(field), str) or not meta[field].strip():
            raise ValueError(f"Prediction metadata requires {field}")
    if meta["prediction_origin"] not in {"synthetic", "cellgemma", "imported"}:
        raise ValueError("Unsupported prediction_origin")
    if bundle.manifest["evidence_kind"] == "measured" and meta["prediction_origin"] == "synthetic":
        raise ValueError("Synthetic predictions cannot be evaluated as measured-model evidence")
    if meta["prior_sha256"] != array_digest(fit_mean_shift(bundle)):
        raise ValueError("Prediction prior does not match this bundle's training-only mean shift")
    if meta.get("input_hashes") != bundle_hashes(bundle):
        raise ValueError("Prediction input hashes do not match the bundle; regenerate predictions")
    return dict(zip(ids, matrix)), meta
