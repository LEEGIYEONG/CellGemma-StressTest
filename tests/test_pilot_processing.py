"""Scientific invariants for the measured pilot's distinct processing route."""
import importlib.util
from pathlib import Path
import numpy as np
import pytest


def load_builder(monkeypatch):
    pytest.importorskip('anndata')
    directory=Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(directory))
    spec=importlib.util.spec_from_file_location('pilot_builder',directory/'build_sciplex_pilot.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_balanced_microbulks_sum_counts_before_normalization(monkeypatch):
    builder=load_builder(monkeypatch)
    rng=np.random.default_rng(123)
    counts=rng.poisson(np.array([1.,5.,20.,10.]),size=(30,4))
    expression,labels=builder.microbulks(counts)
    assert sorted(np.bincount(labels))==[10,10,10]
    pooled=np.stack([counts[labels==i].sum(0) for i in range(3)])
    np.testing.assert_allclose(expression,np.log1p(pooled/pooled.sum(1)[:,None]*1063))
    np.testing.assert_allclose(np.expm1(expression).sum(1),1063)
    second,second_labels=builder.microbulks(counts)
    np.testing.assert_array_equal(second_labels,labels)
    np.testing.assert_array_equal(second,expression)


def test_microbulk_rejects_invalid_counts_and_insufficient_profiles(monkeypatch):
    builder=load_builder(monkeypatch)
    with pytest.raises(ValueError,match='>=3'):
        builder.microbulks(np.ones((20,4)))
    with pytest.raises(ValueError,match='integers'):
        builder.microbulks(np.ones((30,4))*.5)


def test_rep2_sampling_is_order_invariant_unique_and_nested(monkeypatch):
    pytest.importorskip('anndata')
    directory=Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(directory))
    spec=importlib.util.spec_from_file_location('replicate_builder',directory/'prepare_replicate_study.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=list(range(400))
    full=module.select_rows(rows,240,'CONTROL_plate35')
    assert module.select_rows(rows[::-1],240,'CONTROL_plate35')==full
    assert module.select_rows(rows,30,'CONTROL_plate35')==full[:30]
    assert len(full)==len(set(full))==240
    with pytest.raises(ValueError,match='insufficient'):
        module.select_rows(rows[:20],30,'treated')


def test_full_source_recovery_recreates_missing_integrity_record(monkeypatch,tmp_path):
    import hashlib,json
    directory=Path(__file__).resolve().parents[1]/'scripts';monkeypatch.syspath_prepend(str(directory))
    spec=importlib.util.spec_from_file_location('full_source_fetcher',directory/'fetch_original_sciplex.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    data=b'Artificial HDF5 download-completion fixture'
    path=tmp_path/'SrivatsanTrapnell2020_sciplex3.h5ad';path.write_bytes(data)
    monkeypatch.setattr(module,'PUBLISHED_MD5',hashlib.md5(data).hexdigest())
    monkeypatch.setattr(module,'SIZE',len(data))
    assert module.fetch(tmp_path)==path
    record=json.loads((tmp_path/'full-source-verification.json').read_text())
    assert record['full_file_md5_verified'] is True
    assert record['sha256']==hashlib.sha256(data).hexdigest()
