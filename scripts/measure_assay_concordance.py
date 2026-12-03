"""Exploratory cross-replicate measurement agreement, not an experimental ceiling."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
import numpy as np
from prepare_replicate_study import read_counts,select_rows,microbulks,ROOT
from cellgemma_stresstest.data import load_bundle,write_json,write_csv,sha256
from cellgemma_stresstest.metrics import correlation,pathway_matrix,pathway_metrics


b=load_bundle(ROOT/'bundle');obs=pd.read_csv(ROOT/'original-obs.csv')
plan_path=ROOT/'assay-concordance-plan.json'
if plan_path.exists():
    plan=json.loads(plan_path.read_text())
else:
    groups={};condition_plate={}
    for replicate in ['rep1','rep2']:
        pop=obs[(obs.cell_line=='A549')&(obs.replicate==replicate)&(obs.time==24)]
        for cid,c in b.conditions.items():
            if c['split']!='test':continue
            drug=b.compounds[c['compound_id']]['name']
            frame=pop[(pop.perturbation==drug)&(pop.dose_value==float(c['dose_um'])*1000)&(pop.dose_unit=='nM')]
            if frame.plate.nunique()!=1:raise ValueError('Ambiguous plate matching')
            plate=str(frame.plate.iloc[0]);key=replicate+'_'+cid;condition_plate[key]=plate
            groups[key]=select_rows(frame.source_row,60,'exploratory-assay-concordance:'+key)
            control=replicate+'_CONTROL_'+plate
            if control not in groups:
                frame=pop[(pop.perturbation=='control')&(pop.plate==plate)]
                groups[control]=select_rows(frame.source_row,120,'exploratory-assay-concordance:'+control)
    plan=dict(analysis='Post-hoc exploratory assay agreement; selected after seeing rep1 and rep2 controls30 results, before computing these new profiles',
              source_rows=groups,condition_plate=condition_plate,target_cells=60,plate_control_cells=120,
              gene_count=len(b.genes),preprocessing='Same frozen protein-coding gene space, balanced k10, summed-count depth1063 log1p',
              limits='One treated source well per condition/replicate. This is not a conditional prediction upper bound or Normalized Recovery denominator.')
    write_json(plan_path,plan)
out=Path('runs/assay-concordance')
if out.exists():raise ValueError('Assay concordance output already exists')
rows=sorted({i for group in plan['source_rows'].values() for i in group})
values,audit=read_counts(b,rows,cache_name='assay-concordance-counts.npz',audit_name='assay-concordance-source-audit.json')
index={row:i for i,row in enumerate(rows)}
processed={key:microbulks(values[[index[i] for i in members]])[0].mean(0) for key,members in plan['source_rows'].items()}
_,weights,_=pathway_matrix(b.genes,b.pathways)
records=[]
for cid,c in b.conditions.items():
    if c['split']!='test':continue
    deltas=[]
    for replicate in ['rep1','rep2']:
        key=replicate+'_'+cid;plate=plan['condition_plate'][key]
        deltas.append(processed[key]-processed[replicate+'_CONTROL_'+plate])
    first,second=deltas
    records.append(dict(condition_id=cid,drug=b.compounds[c['compound_id']]['name'].strip(),dose_um=float(c['dose_um']),
        gene_change_pearson=correlation(first,second),effect_difference_rmse=float(np.sqrt(np.mean((first-second)**2))),
        rep1_response_rms=float(np.sqrt(np.mean(first**2))),rep2_response_rms=float(np.sqrt(np.mean(second**2))),
        **pathway_metrics(weights@first,weights@second,1e-6)))
out.mkdir(parents=True);write_csv(out/'conditions.csv',records)
write_json(out/'provenance.json',dict(plan=plan,plan_sha256=sha256(plan_path),source=audit,
    primary_interpretation='Descriptive measured response agreement across original source replicates, not CellGemma accuracy or an empirical ceiling.'))
lines=['# Exploratory assay concordance','',
       'Post-hoc quality analysis. Equal60 treated cells and120 plate-matched control cells per source replicate; no CellGemma inference.',
       '', '| Condition | Gene-change Pearson(rep1,rep2) | Pathway-score Spearman |','| --- | --- | --- |']
for r in records:lines.append(f"| {r['drug']} {r['dose_um']:g}uM | {r['gene_change_pearson']:.6f} | {r['pathway_spearman']:.6f} |")
lines.extend(['','This is not an experimental ceiling, a significance test, or a normalized model score. Sampling, cell culture and plate differences remain.'])
(out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('\n'.join(lines))
