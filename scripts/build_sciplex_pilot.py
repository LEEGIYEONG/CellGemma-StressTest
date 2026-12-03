"""Build a prespecified, overlap-aware real-response pilot from original scPerturb counts."""
from pathlib import Path
import sys
import re
import json
import hashlib
import zipfile
from collections import defaultdict

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from anndata.io import sparse_dataset
import anndata
import h5py
from remote_sciplex import RangeFile, URL, PUBLISHED_MD5
from cellgemma_stresstest.data import write_json, write_csv, load_bundle, sha256


def microbulks(counts, k=10, depth=1063.):
    """Balanced PCA-space assignment; normalize summed counts, then log1p."""
    n,g=counts.shape
    if n % k or n < 3*k:
        raise ValueError('Pilot requires >=3 equal k-cell microbulks without remainders')
    if np.any(counts<0) or not np.isfinite(counts).all() or np.any(counts != np.floor(counts)):
        raise ValueError('Raw counts must be nonnegative finite integers')
    centered=counts-counts.mean(0)
    # Eigenvectors of the small sample Gram matrix yield the same PCA coordinates.
    eigenvalues,eigenvectors=np.linalg.eigh(centered@centered.T)
    d=min(50,n-1,g-1)
    embedding=eigenvectors[:,-d:]*np.sqrt(np.maximum(0,eigenvalues[-d:]))
    m=n//k
    centers=embedding[np.linspace(0,n-1,m,dtype=int)].copy()
    previous=None
    for _ in range(30):
        rows,slots=linear_sum_assignment(cdist(embedding,np.repeat(centers,k,axis=0),metric='sqeuclidean'))
        labels=np.empty(n,dtype=int); labels[rows]=slots//k
        if previous is not None and np.array_equal(labels,previous): break
        previous=labels.copy()
        centers=np.stack([embedding[labels==i].mean(0) for i in range(m)])
    summed=np.stack([counts[labels==i].sum(0) for i in range(m)])
    libraries=summed.sum(1)
    if np.any(libraries<=0): raise ValueError('Zero-library microbulk')
    return np.log1p(depth*summed/libraries[:,None]),labels


