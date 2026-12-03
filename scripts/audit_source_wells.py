"""Audit source well labels and nested control composition; never alter the frozen samples."""
from pathlib import Path
import json
import h5py
import pandas as pd
from anndata.io import read_elem


root=Path('data/sciplex3-pilot')
obs=pd.read_csv(root/'original-obs.csv')
with h5py.File(root/'SrivatsanTrapnell2020_sciplex3.h5ad','r') as source:
    obs['well_label']=pd.Series(read_elem(source['obs/well'])).astype(str).to_numpy()
first=json.loads((root/'pilot-plan.json').read_text())
second=json.loads((root/'replicate-robustness-plan.json').read_text())
old_ids={i for group in first['source_rows'].values() for i in group}
new_ids={i for group in second['source_rows'].values() for i in group}
if old_ids&new_ids:raise ValueError('rep1 and rep2 source rows unexpectedly overlap')
records=[]
groups=[('rep1',k,v) for k,v in first['source_rows'].items()]
groups += [('rep2_C240',k,v) for k,v in second['source_rows'].items()]
groups += [('rep2_C30',k,v[:30]) for k,v in second['source_rows'].items() if k.startswith('CONTROL_')]
for protocol,key,rows in groups:
    frame=obs.iloc[rows].copy()
    keys=frame.replicate.astype(str)+'|'+frame.plate.astype(str)+'|'+frame.well_label.astype(str)
    records.append(dict(protocol=protocol,source_group=key,n_cells=len(rows),
        n_source_well_keys=int(keys.nunique()),source_well_cell_counts={str(k):int(v) for k,v in keys.value_counts().items()}))
result=dict(source_row_overlap_between_rep1_and_rep2=0,well_key='source replicate | plate annotation | well label',
    groups=records,interpretation='Metadata lineage audit only; microbulks and cells are not additional independently treated wells. Control sampling changes finite-cell and well-mixture composition.')
out=Path('runs/source-well-audit.json');out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps([r for r in records if r['protocol'].startswith('rep2') and r['source_group'].startswith('CONTROL_')],indent=2))
