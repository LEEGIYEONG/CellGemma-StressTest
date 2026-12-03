"""Prespecified rep2/plate-control robustness study; reuse the original train partition."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import zipfile
from collections import defaultdict

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import pandas as pd
from scipy import sparse
import h5py
from remote_sciplex import RangeFile
from build_sciplex_pilot import microbulks
from cellgemma_stresstest.data import (load_bundle,write_json,write_csv,sha256,
                                      fit_mean_shift,array_digest,bundle_hashes)


ROOT=Path('data/sciplex3-pilot')
PLAN=ROOT/'replicate-robustness-plan.json'


def select_rows(values,n,key):
    values=[int(i) for i in values]
    if len(values)<n:raise ValueError(f'{key}: insufficient eligible cells ({len(values)} < {n})')
    return sorted(values,key=lambda i:hashlib.sha256(f'CellGemma-rep2-v1-seed20261203:{key}:{i}'.encode()).hexdigest())[:n]


def make_plan():
    if PLAN.exists():raise ValueError('Plan already exists; do not replace a frozen study plan')
    b=load_bundle(ROOT/'bundle');obs=pd.read_csv(ROOT/'original-obs.csv')
    population=obs[(obs.cell_line=='A549')&(obs.replicate=='rep2')&(obs.time==24)]
    groups={};plates={}
    for cid,c in b.conditions.items():
        if c['split']!='test':continue
        name=b.compounds[c['compound_id']]['name']
        subset=population[(population.perturbation==name)&(population.dose_value==float(c['dose_um'])*1000)&(population.dose_unit=='nM')]
        if subset.plate.nunique()!=1:raise ValueError('This protocol requires one known treatment plate per condition')
        plate=str(subset.plate.iloc[0]);plates[cid]=plate
        groups[cid]=select_rows(subset.source_row,90,cid)
        key='CONTROL_'+plate
        if key not in groups:
            controls=population[(population.perturbation=='control')&(population.plate==plate)]
            groups[key]=select_rows(controls.source_row,240,key)
    plan=dict(protocol_id='sciplex3-rep2-plate-controls-v1',source_rows=groups,condition_plates=plates,
              target_replicate='rep2',time_h=24,target_cells_per_condition=90,control_counts=[30,240],
              control_sampling='Nested: small arm uses first30 of fixed240 hash-selected control rows per plate',
              training_bundle_hashes=bundle_hashes(b),frozen_prior_sha256=array_digest(fit_mean_shift(b)),
              gene_count=len(b.genes),seed=20261203,generation_seed=42,max_new_tokens=2048,
              primary='CellGemma-minus-mean-shift Pearson and RMSE per compound, reported separately by arm',
              limitations=['Same two compounds, not additional independent compound validations.',
                          'Arms share rep2 treated cells and nested controls; they are dependent technical sensitivity conditions.',
                          'Original rep1 versus rep2 changes sampling and plate matching together; no isolated causal attribution.',
                          'Dose is confounded with plate assignment; matched controls do not eliminate drug-by-batch interactions.',
                          'One generation per condition; stochastic generation sensitivity remains unresolved.'])
    write_json(PLAN,plan)
    print('FROZEN',json.dumps({k:v for k,v in plan.items() if k not in ['source_rows','training_bundle_hashes']}),flush=True)


def read_counts(b,rows,cache_name='rep2-selected-counts.npz',audit_name='rep2-range-audit.json'):
    cache=ROOT/cache_name
    if cache.exists():
        with np.load(cache,allow_pickle=False) as data:
            if data['source_rows'].tolist()!=rows or data['genes'].tolist()!=b.genes:raise ValueError('Selected-count cache mismatch')
            return data['counts'].astype(float),json.loads((ROOT/audit_name).read_text())
    var=pd.read_csv(ROOT/'original-var.csv',keep_default_na=False)
    h=pd.read_csv(ROOT/'hgnc_complete_set.txt',sep='\t',dtype=str,keep_default_na=False)
    h=h[(h.status=='Approved')&(h.locus_group=='protein-coding gene')&(h.ensembl_gene_id!='')]
    lookup=dict(zip(h.ensembl_gene_id,h.symbol.str.upper()))
    genes={g:i for i,g in enumerate(b.genes)}
    mapped=[lookup.get(g,'') for g in var.ensembl_id]
    columns=[i for i,g in enumerate(mapped) if g in genes]
    projection=sparse.csr_matrix((np.ones(len(columns)),(columns,[genes[mapped[i]] for i in columns])),shape=(len(var),len(genes)))
    remote=RangeFile(ROOT/'original-ranges')
    full_source=ROOT/'SrivatsanTrapnell2020_sciplex3.h5ad'
    try:
        with h5py.File(full_source if full_source.exists() else remote,'r') as handle:
            group=handle['X'];p=group['indptr'][...];values=[];indices=[];ends=[0]
            for n,row in enumerate(rows):
                start,end=int(p[row]),int(p[row+1])
                values.append(group['data'][start:end]);indices.append(group['indices'][start:end]);ends.append(ends[-1]+end-start)
                if (n+1)%100==0:print(f'READ {n+1}/{len(rows)} source cells',flush=True)
            subset=sparse.csr_matrix((np.concatenate(values),np.concatenate(indices),np.array(ends)),shape=(len(rows),len(var)))
            counts=(subset@projection).toarray()
    finally:
        if not full_source.exists():remote.save_audit()
    if np.any(counts<0) or not np.isfinite(counts).all() or np.any(counts!=np.floor(counts)):
        raise ValueError('Invalid raw counts')
    np.savez_compressed(cache,genes=np.array(b.genes),source_rows=np.array(rows),counts=counts.astype(np.uint32))
    audit=(dict(full_source=json.loads((ROOT/'full-source-verification.json').read_text()),range_sha256={})
           if full_source.exists() else json.loads((ROOT/'original-ranges/range-audit.json').read_text()))
    write_json(ROOT/audit_name,audit)
    return counts,audit


def build():
    plan=json.loads(PLAN.read_text());b=load_bundle(ROOT/'bundle')
    if plan['training_bundle_hashes']!=bundle_hashes(b):raise ValueError('Original study bundle changed after freezing plan')
    members=plan['source_rows'];rows=sorted({i for group in members.values() for i in group})
    counts,range_audit=read_counts(b,rows);index={row:i for i,row in enumerate(rows)}
    target={};target_lineage={}
    for cid in plan['condition_plates']:
        target[cid],labels=microbulks(counts[[index[i] for i in members[cid]]])
        target_lineage[cid]=labels.tolist()
    train_profiles=[dict(p) for p in b.profiles if b.conditions[p['condition_id']]['split']=='train']
    original_index={sid:i for i,sid in enumerate(b.sample_ids)}
    for amount in plan['control_counts']:
        output=ROOT/f'rep2-controls{amount}-bundle'
        if output.exists():raise ValueError('Study output already exists; choose a new protocol version')
        control_means={};control_lineage={}
        for plate in sorted(set(plan['condition_plates'].values())):
            source=members['CONTROL_'+plate][:amount]
            values,labels=microbulks(counts[[index[i] for i in source]])
            control_means[plate]=values.mean(0);control_lineage[plate]=dict(source_rows=source,cluster_labels=labels.tolist())
        conditions=[]
        for cid,condition in b.conditions.items():
            c=dict(condition);test=c['split']=='test'
            c.update(study_replicate='rep2' if test else 'rep1',control_plate=plan['condition_plates'][cid] if test else 'pooled_rep1')
            conditions.append(c)
        profiles=[dict(p) for p in train_profiles]
        expression=[b.expression[original_index[p['sample_id']]] for p in train_profiles]
        for cid,plate in plan['condition_plates'].items():
            profiles.append(dict(sample_id=f'{cid}_rep2_control{amount}',condition_id=cid,role='control',replicate_id=f'rep2_{plate}_population_mean'))
            expression.append(control_means[plate])
            for i,value in enumerate(target[cid]):
                profiles.append(dict(sample_id=f'{cid}_rep2_treated{i}',condition_id=cid,role='treated',replicate_id=f'rep2_microbulk{i}'))
                expression.append(value)
        manifest=dict(b.manifest)
        manifest.update(dataset_id=f'sciplex3-rep2-plate-controls{amount}-v1',
          preprocessing=f'Frozen18205 genes; original rep1 train profiles; rep2 treatment90 cells and plate-matched controls{amount}; balanced k10 summed-count depth1063 log1p; one mean control input',
          split_description='Unchanged eight study-train compounds from rep1; unchanged two test compounds evaluated in rep2 at both original doses',
          decoder_compatibility='Same released sciplex decoder and depth1063 k10 processing; population-mean inputs and frozen gene intersection remain approximations',
          study_limitations=plan['limitations']+['Checkpoint exposure unknown; not an independent OOD study.'],
          import_provenance=dict(protocol=plan,protocol_sha256=sha256(PLAN),range_audit=range_audit,
             target_cluster_labels=target_lineage,control_lineage=control_lineage,
             selected_counts_sha256=sha256(ROOT/'rep2-selected-counts.npz'),original_bundle_hashes=bundle_hashes(b)))
        output.mkdir();write_json(output/'manifest.json',manifest)
        for name,data in [('conditions',conditions),('compounds',list(b.compounds.values())),('profiles',profiles),('pathways',b.pathways)]:write_csv(output/f'{name}.csv',data)
        arrays=dict(genes=np.array(b.genes),sample_ids=np.array([p['sample_id'] for p in profiles]),expression=np.stack(expression).astype(np.float32))
        with zipfile.ZipFile(output/'expression.npz','w',compression=zipfile.ZIP_LZMA) as archive:
            for name,values in arrays.items():
                with archive.open(name+'.npy','w') as stream:np.save(stream,values,allow_pickle=False)
        result=load_bundle(output)
        if array_digest(fit_mean_shift(result))!=plan['frozen_prior_sha256']:raise ValueError('Training prior changed')
        print('VALIDATED',output,'profiles',len(result.profiles),'bytes',(output/'expression.npz').stat().st_size,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['plan','build'])
    args=p.parse_args();make_plan() if args.action=='plan' else build()
