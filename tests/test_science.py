import json
from pathlib import Path

import numpy as np
import pytest

from cellgemma_stresstest.data import (array_digest, fit_mean_shift, load_bundle,
                                      load_predictions, write_json)
from cellgemma_stresstest.demo import make_demo
from cellgemma_stresstest.evaluate import evaluate
from cellgemma_stresstest.inference import (build_prompt, parse_signed_genes,
                                           reconstruction_features)
from cellgemma_stresstest.metrics import (compound_summary, correlation,
                                         pathway_matrix, pathway_metrics)
from cellgemma_stresstest.runtime import assess_devices


@pytest.fixture
def demo(tmp_path):
    return make_demo(tmp_path / "bundle")


def test_prior_cannot_see_test_outcomes(demo):
    bundle = load_bundle(demo)
    original = fit_mean_shift(bundle)
    for i, row in enumerate(bundle.profiles):
        if row["role"] == "treated" and bundle.conditions[row["condition_id"]]["split"] == "test":
            bundle.expression[i] += 1000
    np.testing.assert_array_equal(fit_mean_shift(bundle), original)


def test_condition_weighting_not_cell_weighting(demo):
    bundle = load_bundle(demo)
    prior = fit_mean_shift(bundle)
    index = next(i for i, row in enumerate(bundle.profiles)
                 if bundle.conditions[row["condition_id"]]["split"] == "train"
                 and row["role"] == "treated")
    condition_id = bundle.profiles[index]["condition_id"]
    # Replicating every profile within a condition cannot change its contribution.
    selected = [i for i, row in enumerate(bundle.profiles) if row["condition_id"] == condition_id]
    old_rows = [dict(bundle.profiles[i]) for i in selected]
    old_values = bundle.expression[selected].copy()
    bundle.profiles.extend(old_rows * 4)
    bundle.sample_ids.extend(["extra"] * (len(old_rows) * 4))
    bundle.expression = np.vstack([bundle.expression, np.tile(old_values, (4, 1))])
    np.testing.assert_allclose(fit_mean_shift(bundle), prior, atol=1e-14)


def test_pairwise_compound_summary_not_pseudoreplication():
    rows = [{"compound_id": "A", "model_pearson_delta": 1., "baseline_pearson_delta": 0.}] * 100
    rows += [{"compound_id": "B", "model_pearson_delta": 0., "baseline_pearson_delta": 0.}]
    result = compound_summary(rows, "pearson_delta", 1000, 42)
    assert result["model_mean"] == .5
    assert result["n_compounds"] == 2
    assert result["n_paired_conditions"] == 101
    assert result == compound_summary(rows, "pearson_delta", 1000, 42)


def test_undefined_correlation_is_not_zero():
    assert correlation(np.ones(5), np.arange(5)) is None
    result = compound_summary([
        {"compound_id": "A", "model_pearson_delta": .9, "baseline_pearson_delta": None},
        {"compound_id": "B", "model_pearson_delta": .4, "baseline_pearson_delta": .2},
    ], "pearson_delta", 100, 1)
    assert result["n_paired_conditions"] == 1
    assert result["model_mean"] == .4
    assert result["paired_difference_ci95"] is None


def test_pathway_identical_inputs_and_missing_coverage():
    names, matrix, coverage = pathway_matrix(["A", "B", "C"], [
        {"pathway": "P", "gene": "A", "weight": "1"},
        {"pathway": "P", "gene": "B", "weight": "-1"},
        {"pathway": "P", "gene": "MISSING", "weight": "1"},
    ])
    assert names == ["P"]
    assert coverage[0]["coverage"] == 2 / 3
    np.testing.assert_allclose(matrix @ np.array([2., 0., 3.]), [1.])
    result = pathway_metrics(np.array([1., -2., .5]), np.array([1., -2., .5]), 1e-6)
    assert result["pathway_spearman"] == pytest.approx(1)
    assert result["pathway_direction_match"] == 1
    assert result["pathway_rmse"] == 0


def test_signed_ranks_are_relative_and_directional():
    indices, features, values, discarded = reconstruction_features(
        "+B -A +C UNKNOWN", ["A", "B", "C"], np.array([2., 3., 4.]))
    assert indices == [1, 2, 0]
    np.testing.assert_array_equal(features[:, :4], [[1, 0, 2, 1], [1, 1, 2, 1], [0, 0, 2, 1]])
    np.testing.assert_array_equal(values, [3, 4, 2])
    assert discarded == ["UNKNOWN"]
    with pytest.raises(ValueError, match="conflicting"):
        parse_signed_genes("+A -A", ["A", "B", "C"])


