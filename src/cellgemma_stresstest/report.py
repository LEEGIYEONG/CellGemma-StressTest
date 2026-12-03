"""Self-contained HTML and Markdown with escaped user-supplied labels."""

from __future__ import annotations

from html import escape
from pathlib import Path


def formatted(value) -> str:
    if value is None:
        return "undefined"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def table(columns: list[str], rows: list[list]) -> str:
    head = "".join(f"<th>{escape(column)}</th>" for column in columns)
    body = "".join("<tr>" + "".join(f"<td>{escape(formatted(value))}</td>" for value in row)
                   + "</tr>" for row in rows)
    return f"<div class='table'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def write_report(output: Path, summary: dict, conditions: list[dict], strata: list[dict]) -> None:
    demo = summary["dataset"]["evidence_kind"] == "synthetic"
    title = "CellGemma-StressTest | " + ("Synthetic pipeline demonstration" if demo else "Study evaluation")
    metric_rows = [[item["metric"], item["model_mean"], item["baseline_mean"],
                    item["model_minus_baseline"], item["paired_difference_ci95"],
                    item["n_compounds"], item["n_paired_conditions"]]
                   for item in summary["summary_metrics"]]
    small_sample = any(item["n_compounds"] < 10 for item in summary["summary_metrics"])
    interval_label = "Bootstrap 2.5-97.5% (exploratory)" if small_sample else "95% paired bootstrap interval"
    columns = ["Metric", "Model", "Mean shift", "Model - baseline", interval_label, "Compounds", "Conditions"]
    interval_note = ("Small compound sample: the interval describes resampling these observed compounds; "
                     "it is not evidence of population-level statistical superiority." if small_sample else "")
    ranked = sorted(conditions, key=lambda row: (row["gain_pearson_delta"] is None,
                                                row["gain_pearson_delta"] or 0))
    condition_rows = [[row["condition_id"], row["compound_id"], row["context"],
                       row["training_exposure"], row.get("max_tanimoto_study_train"),
                       row["model_pearson_delta"], row["baseline_pearson_delta"], row["gain_pearson_delta"]]
                      for row in ranked]
    strata_rows = [[row["factor"], row["value"], row["n_compounds"], row["model_mean"],
                    row["baseline_mean"], row["model_minus_baseline"]]
                   for row in strata if row["metric"] == "pearson_delta"]
    warnings = "".join(f"<li>{escape(item)}</li>" for item in summary["warnings"])
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>""" + escape(title) + """</title>
<style>body{font:16px/1.6 system-ui,sans-serif;max-width:1200px;margin:40px auto;padding:0 24px;color:#182b40;background:#f6f8fb}
h1,h2{line-height:1.2}.badge{background:#173c5a;color:white;padding:12px 18px;border-radius:8px}
.warning{background:#fff1ce;padding:18px;border-radius:8px}.table{overflow:auto}table{border-collapse:collapse;background:white;width:100%;margin:16px 0}
td,th{padding:10px;border-bottom:1px solid #dce4ed;text-align:left;font-size:14px}th{background:#e6edf5}code{overflow-wrap:anywhere}
a{color:#1256a0}footer{margin:36px 0;color:#516579}</style><main>
<h1>""" + escape(title) + "</h1><p class='badge'>" + (
        "Synthetic inputs and synthetic predictions. This report demonstrates software behavior only." if demo
        else "Measured study inputs. Checkpoint exposure and model provenance remain declared evidence.") + "</p>"
    html += "<h2>Paired, compound-weighted estimates</h2><p>Higher correlation and direction match are better; lower RMSE is better. Differences are always model minus baseline. Undefined correlations remain missing.</p>"
    if interval_note:
        html += "<p class='warning'>" + escape(interval_note) + "</p>"
    html += table(columns, metric_rows)
    html += "<h2>Interpretation limits</h2><ul class='warning'>" + warnings + "</ul>"
    html += "<h2>Descriptive strata: Pearson change correlation</h2>"
    html += table(["Factor", "Value", "Compounds", "Model", "Baseline", "Difference"], strata_rows)
    html += "<h2>Conditions ordered by Pearson improvement</h2>"
    html += table(["Condition", "Compound", "Context", "Checkpoint exposure", "Study-train similarity",
                   "Model", "Baseline", "Difference"], condition_rows)
    html += "<h2>Reproducibility</h2><p>Dataset: <code>" + escape(summary["dataset"]["dataset_id"]) + "</code>. Model: <code>" + escape(summary["prediction"]["model_id"]) + "</code>. Revision: <code>" + escape(summary["prediction"]["model_revision"]) + "</code>.</p>"
    html += "<p>See summary.json for versions, hashes and settings; conditions.csv, pathways.csv, coverage.csv, strata.csv and dose_transitions.csv for inspectable results.</p>"
    html += "<footer>" + escape(summary["created_utc"]) + " | Research evaluation; no clinical interpretation.</footer></main></html>"
    (output / "report.html").write_text(html, encoding="utf-8")
    lines = [f"# {title}", "", f"Dataset: `{summary['dataset']['dataset_id']}`", "",
             "## Paired compound-weighted results", "", "| " + " | ".join(columns) + " |",
             "| " + " | ".join(["---"] * len(columns)) + " |"]
    for row in metric_rows:
        lines.append("| " + " | ".join(formatted(value) for value in row) + " |")
    lines.extend(["", "Higher correlation/direction match is better; lower RMSE is better.", "",
                  interval_note, "",
                  "## Interpretation limits", ""])
    lines.extend(f"- {item}" for item in summary["warnings"])
    lines.extend(["", "Full condition/stratum results: report.html and CSV files. Provenance: summary.json.", ""])
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")
