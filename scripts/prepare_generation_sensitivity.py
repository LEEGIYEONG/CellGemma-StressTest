"""Freeze the sensitivity plan and build one private reproducible BF16 notebook."""
from pathlib import Path
import hashlib
import json
import sys
import nbformat

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from cellgemma_stresstest.data import load_bundle,bundle_hashes,fit_mean_shift,array_digest,write_json
from build_measured_pilot_notebook import build


def prepare():
    bundle=ROOT/'data/sciplex3-pilot/rep2-controls240-bundle';b=load_bundle(bundle)
    plan_path=ROOT/'data/sciplex3-pilot/generation-sensitivity-plan.json'
    if plan_path.exists():raise ValueError('Frozen plan already exists; do not overwrite')
    code=ROOT/'src/cellgemma_stresstest/generation_sensitivity.py'
    source_files=sorted((ROOT/'src/cellgemma_stresstest').glob('*.py'))
    plan=dict(protocol_id='sciplex3-generation-sensitivity-v1',revision='6212145e0131d3744171739ea5232afc6aaa7c76',
        seeds=[42,1729,20261204],budgets=[2048,4096,8192],conditions=sorted(cid for cid,c in b.conditions.items() if c['split']=='test'),
        bundle_hashes=bundle_hashes(b),prior_sha256=array_digest(fit_mean_shift(b)),
        source_sha256={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
        historical_release_manifest_sha256={p.parent.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'results').glob('sciplex3-*/SHA256.json'))},
        start_deadline_seconds=7200,protocol_sha256=hashlib.sha256((ROOT/'docs/GENERATION_SENSITIVITY_PROTOCOL.md').read_bytes()).hexdigest(),
        seed_policy='Reset the same explicit seed immediately before each condition generation',
        method='Generate one trajectory to8192 or stop; independently decode nested token prefixes',
        evidence='Computational sensitivity in two compounds; not additional biological replicates or independent OOD')
    folder=ROOT/'runs/kaggle-generation-sensitivity-v1'
    notebook=build(bundle,folder);n=nbformat.read(notebook,as_version=4)
    n.cells[0].source='# CellGemma generation length and seed sensitivity\n\nFrozen 4-condition × 3-seed grid. Coupled2048/4096/8192 token prefixes. Unknown checkpoint exposure; exploratory computational sensitivity only.'
    pip=next(c for c in n.cells if c.cell_type=='code' and 'subprocess.check_call' in c.source)
    pip.source=pip.source.replace("'transformers>=5.25,<6','accelerate>=1','safetensors>=0.4','huggingface_hub>=0.33','rdkit'", "'transformers==5.25.1','accelerate==1.16.0','safetensors==0.8.0','huggingface_hub>=0.33','rdkit==2026.9.3'")
    if "'transformers==5.25.1'" not in pip.source:raise ValueError('Numerical stack pin was not applied')
    idx=next(i for i,c in enumerate(n.cells) if c.cell_type=='code' and 'PREDICTIONS=run_measured_pilot' in c.source)
    literal=repr(json.dumps(plan,sort_keys=True))
    n.cells[idx].source=f'''import json,hashlib,shutil,traceback
from cellgemma_stresstest.generation_sensitivity import run
PLAN=json.loads({literal})
for name,digest in PLAN['source_sha256'].items():
    assert hashlib.sha256((PROJECT_ROOT/name).read_bytes()).hexdigest()==digest
OUT=Path('/kaggle/working/generation-sensitivity')
try:
    run(BUNDLE,OUT,PLAN)
finally:
    if OUT.exists():
        shutil.make_archive('/kaggle/working/sensitivity-artifacts','zip',OUT)
'''
    n.cells=n.cells[:idx+1]
    n.metadata['cellgemma_stresstest']['default_mode']='real-bf16-generation-sensitivity'
    for c in n.cells:
        if c.cell_type=='code':compile(c.source,'sensitivity-cell','exec')
    nbformat.validate(n);nbformat.write(n,notebook)
    if notebook.stat().st_size>=1_000_000:raise ValueError('Notebook exceeds upload source limit')
    write_json(plan_path,plan)
    write_json(folder/'frozen-plan.json',plan)
    print('Frozen12 trajectories /36 prefixes; notebook bytes',notebook.stat().st_size)


if __name__=='__main__':prepare()
