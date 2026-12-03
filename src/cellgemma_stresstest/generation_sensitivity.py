"""Paired token-prefix budgets with independent, explicitly reset sampling seeds."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import time

import numpy as np

from .data import array_digest, bundle_hashes, fit_mean_shift, load_bundle, write_json
from .inference import build_prompt, load_decoder, reconstruct_expression
from .official_smoke import output_audit, probe_bf16


def prefix_tokens(tokens, budget, stop_ids):
    """Include the first stop token and never treat an unstopped prefix as complete."""
    if budget < 1:
        raise ValueError('Budget must be positive')
    selected=list(tokens[:budget])
    for i,token in enumerate(selected):
        if token in stop_ids:
            return selected[:i+1],True
    return selected,False


def run(bundle_dir, output, plan):
    import torch
    import transformers
    from huggingface_hub import hf_hub_download
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from .evaluate import evaluate

    output=Path(output)
    if output.exists():raise ValueError('Choose a fresh output directory')
    b=load_bundle(bundle_dir);prior=fit_mean_shift(b)
    if bundle_hashes(b)!=plan['bundle_hashes'] or array_digest(prior)!=plan['prior_sha256']:
        raise ValueError('Frozen inputs changed')
    conditions=sorted(cid for cid,c in b.conditions.items() if c['split']=='test')
    if conditions!=plan['conditions']:raise ValueError('Condition grid changed')
    if torch.__version__!='2.11.0+cu130' or transformers.__version__!='5.25.1':
        raise RuntimeError('Runtime differs from the fixed numerical stack')
    output.mkdir(parents=True);write_json(output/'plan.json',plan)
    probe=probe_bf16(output)
    if not probe['all_required_ops_pass']:raise RuntimeError('BF16 probe failed')
    budgets={d['index']:int(max(0,d['free_gib']-2)*2**30) for d in probe['devices']}
    if sum(budgets.values())<18*2**30:raise RuntimeError('Insufficient GPU memory')
    model_id='google/cellgemma-e4b';revision=plan['revision']
    paths={name:Path(hf_hub_download(model_id,f'decoders/sciplex/{name}',revision=revision)) for name in ['config.json','model.safetensors']}
    decoder=load_decoder(paths['config.json'].parent)
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=revision)
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,dtype=torch.bfloat16,
        device_map='auto',max_memory={**budgets,'cpu':0},attn_implementation='eager').eval()
    devices=getattr(model,'hf_device_map',{})
    dtypes=Counter()
    for p in model.parameters():
        if p.is_floating_point():dtypes[str(p.dtype)]+=p.numel()
    if dict(dtypes)!={'torch.bfloat16':7730531328} or getattr(model,'is_quantized',False) or any(str(v) in {'cpu','disk'} for v in devices.values()):
        raise RuntimeError('Require unquantized, GPU-resident BF16 parameters')
    stop_ids=sorted({tokenizer.eos_token_id,tokenizer.convert_tokens_to_ids('<turn|>')})
    if any(t is None or t==tokenizer.unk_token_id for t in stop_ids):raise ValueError('Missing stop token')
    write_json(output/'runtime.json',dict(torch=torch.__version__,transformers=transformers.__version__,
        parameter_dtypes=dict(dtypes),device_map={k:str(v) for k,v in devices.items()},stop_ids=stop_ids,
        tokenizer_sha256=hashlib.sha256(tokenizer.backend_tokenizer.to_str().encode()).hexdigest(),
        generation_config=model.generation_config.to_dict(),decoder_sha256={n:hashlib.sha256(p.read_bytes()).hexdigest() for n,p in paths.items()}))
    predictions={};diagnostics={};records=[];started=time.monotonic()
    for seed in plan['seeds']:
        for cid in conditions:
            if time.monotonic()-started>plan['start_deadline_seconds']:
                write_json(output/'completion.json',dict(complete=False,completed=len(records),expected=12,reason='predefined resource stop'))
                return
            c=b.conditions[cid];ids,controls=b.profiles_for(cid,'control')
            if len(ids)!=1:raise ValueError('This protocol requires one mean-control profile per condition')
            sid=ids[0];control=controls[0];reference=np.maximum(0,control+prior)
            prompt=build_prompt(c,b.compounds[c['compound_id']],b.genes,control,reference)
            inputs=tokenizer(prompt,return_tensors='pt',add_special_tokens=False).to(model.device)
            if inputs['input_ids'].shape[1]+max(plan['budgets'])>16384:raise ValueError('Context budget exceeded')
            set_seed(seed);tick=time.monotonic();print(f'GENERATING seed={seed} condition={cid}',flush=True)
            with torch.inference_mode():
                generated=model.generate(**inputs,do_sample=True,temperature=.7,max_new_tokens=max(plan['budgets']),
                    eos_token_id=stop_ids,pad_token_id=tokenizer.pad_token_id)
            tokens=generated[0,inputs['input_ids'].shape[1]:].tolist()
            record=dict(seed=seed,condition_id=cid,sample_id=sid,prompt=prompt,token_ids=tokens,
                        response=tokenizer.decode(tokens,skip_special_tokens=True).strip(),seconds=time.monotonic()-tick)
            with (output/'trajectories.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(record)+'\n')
            for budget in plan['budgets']:
                part,terminated=prefix_tokens(tokens,budget,stop_ids)
                text=tokenizer.decode(part,skip_special_tokens=True).strip()
                prediction,discarded=reconstruct_expression(text,b.genes,reference,decoder,duplicate_policy='official-last')
                key=(seed,budget);predictions.setdefault(key,{})[sid]=prediction
                item=dict(condition_id=cid,seed=seed,budget=budget,n_tokens=len(part),terminated=terminated,
                          discarded=len(discarded),**output_audit(text,b.genes))
                diagnostics.setdefault(key,[]).append(item)
                case=output/f'case-{seed}-{cid}';case.mkdir(exist_ok=True)
                np.savez_compressed(case/f'prefix-{budget}.npz',expression=prediction)
                write_json(case/f'prefix-{budget}.json',item)
            records.append(dict(seed=seed,condition_id=cid,n_tokens=len(tokens)))
            write_json(output/'completion.json',dict(complete=False,completed=len(records),expected=12,cases=records))
            print(f'COMPLETED seed={seed} condition={cid} tokens={len(tokens)}',flush=True)
    for (seed,budget),values in predictions.items():
        folder=output/f'seed-{seed}/budget-{budget}';folder.mkdir(parents=True)
        ids=list(values);path=folder/'predictions.npz'
        np.savez_compressed(path,genes=np.array(b.genes),sample_ids=np.array(ids),expression=np.stack(list(values.values())))
        meta=dict(model_id=model_id,model_revision=revision,decoder_id='sciplex',decoder_revision=revision,
            assay_compatibility=b.manifest['decoder_compatibility'],prediction_origin='cellgemma',
            prior_sha256=array_digest(prior),input_hashes=bundle_hashes(b),duplicate_policy='official-last',
            max_new_tokens=budget,seed=seed,temperature=.7,attention_implementation='eager',
            truncated_samples=sum(not d['terminated'] for d in diagnostics[(seed,budget)]),
            discarded_output_tokens=sum(d['discarded'] for d in diagnostics[(seed,budget)]),
            experimental_protocol='Coupled token-prefix sensitivity; per-condition seed reset')
        write_json(path.with_suffix('.metadata.json'),meta);write_json(folder/'diagnostics.json',diagnostics[(seed,budget)])
        evaluate(bundle_dir,path,folder/'evaluation',seed=42,bootstrap=2000)
    write_json(output/'completion.json',dict(complete=True,completed=len(records),expected=12,cases=records))
