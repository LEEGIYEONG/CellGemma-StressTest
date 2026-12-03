"""Re-score the small distributed measured fixture without LLM weights or GPU."""
from pathlib import Path
import argparse
import json
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import sha256
from cellgemma_stresstest.evaluate import evaluate
from verify_measured_pilot import numerical_difference


def verify(source,output):
    if output.exists():raise ValueError('Choose a new verification output')
    hashes=json.loads((source/'SHA256.json').read_text())
    for name,digest in hashes.items():
        if Path(name).name!=name or sha256(source/name)!=digest:raise ValueError('Published artifact hash mismatch')
    bundle=output/'bundle';bundle.mkdir(parents=True)
    allowed={'manifest.json','compounds.csv','conditions.csv','profiles.csv','expression.npz','pathways.csv'}
    with zipfile.ZipFile(source/'study-bundle.zip') as z:
        if set(z.namelist())!=allowed:raise ValueError('Unexpected archive paths')
        z.extractall(bundle)
    result=evaluate(bundle,source/'predictions.npz',output/'evaluation',seed=42,bootstrap=2000)
    reference=json.loads((source/'summary.json').read_text())
    error=numerical_difference(result['summary_metrics'],reference['summary_metrics'])
    if error>1e-10:raise ValueError(f'Published score mismatch {error}')
    print('Published measured scores reproduced; maximum metric difference:',error)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=Path('results/sciplex3-pilot-v1'))
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();verify(a.source,a.output)
