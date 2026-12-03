"""Embed a reviewed real-response pilot bundle in a private BF16 notebook."""
from pathlib import Path
import argparse
import base64
import hashlib
import io
import zipfile
import json
import nbformat
from prepare_kaggle_kernel import prepare


def build(bundle:Path, output:Path):
    manifest=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
    path=prepare(output)
    original=nbformat.read(path,as_version=4)
    source=next(c for c in original.cells if c.cell_type=='code' and '_source_archive =' in c.source)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in ['manifest.json','compounds.csv','conditions.csv','profiles.csv','expression.npz','pathways.csv']:
            archive.writestr(name,(bundle/name).read_bytes())
    payload=buffer.getvalue()
    unpack=f'''import base64, hashlib, io, zipfile
_payload=base64.b64decode({base64.b64encode(payload).decode()!r})
assert hashlib.sha256(_payload).hexdigest()=={hashlib.sha256(payload).hexdigest()!r}
BUNDLE=Path('/kaggle/working/sciplex3-pilot-bundle')
BUNDLE.mkdir()
with zipfile.ZipFile(io.BytesIO(_payload)) as archive:
    assert set(archive.namelist())=={{'manifest.json','compounds.csv','conditions.csv','profiles.csv','expression.npz','pathways.csv'}}
    archive.extractall(BUNDLE)
del _payload
print('Pinned public measured bundle extracted.')'''
    n=nbformat.v4.new_notebook(metadata=original.metadata)
    n.cells=[nbformat.v4.new_markdown_cell(f'''# CellGemma measured SciPlex3 BF16 study

Dataset: `{manifest['dataset_id']}`.
Real A549 responses, two drugs at 0.1 and 10 uM. Four test conditions.
Study train: eight disjoint compounds. Checkpoint exposure is unknown; SciPlex3
is a named training corpus. This is descriptive accuracy, not independent OOD.
Fixed 2048-token output budget, condition-mean inputs and protocol-specific
sampling make this a pilot rather than a replication of the paper benchmark.
Sources and selection/processing provenance are embedded in the bundle manifest.
'''),
      nbformat.v4.new_code_cell("from pathlib import Path\nPROJECT_ROOT=Path('/kaggle/working/CellGemma-StressTest')"),source,
      nbformat.v4.new_code_cell(unpack),
      nbformat.v4.new_code_cell("""import subprocess,sys
subprocess.check_call([sys.executable,'-m','pip','install','--quiet','--upgrade',
                      'transformers>=5.25,<6','accelerate>=1','safetensors>=0.4','huggingface_hub>=0.33','rdkit'])
sys.path.insert(0,str(PROJECT_ROOT/'src'))
from cellgemma_stresstest.data import load_bundle
b=load_bundle(BUNDLE)
print('MEASURED',len(b.genes),'genes;',len(b.conditions),'conditions')
"""),
      nbformat.v4.new_code_cell("""from cellgemma_stresstest.measured_gpu import run_measured_pilot
PREDICTIONS=run_measured_pilot(BUNDLE,Path('/kaggle/working/measured-pilot'),
    revision='6212145e0131d3744171739ea5232afc6aaa7c76',max_new_tokens=2048,seed=42)
"""),
      nbformat.v4.new_code_cell("""from cellgemma_stresstest.evaluate import evaluate
summary=evaluate(BUNDLE,PREDICTIONS,Path('/kaggle/working/measured-evaluation'),bootstrap=2000,seed=42)
import json
print(json.dumps({'test_conditions':summary['n_test_conditions'],'metrics':summary['summary_metrics'],'warnings':summary['warnings']},indent=2))
"""),
      nbformat.v4.new_code_cell("""import shutil
shutil.make_archive('/kaggle/working/measured-pilot-artifacts','zip','/kaggle/working/measured-pilot')
shutil.make_archive('/kaggle/working/measured-evaluation-artifacts','zip','/kaggle/working/measured-evaluation')
""")]
    for cell in n.cells:
        if cell.cell_type=='code':compile(cell.source,'measured-pilot-cell','exec')
    n.metadata['cellgemma_stresstest']['default_mode']='real-measured-sciplex3-bf16-pilot'
    n.metadata['cellgemma_stresstest']['bundle_archive_sha256']=hashlib.sha256(payload).hexdigest()
    nbformat.validate(n);nbformat.write(n,path)
    print('Measured pilot notebook',path,'bytes',path.stat().st_size)
    return path


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,default=Path('data/sciplex3-pilot/bundle'))
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();build(a.bundle,a.output)
