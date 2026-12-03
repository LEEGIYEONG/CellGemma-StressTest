"""Explicit condition-level metrics and compound-clustered paired estimates."""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata


def correlation(x: np.ndarray, y: np.ndarray, *, ranked: bool = False) -> float | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or not np.isfinite(x).all() or not np.isfinite(y).all():
        return None
    if ranked:
        x, y = rankdata(x), rankdata(y)
    x, y = x - x.mean(), y - y.mean()
    denominator = float(np.linalg.norm(x) * np.linalg.norm(y))
    if denominator <= 1e-12:
        return None
    return float(np.clip(np.dot(x, y) / denominator, -1.0, 1.0))


def response_metrics(observed: np.ndarray, predicted: np.ndarray) -> dict:
    """Both inputs are deltas from the same condition-matched control mean."""
    return {
        "pearson_delta": correlation(observed, predicted),
        "rmse_delta": float(np.sqrt(np.mean((observed - predicted) ** 2))),
        "observed_response_rms": float(np.sqrt(np.mean(observed ** 2))),
    }


def pathway_matrix(genes: list[str], rows: list[dict]) -> tuple[list[str], np.ndarray, list[dict]]:
    """Signed weighted response scores, L1-normalized on mapped genes (not GSEA)."""
    names = sorted({row["pathway"] for row in rows})
    gene_index = {gene: i for i, gene in enumerate(genes)}
    matrix, coverage = [], []
    for name in names:
        selected = [row for row in rows if row["pathway"] == name]
        weights = np.zeros(len(genes))
        mapped = 0
        for row in selected:
            if row["gene"] in gene_index:
                weights[gene_index[row["gene"]]] = float(row["weight"])
                mapped += 1
        coverage.append({"pathway": name, "n_resource_genes": len(selected),
                         "n_mapped_genes": mapped, "coverage": mapped / len(selected)})
        if mapped == 0:
            raise ValueError(f"Pathway {name} has no mapped genes")
        matrix.append(weights / np.sum(np.abs(weights)))
    return names, np.array(matrix), coverage


def pathway_metrics(observed: np.ndarray, predicted: np.ndarray,
                    zero_threshold: float) -> dict:
    active = np.abs(observed) > zero_threshold
    return {
        "pathway_spearman": correlation(observed, predicted, ranked=True),
        "pathway_direction_match": (float(np.mean(np.sign(observed[active]) == np.sign(predicted[active])))
                                    if active.any() else None),
        "pathway_rmse": float(np.sqrt(np.mean((observed - predicted) ** 2))),
        "n_direction_pathways": int(active.sum()),
    }


def compound_summary(rows: list[dict], metric: str, n_bootstrap: int, seed: int) -> dict:
    """Paired complete cases; equal condition means within compound, equal compounds.

    Resample compounds, never cells. This estimates variation across sampled
    compounds conditional on this study; donor/study generalization is not implied.
    """
    paired = [row for row in rows if row[f"model_{metric}"] is not None
              and row[f"baseline_{metric}"] is not None]
    compound_ids = sorted({row["compound_id"] for row in paired})
    means = []
    for compound_id in compound_ids:
        selected = [row for row in paired if row["compound_id"] == compound_id]
        means.append([np.mean([row[f"model_{metric}"] for row in selected]),
                      np.mean([row[f"baseline_{metric}"] for row in selected])])
    result = {"metric": metric, "n_conditions_total": len(rows),
              "n_paired_conditions": len(paired), "n_compounds": len(compound_ids),
              "model_mean": None, "baseline_mean": None, "model_minus_baseline": None,
              "paired_difference_ci95": None,
              "weighting": "equal compounds, equal eligible conditions within compound"}
    if not means:
        return result
    values = np.array(means)
    differences = values[:, 0] - values[:, 1]
    result.update(model_mean=float(values[:, 0].mean()), baseline_mean=float(values[:, 1].mean()),
                  model_minus_baseline=float(differences.mean()))
    if len(means) >= 2:
        rng = np.random.default_rng(seed)
        boot = np.array([rng.choice(differences, size=len(means), replace=True).mean()
                         for _ in range(n_bootstrap)])
        result["paired_difference_ci95"] = np.quantile(boot, [0.025, 0.975]).tolist()
    return result
