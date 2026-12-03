"""Export one completed, pinned and numerically verified rep2 arm."""
from pathlib import Path
import argparse
import json
import shutil
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import load_bundle,load_predictions,sha256,write_json


def export(amount,version=1):
    root=Path(__file__).resolve().parents[1]
    bundle=root/f'data/sciplex3-pilot/rep2-controls{amount}-bundle'
    job=root/f'runs/kaggle-rep2-controls{amount}';download=job/'downloaded-output/measured-pilot'
    verified=root/f'runs/rep2-controls{amount}-verified'
    destination=root/f'results/sciplex3-rep2-controls{amount}'
    if destination.exists():raise ValueError('Release already exists')
    status=json.loads((job/'status.json').read_text());info=json.loads((job/'remote-info.json').read_text())
    if status['status']!='KernelWorkerStatus.COMPLETE' or not status['ref'].endswith(f'/{version}'):
        raise ValueError('Require a completed version-pinned run')
    if info['requested_version']!=version or not info['executable_cells_identical']:
        raise ValueError('Require source-cell verification for the pinned version')
    audit=json.loads((verified/'independent-verification.json').read_text())
    if audit['status']!='verified_within_numerical_tolerances':raise ValueError('Numerical verification is required')
    b=load_bundle(bundle);load_predictions(b,download/'predictions.npz')
    destination.mkdir(parents=True)
    with zipfile.ZipFile(destination/'study-bundle.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in ['manifest.json','compounds.csv','conditions.csv','profiles.csv','expression.npz','pathways.csv']:
            entry=zipfile.ZipInfo(name,date_time=(2026,12,3,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(entry,(bundle/name).read_bytes())
    for name in ['predictions.npz','predictions.metadata.json','responses.jsonl','generation.json','bf16_probe.json','loaded_model.json','input_provenance.json']:
        shutil.copyfile(download/name,destination/name)
    for name in ['summary.json','conditions.csv','dose_transitions.csv','coverage.csv','pathways.csv','strata.csv','report.html','report.md','independent-verification.json']:
        shutil.copyfile(verified/name,destination/name)
    remote_summary=json.loads((job/'downloaded-output/measured-evaluation/summary.json').read_text())
    write_json(destination/'execution-provenance.json',dict(pinned_version=version,status=status,source_info=info,
       receipt=json.loads((job/'push-receipt.json').read_text()),runtime_environment=remote_summary['environment'],
       timestamp_note='API server last_run_time is retained verbatim; no experiment chronology or independence claim relies on it.'))
    metadata=json.loads((download/'predictions.metadata.json').read_text())
    (destination/'README.md').write_text(f'''# Rep2 plate-matched controls{amount}

Pinned Kaggle version{version}; all executable source cells match the submitted notebook. Four actual BF16 predictions, 18,205 genes, two test compounds. Rep1 training profiles and the prior remain unchanged. Rep2 treated samples90 cells/condition; controls{amount} cells/plate; balanced k10, depth1063 and log1p. Model inputs are population-mean controls, a pilot approximation.

**Capped predictions: {metadata['truncated_samples']}/4** under the frozen2,048-token budget. Scores describe that budgeted predictor, not a complete-generation benchmark. One generation per condition leaves sampling variability unresolved. These are dependent control-sensitivity arms, not additional independent biological replicates or independent OOD validation.

The data are a transformed public SciPlex3 subset under the applicable upstream **CC BY4.0** terms, with HGNC and WikiPathways CC0 resources. See [full attribution](../sciplex3-pilot-v1/ATTRIBUTION.md). Additional changes: fixed hash sampling from A549 rep2/24h, plate-matched nested vehicle controls, nine treated microbulks/condition, and unchanged frozen rep1 training inputs. No model weights, credentials or full original dataset are included.

See [the frozen protocol](../../docs/REPLICATE_ROBUSTNESS_PROTOCOL.md). Reproduce scoring without GPU/LLM weights:

```bash
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls{amount} --output runs/check-rep2-controls{amount}
```

The two arms share all treated profiles and nested controls. Their scores must not be pooled as eight independent compound validations. Input/source integrity and CPU reconstruction checks are preserved with the results.
''',encoding='utf-8')
    hashes={p.name:sha256(p) for p in destination.iterdir() if p.is_file()}
    write_json(destination/'SHA256.json',hashes)
    print('Exported verified arm',amount,'files',len(hashes),'bytes',sum(p.stat().st_size for p in destination.iterdir()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--control-cells',type=int,choices=[30,240],required=True)
    p.add_argument('--version',type=int,default=1)
    a=p.parse_args()
    if a.version<1:p.error('--version must be positive')
    export(a.control_cells,a.version)
