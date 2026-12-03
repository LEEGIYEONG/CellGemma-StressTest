"""Count import checks target normalization, matching, leakage and traceability."""
from copy import deepcopy

import numpy as np
import pytest
from scipy import sparse

from cellgemma_stresstest.cli import main
from cellgemma_stresstest.data import load_bundle, write_csv, write_json
from cellgemma_stresstest.ingest import import_counts, normalized_mean, prepare_counts


@pytest.fixture
def study():
    counts = np.array([[1, 1, 2], [3, 1, 0], [2, 1, 1], [1, 3, 0],
                       [1, 2, 1], [2, 0, 2], [0, 1, 3], [1, 0, 3]])
    ids = [f'cell{i}' for i in range(8)]
    cells = []
    for i in range(8):
        role = 'control' if i < 2 else 'treated'
        cells.append(dict(cell_id=ids[i], condition_id='' if role == 'control' else f'C{(i-2)//2}',
                          role=role, replicate_id='experiment1', control_group='vehicle1', context='A549', time_h=24))
    conditions = [dict(condition_id=f'C{i}', compound_id=f'D{i}', context='A549', dose_um=1,
                       time_h=24, split='train' if i == 0 else 'test', control_group='vehicle1') for i in range(3)]
    compounds = [dict(compound_id=f'D{i}', name=f'Fixture {i}', smiles='CCO', training_exposure='unknown',
                      exposure_evidence='Artificial input, no checkpoint claim') for i in range(3)]
    pathways = [dict(pathway='ARTIFICIAL', gene='TP53', weight=1)]
    config = dict(target_sum=10000, min_cells_per_profile=2, split_unit='compound',
                  counts_provenance='Artificial integer-count test fixture, not measured data',
                  control_matching='Same experiment, vehicle, context and time', replicate_definition='Artificial replicate label',
                  manifest=dict(dataset_id='raw-count-test', evidence_kind='synthetic', source='Generated test',
                                license='Test fixture', model_exposure_audit='No model used', pathway_resource='Artificial'))
    return counts, ['TP53', 'BAX', 'GAPDH'], ids, dict(cells=cells, conditions=conditions,
                                                  compounds=compounds, pathways=pathways, config=config)


def test_normalization_is_per_cell_before_average():
    counts = np.array([[1, 0, 1], [0, 9, 1]])
    expected = np.log1p(counts / counts.sum(axis=1)[:, None] * 10000).mean(axis=0)
    for matrix in (counts, sparse.csr_matrix(counts)):
        np.testing.assert_allclose(normalized_mean(matrix, [0, 1], 10000, chunk_size=1), expected)
    assert not np.allclose(expected, np.log1p(counts.sum(axis=0) / counts.sum() * 10000))


@pytest.mark.parametrize('bad', [np.array([[1., .1, 2.]]), np.array([[0., 0., 0.]]),
                                  np.array([[np.nan, 1., 1.]]), np.array([[-1., 2., 2.]])])
def test_rejects_normalized_invalid_or_empty_counts(bad):
    with pytest.raises(ValueError):
        normalized_mean(bad, [0], 10000)


def test_sparse_dense_and_row_permutation_preserve_result(study):
    counts, genes, ids, options = study
    reference = prepare_counts(counts, genes, ids, **options)
    order = np.arange(len(ids))[::-1]
    result = prepare_counts(sparse.csr_matrix(counts[order]), genes, [ids[i] for i in order], **options)
    np.testing.assert_allclose(result[2], reference[2])
    assert result[3]['unique_control_groups'] == 1
    assert result[3]['control_profile_uses'] == 3
    assert result[3]['profiles'][0]['cell_ids'] == ['cell0', 'cell1']