def test_official_duplicate_policy_preserves_ranks_and_last_residual():
    torch = pytest.importorskip("torch")
    from cellgemma_stresstest.inference import reconstruct_expression
    from cellgemma_stresstest.official_smoke import output_audit

    class RankDecoder:
        def __call__(self, features, values):
            return ((2 * features[:, 0] - 1) * (features[:, 1] + 1)).view(-1, 1)

    text, genes = "+A +B +A -C", ["A", "B", "C"]
    baseline = np.array([2., 3., 4.])
    predicted, discarded = reconstruct_expression(text, genes, baseline, RankDecoder(),
                                                  duplicate_policy="official-last")
    np.testing.assert_array_equal(predicted, [5., 5., 3.])
    assert discarded == []
    audit = output_audit(text, genes)
    assert audit["n_known_entries"] == 4
    assert audit["n_unique_known_genes"] == 3
    assert audit["same_sign_repeat_occurrences"] == 1
    assert audit["conflicting_genes"] == []
    # Explicit opt-in must not weaken the measured-study strict default.
    with pytest.raises(ValueError, match="conflicting"):
        reconstruct_expression(text, genes, baseline, RankDecoder())


def test_official_policy_matches_reference_scatter_with_conflicting_signs():
    torch = pytest.importorskip("torch")
    from cellgemma_stresstest.inference import reconstruct_expression

    class Decoder:
        def __call__(self, features, values):
            return ((2 * features[:, 0] - 1) * (features[:, 1] + 1) / 10).view(-1, 1)

    text, genes = "+A -B +A -A +C -B", ["A", "B", "C"]
    baseline = np.array([2., 3., 4.])
    # Independent literal implementation of the documented directional lists.
    up = [token[1:] for token in text.split() if token.startswith("+")]
    down = [token[1:] for token in text.split() if token.startswith("-")]
    indices, features, values = [], [], []
    for direction, sequence in ((1., up), (0., down)):
        for rank, gene in enumerate(sequence):
            index = genes.index(gene)
            indices.append(index)
            values.append(baseline[index])
            features.append([direction, rank, len(up), len(down)] + [0.] * 7 + [1.])
    delta = Decoder()(torch.tensor(features), torch.tensor(values)).numpy().ravel()
    reference_residual = np.zeros_like(baseline)
    reference_residual[indices] = delta
    predicted, _ = reconstruct_expression(text, genes, baseline, Decoder(), duplicate_policy="official-last")
    np.testing.assert_allclose(predicted, baseline + reference_residual)


def test_prompt_no_double_bos_and_no_test_outcomes():
    prompt = build_prompt({"dose_um": "0.5"}, {"name": "Drug", "smiles": "CCO"},
                          ["A", "B", "C"], np.array([1, 3, 2]), np.array([3, 2, 1]))
    assert prompt.count("<bos>") == 1
    assert "Source: B C A" in prompt
    assert "Mean Global prediction: A B C" in prompt
    assert "Concentration: 0.5 uM" in prompt
    with pytest.raises(ValueError, match="newlines"):
        build_prompt({"dose_um": "1"}, {"name": "Drug\nTarget:", "smiles": "CCO"},
                     ["A", "B", "C"], np.ones(3), np.ones(3))


def test_prediction_gene_order_and_hashes_guard_alignment(demo):
    bundle = load_bundle(demo)
    path = demo / "predictions.npz"
    load_predictions(bundle, path)
    with np.load(path) as data:
        matrix, ids, genes = data["expression"], data["sample_ids"], data["genes"]
    np.savez(path, expression=matrix, sample_ids=ids, genes=genes[::-1])
    with pytest.raises(ValueError, match="gene order"):
        load_predictions(bundle, path)


def test_changed_bundle_rejects_stale_predictions(demo):
    bundle = load_bundle(demo)
    (demo / "pathways.csv").write_text((demo / "pathways.csv").read_text() + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="hashes"):
        load_predictions(bundle, demo / "predictions.npz")


def test_exposure_claim_needs_evidence(demo):
    text = (demo / "compounds.csv").read_text(encoding="utf-8")
    text = text.replace("unknown,Synthetic fixture; no checkpoint exposure claim", "unseen,")
    (demo / "compounds.csv").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="exposure_evidence"):
        load_bundle(demo)


