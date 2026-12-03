"""Export only verified, small public-data artifacts for repository review."""
from pathlib import Path
import argparse
import json
import shutil
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import load_bundle,load_predictions,sha256,write_json


def export(output):
    if output.exists():raise ValueError('Release directory already exists')
    root=Path(__file__).resolve().parents[1]
    bundle=root/'data/sciplex3-pilot/bundle'
    verified=root/'runs/measured-pilot-verified'
    downloaded=root/'runs/kaggle-measured-pilot-pinned-v4/downloaded-output/measured-pilot'
    load_predictions(load_bundle(bundle),downloaded/'predictions.npz')
    audit=json.loads((verified/'independent-verification.json').read_text())
    execution=json.loads((verified/'execution-provenance.json').read_text())
    if audit['status']!='verified_within_numerical_tolerances' or execution['pinned_output_version']!=4:
        raise ValueError('Release requires verified numerical outputs and pinned execution version')
    output.mkdir(parents=True)
    with zipfile.ZipFile(output/'study-bundle.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for name in ['manifest.json','compounds.csv','conditions.csv','profiles.csv','expression.npz','pathways.csv']:
            info=zipfile.ZipInfo(name,date_time=(2026,12,3,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(bundle/name).read_bytes())
    for name in ['predictions.npz','predictions.metadata.json','responses.jsonl','generation.json','bf16_probe.json','loaded_model.json','input_provenance.json']:
        shutil.copyfile(downloaded/name,output/name)
    for name in ['summary.json','conditions.csv','dose_transitions.csv','coverage.csv','pathways.csv','strata.csv',
                 'report.html','report.md','independent-verification.json','execution-provenance.json',
                 'measured_accuracy.png','measured_accuracy.svg']:
        shutil.copyfile(verified/name,output/name)
    if (verified/'full-source-supplement.json').exists():
        shutil.copyfile(verified/'full-source-supplement.json',output/'full-source-supplement.json')
    (output/'ATTRIBUTION.md').write_text('''# Data and attribution

This is a small transformed subset of public **cell-line** data, not private study or patient data.

- scPerturb harmonized source: Peidli, Stefan; Green, Tessa D.; Shen, Ciyue; Gross, Torsten; and colleagues. *scPerturb Single-Cell Perturbation Data: RNA and protein h5ad files*, https://doi.org/10.5281/zenodo.7041849. Source file `SrivatsanTrapnell2020_sciplex3.h5ad`; **CC BY 4.0**, https://creativecommons.org/licenses/by/4.0/ . Original study: Srivatsan and colleagues, 2020, GEO **GSE139944**, https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE139944 .
- Chemical SMILES annotations only: Wei, Zhiting, *Perturbation generalization H5ad datasets*, https://doi.org/10.5281/zenodo.14638780, **CC BY 4.0**. Its expression and rescaled `dose` column are not used.
- Gene identifiers: HGNC complete approved protein-coding mapping snapshot, https://www.genenames.org/download/statistics-and-files/ , **CC0**, https://www.genenames.org/about/license/ .
- Pathway membership: WikiPathways, *GMT file for Homo sapiens pathways*, version20190110, https://doi.org/10.5281/zenodo.7720670 , **CC0**.
- Model and SciPlex decoder: Google DeepMind, https://huggingface.co/google/cellgemma-e4b , revision6212145e0131d3744171739ea5232afc6aaa7c76. Model/decoder weights are downloaded separately under their upstream terms and are not included here.

Changes to source data: A549/rep1/24h selection; fixed compound split and source-row convenience sample; HGNC/decoder-vocabulary alignment; sum duplicate mapped features; balanced k10 microbulking; depth1063 and natural log1p normalization; float32 storage; shared population-mean control profiles; selected WikiPathways membership weights. Complete source selection and hashes are inside study-bundle.zip/manifest.json.

The processed data retain the applicable upstream data terms and attribution. The repository's Apache2.0 software license does not replace third-party data licenses. Predictions and reports are computational research outputs; they establish no toxicity, mechanism or clinical conclusion.
''',encoding='utf-8')
    (output/'README.md').write_text('''# First measured SciPlex3 pilot (protocol v1)

Execution output is pinned to **Kaggle version4**. The first submission receipt was v1; all seven executable source cells match. Two compounds, four conditions, one biological replicate, unknown checkpoint exposure. CellGemma Pearson change r0.6721 versus train-only mean-shift0.6768: no aggregate advantage in this pilot.

See [the full results](../../docs/MEASURED_PILOT_RESULTS.md), [protocol](../../docs/MEASURED_PILOT.md) and [data attribution](ATTRIBUTION.md). The 382 pathway membership scores are not GSEA or calibrated activity estimates. Bootstrap ranges are exploratory with n=2.

`study-bundle.zip` contains the six-file processed measured study, including the original train partition. `predictions.npz` and its sidecar contain saved real BF16 predictions. The response journal, generation and device records, verification and reports preserve supporting evidence. No model weights, API credentials, raw full dataset or private notebook account credentials are distributed.

After installing the package, reproduce scoring on CPU without downloading the LLM:

```bash
python scripts/verify_published_pilot.py --output runs/published-pilot-check
```

Original source-file checksum was not fully verified at initial pilot execution; selected byte ranges and mapping files were hash-audited. Any later whole-source verification is supplementary and does not alter this fixed bundle.
''',encoding='utf-8')
    hashes={p.name:sha256(p) for p in output.iterdir() if p.is_file()}
    write_json(output/'SHA256.json',hashes)
    print('Exported',len(hashes),'reviewed public-data artifacts;',sum(p.stat().st_size for p in output.iterdir()),'bytes')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('results/sciplex3-pilot-v1'))
    export(p.parse_args().output)
