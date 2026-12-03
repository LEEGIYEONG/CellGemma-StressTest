"""Condition means, paired compound bootstrap, transparent descriptive strata."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import platform

import numpy as np

from .chemistry import structural_annotations
from .data import (array_digest, bundle_hashes, fit_mean_shift, load_bundle,
                   load_predictions, write_csv, write_json)
from .metrics import compound_summary, pathway_matrix, pathway_metrics, response_metrics
from .report import write_report


METRICS = ["pearson_delta", "rmse_delta", "pathway_spearman",
           "pathway_direction_match", "pathway_rmse"]


def environment() -> dict:
    packages = {}
    for name in ("numpy", "scipy", "rdkit", "torch", "transformers", "accelerate", "safetensors"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "platform": platform.system(), "packages": packages}


def evaluate(bundle_path: Path, predictions_path: Path, output: Path, *, bootstrap: int = 2000,
             seed: int = 42, skip_chemistry: bool = False,
             pathway_zero_threshold: float = 1e-6) -> dict:
    if bootstrap < 100:
        raise ValueError("Use at least 100 bootstrap samples")
    if pathway_zero_threshold < 0 or not np.isfinite(pathway_zero_threshold):
        raise ValueError("Pathway zero threshold must be finite and nonnegative")
    if output.exists():
        raise ValueError("Output already exists; choose a new run directory")
    bundle = load_bundle(bundle_path)
    predictions, prediction_meta = load_predictions(bundle, predictions_path)
    prior = fit_mean_shift(bundle)
    names, weights, coverage = pathway_matrix(bundle.genes, bundle.pathways)
    train_ids = {row["compound_id"] for row in bundle.conditions.values() if row["split"] == "train"}
    chemical = {} if skip_chemistry else structural_annotations(bundle.compounds, train_ids)
    rows, pathway_rows = [], []
    observed_by_condition, modeled_by_condition, baseline_by_condition = {}, {}, {}
    train_strength = []
    for key, condition in bundle.conditions.items():
        ids, controls = bundle.profiles_for(key, "control")
        _, treated = bundle.profiles_for(key, "treated")
        observed_delta = treated.mean(axis=0) - controls.mean(axis=0)
        if condition["split"] == "train":
            train_strength.append(float(np.sqrt(np.mean(observed_delta ** 2))))
            continue
        modeled_delta = np.mean([predictions[sample_id] for sample_id in ids], axis=0) - controls.mean(axis=0)
        baseline_delta = np.maximum(0, controls + prior).mean(axis=0) - controls.mean(axis=0)
        observed_by_condition[key] = observed_delta
        modeled_by_condition[key] = modeled_delta
        baseline_by_condition[key] = baseline_delta
        compound = bundle.compounds[condition["compound_id"]]
        row = {**condition, "training_exposure": compound["training_exposure"],
               "exposure_evidence": compound["exposure_evidence"],
               "n_controls": len(controls), "n_treated": len(treated),
               **chemical.get(condition["compound_id"], {"similarity_bin": "not_computed",
                                                        "scaffold_status": "not_computed"})}
        obs_path = weights @ observed_delta
        for label, delta in (("model", modeled_delta), ("baseline", baseline_delta)):
            row.update({f"{label}_{k}": v for k, v in response_metrics(observed_delta, delta).items()})
            row.update({f"{label}_{k}": v for k, v in pathway_metrics(
                obs_path, weights @ delta, pathway_zero_threshold).items()})
        row["observed_response_rms"] = row.pop("model_observed_response_rms")
        row.pop("baseline_observed_response_rms")
        for metric in METRICS:
            a, b = row[f"model_{metric}"], row[f"baseline_{metric}"]
            row[f"gain_{metric}"] = None if a is None or b is None else a - b
        rows.append(row)
        for i, name in enumerate(names):
            pathway_rows.append({"condition_id": key, "compound_id": condition["compound_id"],
                                 "pathway": name, "observed_score": float(obs_path[i]),
                                 "model_score": float((weights @ modeled_delta)[i]),
                                 "baseline_score": float((weights @ baseline_delta)[i])})
    # Response-strength strata are descriptive, with cutoffs derived from train only.
    low, high = np.quantile(train_strength, [1 / 3, 2 / 3])
    for row in rows:
        strength = row["observed_response_rms"]
        row["response_band"] = "low" if strength < low else ("medium" if strength < high else "high")
    summaries = [compound_summary(rows, metric, bootstrap, seed) for metric in METRICS]
    strata = []
    for factor in ("similarity_bin", "scaffold_status", "training_exposure", "context", "response_band"):
        for value in sorted({row[factor] for row in rows}):
            subset = [row for row in rows if row[factor] == value]
            for metric in METRICS:
                strata.append({"factor": factor, "value": value,
                               **compound_summary(subset, metric, bootstrap, seed)})
    dose_rows = []
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["compound_id"], row["context"], float(row["time_h"]))].append(row)
    for (compound_id, context, time_h), selected in grouped.items():
        selected.sort(key=lambda row: float(row["dose_um"]))
        for before, after in zip(selected, selected[1:]):
            if float(before["dose_um"]) == float(after["dose_um"]):
                continue
            first, second = before["condition_id"], after["condition_id"]
            observed = weights @ (observed_by_condition[second] - observed_by_condition[first])
            item = {"compound_id": compound_id, "context": context, "time_h": time_h,
                    "from_dose_um": before["dose_um"], "to_dose_um": after["dose_um"]}
            for label, source in (("model", modeled_by_condition), ("baseline", baseline_by_condition)):
                delta = weights @ (source[second] - source[first])
                item.update({f"{label}_{k}": v for k, v in pathway_metrics(
                    observed, delta, pathway_zero_threshold).items()})
            dose_rows.append(item)
    warnings = [
        "A within-study split does not establish checkpoint-unseen or external generalization.",
        "Chemical similarity is to evaluation-study TRAIN compounds, not CellGemma's complete training corpus.",
        "Exposure labels and provenance are user-supplied assertions, not independently certified by this tool.",
        "Pathway scores are L1-normalized signed weighted response scores; they are not GSEA or calibrated PROGENy activity.",
        "Response-strength strata use observed test responses and are descriptive, not deployable failure predictions.",
        "Bootstrap intervals resample compounds conditional on this study; they do not model donor/study generalization.",
        "Undefined correlations are excluded pairwise and counted; no Normalized Recovery ceiling is estimated.",
        "Dose comparisons score observed adjacent-dose changes, never universal monotonicity.",
    ]
    if bundle.manifest["evidence_kind"] == "synthetic":
        warnings.insert(0, "SYNTHETIC DEMONSTRATION: no biological or CellGemma performance claim is supported.")
    warnings.extend(bundle.manifest.get("study_limitations", []))
    if any(item["coverage"] < 1 for item in coverage):
        warnings.append("Some pathway genes are unmapped; scores are renormalized on mapped weights. Inspect coverage.csv.")
    if len({row["compound_id"] for row in rows}) < 10:
        warnings.append("Fewer than 10 test compounds: uncertainty estimates are exploratory and may be unstable.")
    if prediction_meta["prediction_origin"] == "imported":
        warnings.append("Imported predictions: producer/model identity is declared metadata, not verified execution.")
    if prediction_meta.get("truncated_samples", 0):
        warnings.append("Some generations were truncated; these results do not represent complete-generation benchmarks.")
    if prediction_meta.get("discarded_output_tokens", 0):
        warnings.append("Generated tokens outside the dataset vocabulary were discarded; inspect raw prediction journals.")
    summary = {"schema_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
               "dataset": bundle.manifest, "prediction": prediction_meta,
               "n_genes": len(bundle.genes), "n_test_conditions": len(rows),
               "summary_metrics": summaries, "warnings": warnings,
               "analysis": {"bootstrap_samples": bootstrap, "seed": seed,
                            "pathway_zero_threshold": pathway_zero_threshold,
                            "response_band_train_cutoffs": [float(low), float(high)],
                            "fingerprint": None if skip_chemistry else "Morgan radius=2 bits=2048 chirality=true",
                            "baseline": "equal-training-condition global mean shift, clipped per control at zero",
                            "prior_sha256": array_digest(prior)},
               "input_hashes": bundle_hashes(bundle), "environment": environment()}
    output.mkdir(parents=True)
    write_json(output / "summary.json", summary)
    write_csv(output / "conditions.csv", rows)
    write_csv(output / "pathways.csv", pathway_rows)
    write_csv(output / "coverage.csv", coverage)
    write_csv(output / "strata.csv", [{**item, "paired_difference_ci95": str(item["paired_difference_ci95"])}
                                      for item in strata])
    write_csv(output / "dose_transitions.csv", dose_rows,
              list(dose_rows[0]) if dose_rows else ["compound_id", "context", "time_h", "from_dose_um", "to_dose_um"])
    np.savez_compressed(output / "prior.npz", genes=np.array(bundle.genes), mean_shift=prior)
    write_report(output, summary, rows, strata)
    return summary