def test_condition_cannot_cross_split_by_renaming(demo):
    import csv
    from cellgemma_stresstest.data import write_csv
    with (demo / "conditions.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    rows.append({**rows[0], "condition_id": "renamed_train_condition", "split": "test"})
    write_csv(demo / "conditions.csv", rows)
    with pytest.raises(ValueError, match="Duplicate compound"):
        load_bundle(demo)


def test_reconstruction_keeps_omitted_genes_and_bounds_negative_effects():
    torch = pytest.importorskip("torch")
    from cellgemma_stresstest.inference import reconstruct_expression

    class NegativeDecoder:
        def __call__(self, features, values):
            return -values.view(-1, 1) * .75

    baseline = np.array([2., 4., 6.])
    prediction, discarded = reconstruct_expression("-A NOT_A_GENE", ["A", "B", "C"], baseline, NegativeDecoder())
    np.testing.assert_allclose(prediction, [.5, 4, 6])
    assert discarded == ["NOT_A_GENE"]


def test_released_decoder_layout_and_numerical_bound(tmp_path):
    torch = pytest.importorskip("torch")
    st = pytest.importorskip("safetensors.torch")
    from cellgemma_stresstest.inference import load_decoder
    # Construct deterministic released-layout weights without any model download.
    width, hidden = 13, 32
    state = {}
    for prefix in ("bn0", "mlp.0"):
        for suffix, value in (("weight", torch.ones(width)), ("bias", torch.zeros(width)),
                              ("running_mean", torch.zeros(width)), ("running_var", torch.ones(width)),
                              ("num_batches_tracked", torch.tensor(0))):
            state[f"{prefix}.{suffix}"] = value.clone()
    for index, ins, outs in ((1, 13, 32), (3, 32, 32), (5, 32, 32), (7, 32, 1)):
        state[f"mlp.{index}.weight"] = torch.zeros((outs, ins))
        state[f"mlp.{index}.bias"] = torch.zeros(outs)
    state["mlp.7.bias"][:] = -100
    write_json(tmp_path / "config.json", {"input_dim": 12, "hidden_dims": [32, 32, 32]})
    st.save_file(state, str(tmp_path / "model.safetensors"))
    decoder = load_decoder(tmp_path)
    with torch.inference_mode():
        baseline = torch.tensor([0., 1., 10.])
        reconstructed = baseline + decoder(torch.zeros(3, 12), baseline).flatten()
    assert torch.isfinite(reconstructed).all()
    assert float(reconstructed.min()) >= -1e-6


def test_source_archive_excludes_local_credentials_and_data(tmp_path):
    import importlib.util
    import zipfile
    script = Path(__file__).resolve().parents[1] / "scripts" / "package_kaggle.py"
    spec = importlib.util.spec_from_file_location("package_kaggle", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = tmp_path / "project"
    (root / "src").mkdir(parents=True)
    (root / "src" / "safe.py").write_text("print('safe')\n")
    (root / "HF_token.txt").write_text("NOT_A_REAL_TOKEN")
    (root / "kaggle_api_key.txt").write_text("NOT_A_REAL_KEY")
    (root / "data").mkdir()
    (root / "data" / "private.csv").write_text("private")
    output = tmp_path / "archive.zip"
    module.package(root, output)
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {"src/safe.py", "source-manifest.json"}


def test_bf16_preflight_no_silent_t4_or_low_memory_fallback():
    t4 = {"index": 0, "name": "T4", "native_bf16": False, "free_gib": 15.}
    result = assess_devices([t4, {**t4, "index": 1}], True)
    assert not result["ready"]
    assert any("native BF16" in reason for reason in result["reasons"])
    ampere = {"index": 0, "name": "A100", "native_bf16": True, "free_gib": 39.}
    assert assess_devices([ampere], True)["ready"]
    assert not assess_devices([{**ampere, "free_gib": 6.}], True)["ready"]
    assert not assess_devices([ampere], False)["ready"]


def test_end_to_end_report_has_honest_synthetic_status_and_no_nan(demo, tmp_path):
    output = tmp_path / "report"
    result = evaluate(demo, demo / "predictions.npz", output, bootstrap=100, skip_chemistry=True)
    assert result["n_test_conditions"] == 24
    assert result["summary_metrics"][0]["n_compounds"] == 8
    assert "SYNTHETIC DEMONSTRATION" in result["warnings"][0]
    assert "Synthetic pipeline demonstration" in (output / "report.html").read_text()
    assert "Bootstrap 2.5-97.5% (exploratory)" in (output / "report.html").read_text()
    assert "not evidence of population-level statistical superiority" in (output / "report.html").read_text()
    assert len((output / "dose_transitions.csv").read_text().splitlines()) == 17
    json.loads((output / "summary.json").read_text(), parse_constant=lambda x: pytest.fail(x))
    assert result["analysis"]["prior_sha256"] == array_digest(fit_mean_shift(load_bundle(demo)))


def test_chemistry_scaffold_not_tanimoto_identity(demo):
    pytest.importorskip("rdkit")
    from cellgemma_stresstest.chemistry import structural_annotations
    bundle = load_bundle(demo)
    result = structural_annotations(bundle.compounds, {"CMP00", "CMP01", "CMP02", "CMP03"})
    assert result["CMP00"]["max_tanimoto_study_train"] == 1
    assert result["CMP00"]["scaffold_status"] == "acyclic_no_scaffold"
    assert result["CMP07"]["scaffold_status"] == "present_in_study_train"
    assert result["CMP06"]["scaffold_status"] == "absent_from_study_train"


def test_equivalent_numeric_times_preserve_dose_transitions(demo, tmp_path):
    from cellgemma_stresstest.data import bundle_hashes, read_json, write_csv
    bundle = load_bundle(demo)
    conditions = list(bundle.conditions.values())
    for i, condition in enumerate(conditions):
        condition['time_h'] = '24.0' if i % 2 else '24'
    write_csv(demo / 'conditions.csv', conditions)
    meta_path = demo / 'predictions.metadata.json'
    meta = read_json(meta_path)
    meta['input_hashes'] = bundle_hashes(load_bundle(demo))
    write_json(meta_path, meta)
    output = tmp_path / 'numeric-times'
    evaluate(demo, demo / 'predictions.npz', output, bootstrap=100, skip_chemistry=True)
    assert len((output / 'dose_transitions.csv').read_text().splitlines()) == 17