def test_refuses_cross_replicate_control_and_time_mismatch(study):
    counts, genes, ids, options = study
    options['cells'][2]['replicate_id'] = 'experiment2'
    options['cells'][3]['replicate_id'] = 'experiment2'
    with pytest.raises(ValueError, match='No matched control'):
        prepare_counts(counts, genes, ids, **options)
    options['cells'][2]['replicate_id'] = 'experiment1'
    options['cells'][3]['replicate_id'] = 'experiment1'
    options['cells'][2]['time_h'] = 48
    with pytest.raises(ValueError, match='context/time'):
        prepare_counts(counts, genes, ids, **options)


def test_compound_split_cannot_contain_same_drug_in_both_sets(study):
    counts, genes, ids, options = study
    options['conditions'][1]['compound_id'] = 'D0'
    with pytest.raises(ValueError, match='Compound appears'):
        prepare_counts(counts, genes, ids, **options)


def test_low_cell_count_is_not_silently_dropped(study):
    counts, genes, ids, options = study
    options['config']['min_cells_per_profile'] = 3
    with pytest.raises(ValueError, match='below minimum'):
        prepare_counts(counts, genes, ids, **options)


def write_inputs(tmp_path, study):
    counts, genes, ids, options = study
    metadata = tmp_path / 'metadata'
    metadata.mkdir()
    write_json(metadata / 'import.json', options['config'])
    for name in ('cells', 'conditions', 'compounds', 'pathways'):
        write_csv(metadata / f'{name}.csv', options[name])
    source = tmp_path / 'counts.npz'
    np.savez_compressed(source, genes=genes, cell_ids=ids, counts=counts)
    return source, metadata


def test_cli_npz_import_validates_and_hashes_all_inputs(tmp_path, study):
    source, metadata = write_inputs(tmp_path, study)
    output = tmp_path / 'bundle'
    assert main(['import-counts', str(source), '--metadata', str(metadata), '--output', str(output)]) == 0
    bundle = load_bundle(output)
    audit = bundle.manifest['import_provenance']
    assert len(audit['source_hashes']) == 6
    assert audit['selected_cells'] == 8
    assert audit['excluded_cells'] == 0
    assert bundle.expression.shape == (6, 3)
    with pytest.raises(ValueError, match='already exists'):
        import_counts(source, metadata, output)


def test_invalid_bundle_is_not_promoted(tmp_path, study):
    options = deepcopy(study[3])
    options['compounds'][0]['training_exposure'] = 'unsupported'
    source, metadata = write_inputs(tmp_path, (*study[:3], options))
    output = tmp_path / 'bundle'
    with pytest.raises(ValueError, match='training_exposure'):
        import_counts(source, metadata, output)
    assert not output.exists()
    assert not list(tmp_path.glob('.counts-import-*'))


def test_h5ad_backed_layer_and_gene_mapping(tmp_path, study):
    ad = pytest.importorskip('anndata')
    counts, genes, ids, _ = study
    source, metadata = write_inputs(tmp_path, study)
    data = ad.AnnData(sparse.csr_matrix(counts * 0.1))
    data.layers['counts'] = sparse.csr_matrix(counts)
    data.obs_names = ids
    data.var['symbol'] = genes
    h5ad = tmp_path / 'counts.h5ad'
    data.write_h5ad(h5ad)
    output = tmp_path / 'bundle'
    import_counts(h5ad, metadata, output, layer='counts', gene_column='symbol')
    expected = prepare_counts(*study[:3], **study[3])[2]
    np.testing.assert_allclose(load_bundle(output).expression, expected)
    data.X = sparse.csr_matrix(counts)
    backed_source = tmp_path / 'backed-x.h5ad'
    data.write_h5ad(backed_source)
    import_counts(backed_source, metadata, tmp_path / 'backed-bundle', gene_column='symbol')
    np.testing.assert_allclose(load_bundle(tmp_path / 'backed-bundle').expression, expected)
    # Accidentally importing log-normalized X is rejected, rather than normalized twice.
    with pytest.raises(ValueError, match='integer raw counts'):
        import_counts(h5ad, metadata, tmp_path / 'wrong', gene_column='symbol')
