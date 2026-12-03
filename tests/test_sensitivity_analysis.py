"""Guard against selective seed reporting and incomplete-grid conclusions."""
import importlib.util
import json
from pathlib import Path
import pytest


def load_analysis():
    path=Path(__file__).resolve().parents[1]/'scripts/analyze_generation_sensitivity.py'
    spec=importlib.util.spec_from_file_location('sensitivity_analysis',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))


def test_incomplete_grid_cannot_resolve_sensitivity(tmp_path):
    put(tmp_path/'plan.json',dict(seeds=[42],conditions=['a']))
    put(tmp_path/'completion.json',dict(complete=False,completed=0))
    with pytest.raises(ValueError,match='Incomplete grid'):
        load_analysis().analyze(tmp_path,tmp_path/'analysis')


def test_analysis_keeps_unfavorable_seeds_and_compound_units(tmp_path):
    source=tmp_path/'source';output=tmp_path/'analysis'
    plan=dict(seeds=[42,1729,20261204],budgets=[2048,4096,8192],conditions=['a','b','c','d'],prior_sha256='prior',bundle_hashes={'x':'hash'})
    put(source/'plan.json',plan);put(source/'completion.json',dict(complete=True,completed=12))
    for seed,difference in zip(plan['seeds'],[-.01,.02,.03]):
        for budget in plan['budgets']:
            folder=source/f'seed-{seed}/budget-{budget}'
            put(folder/'diagnostics.json',[dict(condition_id=c,seed=seed,budget=budget,terminated=budget==8192) for c in plan['conditions']])
            metrics=[dict(metric=name,n_compounds=2,n_conditions_total=4,model_mean=.1+difference,baseline_mean=.1,model_minus_baseline=difference) for name in ['pearson_delta','rmse_delta']]
            put(folder/'evaluation/summary.json',dict(analysis={'prior_sha256':'prior'},input_hashes={'x':'hash'},summary_metrics=metrics))
    load_analysis().analyze(source,output)
    conclusion=json.loads((output/'conclusion.json').read_text())
    assert conclusion['n_seeds']==3 and conclusion['n_favorable_rmse_seeds']==1
    assert conclusion['long_budget_terminated']==12
    assert conclusion['complete_generation_claim_allowed']
    import csv
    with (output/'seed-variation.csv').open() as stream:rows=list(csv.DictReader(stream))
    assert float(rows[0]['mean_difference'])==pytest.approx(.04/3)
    assert float(rows[0]['minimum'])==-.01 and float(rows[0]['maximum'])==.03
