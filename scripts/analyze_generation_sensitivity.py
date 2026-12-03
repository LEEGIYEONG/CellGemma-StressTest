"""Analyze the complete frozen grid without treating seeds as biological replicates."""
from pathlib import Path
import argparse
import json
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import write_csv,write_json


def analyze(source,output):
    plan=json.loads((source/'plan.json').read_text())
    completion=json.loads((source/'completion.json').read_text())
    if not completion['complete'] or completion['completed']!=len(plan['conditions'])*len(plan['seeds']):
        raise ValueError('Incomplete grid: retain partial records, do not resolve the full-grid question')
    if output.exists():raise ValueError('Choose a fresh analysis output')
    rows=[];diagnostics=[];summaries={}
    for seed in plan['seeds']:
        for budget in plan['budgets']:
            folder=source/f'seed-{seed}/budget-{budget}'
            s=json.loads((folder/'evaluation/summary.json').read_text())
            if s['analysis']['prior_sha256']!=plan['prior_sha256'] or s['input_hashes']!=plan['bundle_hashes']:
                raise ValueError('Frozen input mismatch')
            d=json.loads((folder/'diagnostics.json').read_text());diagnostics.extend(d)
            if sorted(x['condition_id'] for x in d)!=plan['conditions']:raise ValueError('Missing condition')
            summaries[(seed,budget)]={r['metric']:r for r in s['summary_metrics']}
            for m in s['summary_metrics']:
                if m['n_compounds']!=2 or m['n_conditions_total']!=4:raise ValueError('Unexpected biological units')
                rows.append(dict(seed=seed,budget=budget,metric=m['metric'],model=m['model_mean'],baseline=m['baseline_mean'],
                    difference=m['model_minus_baseline'],terminated=sum(x['terminated'] for x in d),conditions=4,compounds=2))
    aggregate=[];paired=[]
    for metric in summaries[(plan['seeds'][0],plan['budgets'][0])]:
        baselines=[m[metric]['baseline_mean'] for m in summaries.values()]
        if not np.allclose(baselines,baselines[0],rtol=0,atol=1e-12):
            raise ValueError('Baseline changed across the fixed input grid')
    for budget in plan['budgets']:
        for metric in summaries[(plan['seeds'][0],budget)]:
            selected=[r for r in rows if r['budget']==budget and r['metric']==metric]
            values=np.array([r['difference'] for r in selected])
            aggregate.append(dict(budget=budget,metric=metric,n_seeds=len(values),mean_difference=float(values.mean()),
                seed_sd=float(values.std(ddof=1)),minimum=float(values.min()),maximum=float(values.max()),
                interpretation='Algorithmic seed variation, not biological uncertainty'))
    for seed in plan['seeds']:
        for budget in plan['budgets'][1:]:
            for metric in summaries[(seed,budget)]:
                long=summaries[(seed,budget)][metric]['model_mean'];short=summaries[(seed,plan['budgets'][0])][metric]['model_mean']
                paired.append(dict(seed=seed,budget=budget,reference_budget=plan['budgets'][0],metric=metric,model_change=long-short))
    output.mkdir(parents=True);write_csv(output/'seed-metrics.csv',rows);write_csv(output/'seed-variation.csv',aggregate)
    write_csv(output/'paired-budget-changes.csv',paired)
    # Audit lists stay JSON rather than embedding variable-length identities into CSV.
    write_json(output/'diagnostics.json',diagnostics)
    long=[r for r in rows if r['budget']==max(plan['budgets']) and r['metric']=='rmse_delta']
    conclusion=dict(n_favorable_rmse_seeds=sum(r['difference']<0 for r in long),n_seeds=len(long),
        long_budget=max(plan['budgets']),long_budget_terminated=sum(d['terminated'] for d in diagnostics if d['budget']==max(plan['budgets'])),
        long_budget_trajectories=len(plan['seeds'])*len(plan['conditions']),
        scope='Descriptive fixed four-condition sensitivity; two compounds; unknown checkpoint exposure',
        complete_generation_claim_allowed=all(d['terminated'] for d in diagnostics if d['budget']==max(plan['budgets'])))
    write_json(output/'conclusion.json',conclusion)
    lines=['# Generation length and seed sensitivity','',
        '| Budget | Seed | Pearson r: model / baseline | RMSE: model / baseline | Terminated /4 |',
        '| --- | --- | --- | --- | --- |']
    for budget in plan['budgets']:
        for seed in plan['seeds']:
            m=summaries[(seed,budget)];r=m['pearson_delta'];e=m['rmse_delta']
            n=sum(d['terminated'] for d in diagnostics if d['seed']==seed and d['budget']==budget)
            lines.append(f"| {budget} | {seed} | {r['model_mean']:.6f} / {r['baseline_mean']:.6f} | {e['model_mean']:.6f} / {e['baseline_mean']:.6f} | {n} |")
    lines.extend(['','Seed variation is computational, not biological replication. Prefix budgets share trajectories. All conditions and seeds are retained.',
        'Stopped output is not evidence of biological correctness. If any longest-budget trajectory is censored, complete-generation conclusions remain unresolved.',
        'Metric directions may disagree. No statistical superiority, independent OOD, mechanistic or clinical claim is established.'])
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('\n'.join(lines))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();analyze(a.source,a.output)