def build(root=Path('data/sciplex3-pilot')):
    output=root/'bundle'
    if output.exists(): raise ValueError('Pilot bundle already exists')
    obs=pd.read_csv(root/'original-obs.csv')
    var=pd.read_csv(root/'original-var.csv',keep_default_na=False)
    hgnc=pd.read_csv(root/'hgnc_complete_set.txt',sep='\t',dtype=str,keep_default_na=False)
    hgnc=hgnc[(hgnc.status=='Approved') & (hgnc.locus_group=='protein-coding gene')]
    prior=json.loads((root/'model-inputs/decoders/sciplex/mean_delta_global.json').read_text())
    whitelist=[g.upper() for g in prior]
    ensemble_to_symbol=dict(zip(hgnc.ensembl_gene_id,hgnc.symbol.str.upper()))
    mapped=[ensemble_to_symbol.get(x,'') for x in var.ensembl_id]
    available=set(mapped)&set(whitelist)
    genes=[g for g in whitelist if g in available]
    if len(genes)<15000: raise ValueError('Insufficient protein-coding gene coverage')
    gene_index={g:i for i,g in enumerate(genes)}
    cols=[i for i,g in enumerate(mapped) if g in gene_index]
    projection=sparse.csr_matrix((np.ones(len(cols)),(cols,[gene_index[mapped[i]] for i in cols])),
                                 shape=(len(var),len(genes)))
    # Structures only are imported from the checked derivative. Its expression and rescaled dose are unused.
    derivative=anndata.read_h5ad(root/'sciplex3_A549.h5ad',backed='r')
    clean=lambda x:re.sub('[^a-z0-9]','',str(x).lower())
    structures=defaultdict(set)
    for name,smiles in zip(derivative.obs.perturbation,derivative.obs.SMILES):
        structures[clean(name)].add(str(smiles))
    derivative.file.close()
    population=obs[(obs.cell_line=='A549') & (obs.replicate=='rep1') & (obs.time==24)]
    doses=[100.,10000.]  # Original nM, i.e. 0.1 and 10 uM. Never use derivative `dose`.
    eligible=[]
    for drug,group in population.groupby('perturbation'):
        if drug=='control' or len(structures[clean(drug)])!=1: continue
        if all(len(group[(group.dose_value==dose)&(group.dose_unit=='nM')])>=30 for dose in doses):
            eligible.append(drug)
    ordered=sorted(eligible,key=lambda x:hashlib.sha256(('CellGemma-pilot-v1:'+x).encode()).hexdigest())
    test_drugs,train_drugs=ordered[:2],ordered[2:10]
    if len(train_drugs)!=8: raise ValueError('Insufficient eligible compounds')
    controls=population[population.perturbation=='control'].sort_values('source_row').head(30).source_row.tolist()
    groups={'CONTROL':controls}
    compounds=[]; conditions=[]
    for i,drug in enumerate(train_drugs+test_drugs):
        did=f'D{i:02d}'
        compounds.append(dict(compound_id=did,name=drug,smiles=next(iter(structures[clean(drug)])),
                              training_exposure='unknown',exposure_evidence='SciPlex3 is a named training corpus; exact checkpoint holdout unavailable'))
        for dose in doses:
            cid=f'{did}_{dose:g}nM'
            groups[cid]=population[(population.perturbation==drug)&(population.dose_value==dose)&
                                    (population.dose_unit=='nM')].sort_values('source_row').head(30).source_row.tolist()
            conditions.append(dict(condition_id=cid,compound_id=did,context='A549',dose_um=dose/1000,
                                   time_h=24,split='test' if drug in test_drugs else 'train'))
    plan=dict(test_drugs=test_drugs,train_drugs=train_drugs,dose_nm=doses,replicate='rep1',source_rows=groups,
              gene_count=len(genes), selection='Eligibility and SHA256 order fixed before expression/prediction inspection; first 30 published source rows per condition')
    write_json(root/'pilot-plan.json',plan)
    print('PRESPECIFIED_PLAN',json.dumps({k:v for k,v in plan.items() if k!='source_rows'}),flush=True)
    selected=sorted({i for group in groups.values() for i in group})
    remote=RangeFile(root/'original-ranges')
    try:
        with h5py.File(remote,'r') as handle:
            # Read CSR vectors explicitly: some AnnData/SciPy indexing combinations
            # fall back to materializing the complete 1-billion-entry source matrix.
            group=handle['X']
            pointers=group['indptr'][...]
            vectors=[]; column_vectors=[]; ends=[0]
            for row in selected:
                start,end=int(pointers[row]),int(pointers[row+1])
                vectors.append(group['data'][start:end])
                column_vectors.append(group['indices'][start:end])
                ends.append(ends[-1]+end-start)
            subset=sparse.csr_matrix((np.concatenate(vectors),np.concatenate(column_vectors),np.array(ends)),
                                     shape=(len(selected),len(var)))
            counts=subset@projection
            counts=counts.toarray()
    finally: remote.save_audit()
    index={row:i for i,row in enumerate(selected)}
    processed={};lineage={}
    for key,members in groups.items():
        values,labels=microbulks(counts[[index[i] for i in members]])
        processed[key]=values
        lineage[key]=[dict(microbulk=i,source_rows=[members[j] for j in range(len(members)) if labels[j]==i]) for i in range(3)]
    profiles=[];expression=[]
    for c in conditions:
        cid=c['condition_id']
        profiles.append(dict(sample_id=cid+'_control',condition_id=cid,role='control',replicate_id='rep1_condition_mean'))
        expression.append(processed['CONTROL'].mean(0))
        for i,values in enumerate(processed[cid]):
            profiles.append(dict(sample_id=f'{cid}_treated_{i}',condition_id=cid,role='treated',replicate_id=f'rep1_microbulk_{i}'))
            expression.append(values)
    entrez={row.entrez_id:row.symbol.upper() for row in hgnc.itertuples() if row.entrez_id}
    pathways=[]
    for line in (root/'wikipathways-20190110.gmt').read_text().splitlines():
        name,url,*ids=line.split('\t')
        members=sorted({entrez[i] for i in ids if i in entrez})
        if 10<=len(members)<=300 and len(set(members)&available)>=10:
            pathways.extend(dict(pathway=name,gene=g,weight=1) for g in members)
    provenance=dict(original_source=URL,published_full_md5=PUBLISHED_MD5,
                    full_file_md5_verified=False,range_audit=json.loads((root/'original-ranges/range-audit.json').read_text()),
                    source_sha256={name:sha256(root/name) for name in ['original-obs.csv','original-var.csv','hgnc_complete_set.txt','wikipathways-20190110.gmt','sciplex3_A549.h5ad.gz','pilot-plan.json']},
                    source_rows=groups,microbulk_lineage=lineage,normalization_genes=len(genes),
                    dropped_source_features=len(var)-len(cols),duplicated_symbol_features=len(cols)-len(genes))
    manifest=dict(schema_version=1,dataset_id='sciplex3-A549-rep1-budgeted-pilot-v1',evidence_kind='measured',
        source=URL,license='scPerturb Zenodo 7041849 CC-BY-4.0; Srivatsan et al. 2020 GSE139944; derivative structures Zenodo14638780 CC-BY-4.0; HGNC and WikiPathways CC0',
        expression_space='log1p_library_normalized',storage_dtype='float32',
        preprocessing='HGNC approved protein-coding Ensembl alignment intersected with decoder vocabulary; duplicate mapped counts summed; first30 source rows; balanced PCA microbulks k10; summed counts depth1063 log1p; one population-mean control input per condition',
        split_description='Eight hash-selected study-train compounds, two hash-selected study-test compounds; two prespecified doses; no outcome-based selection',
        model_exposure_audit='SciPlex3 named in checkpoint training corpus; exact compound/condition exposure unknown; this is overlap-aware descriptive accuracy, not external OOD',
        pathway_resource='WikiPathways20190110 Homo sapiens GMT; Entrez->HGNC protein coding; sets10-300 with>=10 measured genes; positive uniform membership weights; mean RNA response, NOT GSEA or pathway activity',
        decoder_compatibility='Released sciplex decoder, raw summed k10 microbulks normalized depth1063; gene intersection and condition-mean control are pilot deviations; no calibration claim or exact benchmark replication',
        study_limitations=['Only two test compounds and one biological replicate; compound bootstrap is descriptive.',
          'Control population pooled within A549 rep1; plate effects are not isolated.',
          'Thirty source-order cells per condition; sensitivity to sampling and generation not yet measured.',
          'Exact paper HGNC vocabulary and balanced clustering details may differ; no response-strength filtering or OT pairing.',
          'Fixed 2048-token output budget; capped generations evaluated as a budgeted predictor, not full EOS generations.'],
        import_provenance=provenance)
    output.mkdir()
    write_json(output/'manifest.json',manifest)
    for name,rows in [('compounds',compounds),('conditions',conditions),('profiles',profiles),('pathways',pathways)]:write_csv(output/f'{name}.csv',rows)
    # Standard NPZ with LZMA members compresses identical shared-control rows;
    # NumPy/stdlib zipfile read it without a custom decoder.
    arrays=dict(genes=np.array(genes),sample_ids=np.array([p['sample_id'] for p in profiles]),
                expression=np.stack(expression).astype(np.float32))
    with zipfile.ZipFile(output/'expression.npz','w',compression=zipfile.ZIP_LZMA) as archive:
        for name,values in arrays.items():
            with archive.open(name+'.npy','w') as stream: np.save(stream,values,allow_pickle=False)
    load_bundle(output)
    print('VALIDATED_MEASURED_BUNDLE',len(genes),len(conditions),len(profiles),flush=True)
    return output


if __name__=='__main__': build()
