"""Independently reconstruct saved GPU outputs and recompute basic measured metrics."""
from pathlib import Path
import argparse
import json
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from cellgemma_stresstest.data import load_bundle,load_predictions,fit_mean_shift,sha256,write_json,bundle_hashes
from cellgemma_stresstest.inference import load_decoder,reconstruct_expression


def numerical_difference(a,b):
    if isinstance(a,dict):
        if set(a)!=set(b):raise ValueError('Metric field mismatch')
        return max((numerical_difference(a[k],b[k]) for k in a),default=0.)
    if isinstance(a,list):
        if len(a)!=len(b):raise ValueError('Metric length mismatch')
        return max((numerical_difference(x,y) for x,y in zip(a,b)),default=0.)
    if isinstance(a,(float,int)) and isinstance(b,(float,int)):
        return abs(a-b)
    if a!=b:raise ValueError('Non-numeric metric mismatch')
    return 0.


def verify(bundle:Path, downloaded:Path, local:Path, decoder_dir:Path):
    b=load_bundle(bundle)
    predictions,meta=load_predictions(b,downloaded/'measured-pilot/predictions.npz')
    prior=fit_mean_shift(b);decoder=load_decoder(decoder_dir)
    records=[json.loads(x) for x in (downloaded/'measured-pilot/responses.jsonl').read_text().splitlines()]
    if {r['sample_id'] for r in records}!=set(predictions) or len(records)!=len(predictions):
        raise ValueError('Raw journals must cover every prediction exactly once')
    by_id={sid:i for i,sid in enumerate(b.sample_ids)}
    errors=[];metrics=[]
    for row in records:
        sid=row['sample_id'];cid=row['condition_id'];control=b.expression[by_id[sid]]
        value,_=reconstruct_expression(row['response'],b.genes,np.maximum(0,control+prior),decoder,duplicate_policy='official-last')
        errors.append(float(np.max(abs(value-predictions[sid]))))
        _,ctrl=b.profiles_for(cid,'control');_,treated=b.profiles_for(cid,'treated')
        obs=treated.mean(0)-ctrl.mean(0);model=predictions[sid]-ctrl.mean(0)
        baseline=np.maximum(0,ctrl+prior).mean(0)-ctrl.mean(0)
        metrics.append(dict(condition_id=cid,drug=b.compounds[b.conditions[cid]['compound_id']]['name'].strip(),
            dose_um=float(b.conditions[cid]['dose_um']),model_r=float(np.corrcoef(obs,model)[0,1]),
            baseline_r=float(np.corrcoef(obs,baseline)[0,1]),model_rmse=float(np.sqrt(np.mean((obs-model)**2))),
            baseline_rmse=float(np.sqrt(np.mean((obs-baseline)**2)))))
    a=json.loads((local/'summary.json').read_text())['summary_metrics']
    z=json.loads((downloaded/'measured-evaluation/summary.json').read_text())['summary_metrics']
    difference=numerical_difference(a,z)
    if max(errors)>1e-6 or difference>1e-10:
        raise ValueError('CPU reconstruction or local/remote metric agreement exceeds declared tolerance')
    with (local/'conditions.csv').open(newline='') as stream:
        scored={r['condition_id']:r for r in csv.DictReader(stream)}
    independent_error=0.
    for row in metrics:
        for independent,stored in [('model_r','model_pearson_delta'),('baseline_r','baseline_pearson_delta'),
                                   ('model_rmse','model_rmse_delta'),('baseline_rmse','baseline_rmse_delta')]:
            independent_error=max(independent_error,abs(row[independent]-float(scored[row['condition_id']][stored])))
    if independent_error>1e-10:raise ValueError('Independent NumPy metric check exceeds tolerance')
    source=b.manifest['import_provenance'];root=bundle.parent
    for name,digest in source.get('source_sha256',{}).items():
        if sha256(root/name)!=digest:raise ValueError(f'Source hash mismatch: {name}')
    if 'protocol_sha256' in source:
        if sha256(root/'replicate-robustness-plan.json')!=source['protocol_sha256']:raise ValueError('Frozen protocol changed')
        if sha256(root/'rep2-selected-counts.npz')!=source['selected_counts_sha256']:raise ValueError('Selected raw count cache changed')
        if bundle_hashes(load_bundle(root/'bundle'))!=source['original_bundle_hashes']:raise ValueError('Original training bundle changed')
    for name,digest in source['range_audit']['range_sha256'].items():
        if sha256(root/'original-ranges'/name)!=digest:raise ValueError(f'Cached range hash mismatch: {name}')
    if 'full_source' in source['range_audit']:
        if sha256(root/'SrivatsanTrapnell2020_sciplex3.h5ad')!=source['range_audit']['full_source']['sha256']:
            raise ValueError('Full original source changed')
    dtypes=json.loads((downloaded/'measured-pilot/loaded_model.json').read_text())
    if dtypes['parameter_dtypes']!={'torch.bfloat16':7730531328}:raise ValueError('Unexpected dtype/parameter record')
    if any(str(v) in {'cpu','disk'} for v in dtypes['device_map'].values()):raise ValueError('Unexpected offload')
    audit=dict(status='verified_within_numerical_tolerances',cpu_reconstruction_max_abs_errors=errors,
        reconstruction_tolerance=1e-6,remote_local_metric_max_abs_difference=difference,metric_tolerance=1e-10,
        independent_numpy_metric_max_abs_difference=independent_error,
        independent_numpy_metrics=metrics,source_and_cached_range_hashes_match=True,
        raw_response_sha256=sha256(downloaded/'measured-pilot/responses.jsonl'),
        prediction_sha256=sha256(downloaded/'measured-pilot/predictions.npz'),
        decoder_sha256={name:sha256(decoder_dir/name) for name in ['config.json','model.safetensors']},
        interpretation='Numerical execution and descriptive measured accuracy verified; no independent OOD or statistical superiority established')
    write_json(local/'independent-verification.json',audit)
    print(json.dumps(audit,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,default=Path('data/sciplex3-pilot/bundle'))
    p.add_argument('--downloaded',type=Path,default=Path('runs/kaggle-measured-pilot-v3/downloaded-output'))
    p.add_argument('--local',type=Path,default=Path('runs/measured-pilot-verified'))
    p.add_argument('--decoder',type=Path,default=Path('data/sciplex3-pilot/model-inputs/decoders/sciplex'))
    args=p.parse_args();verify(args.bundle,args.downloaded,args.local,args.decoder)
