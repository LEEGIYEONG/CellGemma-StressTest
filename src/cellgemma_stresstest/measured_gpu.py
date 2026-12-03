"""Budgeted BF16 measured-study pilot on empirically checked CUDA hardware."""
from collections import Counter
from pathlib import Path
import json
import time

import numpy as np

from .data import array_digest, bundle_hashes, fit_mean_shift, load_bundle, write_json
from .inference import build_prompt, load_decoder, reconstruct_expression
from .official_smoke import output_audit, probe_bf16


def run_measured_pilot(bundle_dir: Path, output: Path, *, revision: str,
                       decoder_name='sciplex', seed=42, max_new_tokens=2048):
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed

    if output.exists():
        raise ValueError('Choose a fresh pilot output directory')
    output.mkdir(parents=True)
    bundle = load_bundle(bundle_dir)
    if bundle.manifest['evidence_kind'] != 'measured':
        raise ValueError('Measured pilot requires explicitly measured outcomes')
    probe = probe_bf16(output)
    if not probe['all_required_ops_pass']:
        raise RuntimeError('Required BF16 CUDA operations failed; no precision fallback')
    budgets = {d['index']: int(max(0, d['free_gib']-2)*2**30) for d in probe['devices']}
    if sum(budgets.values()) < 18*2**30:
        raise RuntimeError('Insufficient GPU memory budget')
    model_id = 'google/cellgemma-e4b'
    decoder_paths = {name: Path(hf_hub_download(model_id, f'decoders/{decoder_name}/{name}', revision=revision))
                     for name in ['config.json', 'model.safetensors']}
    prior = fit_mean_shift(bundle)
    write_json(output / 'input_provenance.json', dict(model_id=model_id, model_revision=revision,
               input_hashes=bundle_hashes(bundle), prior_sha256=array_digest(prior),
               max_new_tokens=max_new_tokens, seed=seed, temperature=0.7,
               protocol='Fixed-token-budget condition-mean pilot; not the published benchmark',
               native_bf16=probe['native_bf16'], precision='torch.bfloat16'))
    set_seed(seed)
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision, dtype=torch.bfloat16,
                device_map='auto', max_memory={**budgets, 'cpu': 0}, attn_implementation='eager').eval()
    devices = getattr(model, 'hf_device_map', {})
    if getattr(model, 'is_quantized', False) or any(str(v) in {'cpu', 'disk'} for v in devices.values()):
        raise RuntimeError('Pilot requires unquantized GPU-resident BF16 weights')
    dtypes = Counter()
    for p in model.parameters():
        if p.is_floating_point(): dtypes[str(p.dtype)] += p.numel()
    if set(dtypes) != {'torch.bfloat16'}:
        raise RuntimeError(f'Unexpected floating-point parameter dtypes: {dict(dtypes)}')
    write_json(output / 'loaded_model.json', dict(parameter_dtypes=dict(dtypes), device_map={k:str(v) for k,v in devices.items()}))
    decoder = load_decoder(decoder_paths['config.json'].parent)
    stop_ids = list({tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids('<turn|>')})
    if any(x is None or x == tokenizer.unk_token_id for x in stop_ids):
        raise ValueError('Missing official stopping tokens')
    values, ids, records = [], [], []
    for cid, condition in bundle.conditions.items():
        if condition['split'] != 'test': continue
        sample_ids, controls = bundle.profiles_for(cid, 'control')
        compound = bundle.compounds[condition['compound_id']]
        for sid, control in zip(sample_ids, controls):
            reference = np.maximum(0, control+prior)
            prompt = build_prompt(condition, compound, bundle.genes, control, reference)
            inputs = tokenizer(prompt, return_tensors='pt', add_special_tokens=False).to(model.device)
            if inputs['input_ids'].shape[1]+max_new_tokens > 16384:
                raise ValueError('Prompt exceeds model context budget')
            started = time.monotonic()
            print(f'GENERATING {cid} / {sid}', flush=True)
            with torch.inference_mode():
                generated = model.generate(**inputs, do_sample=True, temperature=0.7,
                        max_new_tokens=max_new_tokens, eos_token_id=stop_ids, pad_token_id=tokenizer.pad_token_id)
            tokens = generated[0, inputs['input_ids'].shape[1]:]
            response = tokenizer.decode(tokens, skip_special_tokens=True).strip()
            record = dict(condition_id=cid, sample_id=sid, prompt=prompt, response=response,
                          n_generated_tokens=len(tokens), truncated=bool(len(tokens) and int(tokens[-1]) not in stop_ids),
                          generation_seconds=time.monotonic()-started, duplicate_audit=output_audit(response,bundle.genes))
            # Commit expensive generation before numerical decoding or scoring.
            with (output/'responses.jsonl').open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(record)+'\n')
            predicted, discarded = reconstruct_expression(response, bundle.genes, reference, decoder,
                                                           duplicate_policy='official-last')
            record['n_discarded_tokens'] = len(discarded)
            records.append({k:v for k,v in record.items() if k not in {'prompt','response'}})
            values.append(predicted); ids.append(sid)
            write_json(output/'generation.json',dict(completed=len(ids), generations=records))
            print(f'COMPLETED {cid}: {len(tokens)} tokens, capped={record["truncated"]}',flush=True)
    prediction = output/'predictions.npz'
    np.savez_compressed(prediction, genes=np.array(bundle.genes), sample_ids=np.array(ids), expression=np.stack(values))
    meta = dict(model_id=model_id,model_revision=revision,decoder_id=decoder_name,decoder_revision=revision,
                assay_compatibility=bundle.manifest['decoder_compatibility'], prediction_origin='cellgemma',
                prior_sha256=array_digest(prior), input_hashes=bundle_hashes(bundle),
                duplicate_policy='official-last', max_new_tokens=max_new_tokens,
                truncated_samples=sum(r['truncated'] for r in records), n_predictions=len(ids),
                discarded_output_tokens=sum(r['n_discarded_tokens'] for r in records),
                native_bf16=probe['native_bf16'], seed=seed, attention_implementation='eager',
                temperature=0.7, experimental_protocol='Budgeted condition-mean pilot, not benchmark replication')
    write_json(prediction.with_suffix('.metadata.json'),meta)
    return prediction
