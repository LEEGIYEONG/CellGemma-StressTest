"""Independently decode saved tokens, reconstruct all prefixes and rescore on CPU."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import load_bundle,bundle_hashes,fit_mean_shift,array_digest,write_json
from cellgemma_stresstest.generation_sensitivity import prefix_tokens
from cellgemma_stresstest.inference import load_decoder,reconstruct_expression,build_prompt
from cellgemma_stresstest.evaluate import evaluate
from verify_measured_pilot import numerical_difference


def verify(source,bundle_dir,tokenizer_path,decoder_dir,output):
    from tokenizers import Tokenizer
    if output.exists():raise ValueError('Choose a fresh verification directory')
    plan=json.loads((source/'plan.json').read_text());runtime=json.loads((source/'runtime.json').read_text())
    if plan!=json.loads(Path('docs/generation-sensitivity-plan.json').read_text()):raise ValueError('Plan mismatch')
    completion=json.loads((source/'completion.json').read_text())
    if not completion['complete']:raise ValueError('Incomplete grid; do not certify complete analysis')
    b=load_bundle(bundle_dir);prior=fit_mean_shift(b)
    if bundle_hashes(b)!=plan['bundle_hashes'] or array_digest(prior)!=plan['prior_sha256']:raise ValueError('Frozen inputs changed')
    for name,digest in plan['historical_release_manifest_sha256'].items():
        release=Path('results')/name;manifest=release/'SHA256.json'
        if hashlib.sha256(manifest.read_bytes()).hexdigest()!=digest:raise ValueError('Historical release changed')
        for filename,expected_hash in json.loads(manifest.read_text()).items():
            if Path(filename).name!=filename or hashlib.sha256((release/filename).read_bytes()).hexdigest()!=expected_hash:
                raise ValueError('Historical artifact changed')
    for name,digest in runtime['decoder_sha256'].items():
        if hashlib.sha256((decoder_dir/name).read_bytes()).hexdigest()!=digest:raise ValueError('Decoder mismatch')
    if runtime['parameter_dtypes']!={'torch.bfloat16':7730531328} or any(str(v) in {'cpu','disk'} for v in runtime['device_map'].values()):
        raise ValueError('Unexpected dtype or offload')
    tokenizer=Tokenizer.from_file(str(tokenizer_path));decoder=load_decoder(decoder_dir)
    records=[json.loads(line) for line in (source/'trajectories.jsonl').read_text().splitlines()]
    expected={(seed,cid) for seed in plan['seeds'] for cid in plan['conditions']}
    if len(records)!=len(expected) or {(r['seed'],r['condition_id']) for r in records}!=expected:raise ValueError('Incomplete/duplicate trajectory grid')
    errors=[];token_rows=[]
    for r in records:
        cid=r['condition_id'];c=b.conditions[cid];ids,controls=b.profiles_for(cid,'control');sid=ids[0];control=controls[0]
        reference=np.maximum(0,control+prior)
        if r['sample_id']!=sid or r['prompt']!=build_prompt(c,b.compounds[c['compound_id']],b.genes,control,reference):raise ValueError('Prompt/control mismatch')
        tokens=r['token_ids']
        if tokenizer.decode(tokens,skip_special_tokens=True).strip()!=r['response']:raise ValueError('Independent full token decoding differs')
        for budget in plan['budgets']:
            part,stopped=prefix_tokens(tokens,budget,runtime['stop_ids'])
            text=tokenizer.decode(part,skip_special_tokens=True).strip()
            prediction,_=reconstruct_expression(text,b.genes,reference,decoder,duplicate_policy='official-last')
            case=source/f"case-{r['seed']}-{cid}";diag=json.loads((case/f'prefix-{budget}.json').read_text())
            if diag['terminated']!=stopped or diag['n_tokens']!=len(part):raise ValueError('Termination audit differs')
            saved=np.load(case/f'prefix-{budget}.npz',allow_pickle=False)['expression']
            error=float(np.max(np.abs(prediction-saved)));errors.append(error)
            path=source/f"seed-{r['seed']}/budget-{budget}/predictions.npz"
            with np.load(path,allow_pickle=False) as z:
                pos=list(z['sample_ids']).index(sid)
                if not np.array_equal(z['expression'][pos],saved):raise ValueError('Prediction differs from journaled prefix')
            token_rows.append(dict(seed=r['seed'],condition_id=cid,budget=budget,terminated=stopped,cpu_error=error))
    if max(errors)>1e-6:raise ValueError('CPU reconstruction exceeds tolerance')
    output.mkdir(parents=True);metric_errors=[]
    for seed in plan['seeds']:
        for budget in plan['budgets']:
            folder=source/f'seed-{seed}/budget-{budget}'
            result=evaluate(bundle_dir,folder/'predictions.npz',output/f'seed-{seed}/budget-{budget}',bootstrap=2000,seed=42)
            remote=json.loads((folder/'evaluation/summary.json').read_text())
            metric_errors.append(numerical_difference(result['summary_metrics'],remote['summary_metrics']))
    if max(metric_errors)>1e-10:raise ValueError('Metric reproduction exceeds tolerance')
    write_json(output/'verification.json',dict(status='verified_within_tolerances',trajectories=len(records),prefixes=len(errors),
        max_cpu_error=max(errors),max_metric_error=max(metric_errors),decoder_hashes_match=True,
        historical_manifests_unchanged=True,full_token_decoding_matches=True,
        tokenizer_serialization_hash_matches=hashlib.sha256(tokenizer.to_str().encode()).hexdigest()==runtime['tokenizer_sha256'],
        prefixes_audited=token_rows,scope='Computational reproduction, not independent biological validation'))
    print('Verified',len(records),'trajectories and',len(errors),'prefixes; max CPU/metric errors:',max(errors),max(metric_errors))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--bundle',type=Path,default=Path('data/sciplex3-pilot/rep2-controls240-bundle'))
    p.add_argument('--tokenizer',type=Path,default=Path('data/sciplex3-pilot/model-inputs/tokenizer.json'))
    p.add_argument('--decoder',type=Path,default=Path('data/sciplex3-pilot/model-inputs/decoders/sciplex'))
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();verify(a.source,a.bundle,a.tokenizer,a.decoder,a.output)
