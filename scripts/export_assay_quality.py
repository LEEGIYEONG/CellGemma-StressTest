"""Publish completed descriptive assay checks with file integrity records."""
from pathlib import Path
import json
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import sha256,write_json


def export():
    destination=Path('results/sciplex3-assay-quality')
    if destination.exists():raise ValueError('Choose a fresh release directory')
    provenance=json.loads(Path('runs/assay-concordance/provenance.json').read_text())
    if 'Post-hoc' not in provenance['plan']['analysis']:
        raise ValueError('Require explicit post-hoc analysis labeling')
    destination.mkdir(parents=True)
    for name in ['conditions.csv','provenance.json','report.md']:
        shutil.copyfile(Path('runs/assay-concordance')/name,destination/name)
    shutil.copyfile('runs/source-well-audit.json',destination/'source-well-audit.json')
    (destination/'README.md').write_text('''# Exploratory SciPlex3 measurement checks

Post-hoc analysis chosen after inspecting the first pilot and rep2 controls30 results, before the rep2 controls240 results. All four conditions are retained. This is measured-versus-measured agreement, not CellGemma accuracy, an experimental ceiling, a significance test or a Normalized Recovery denominator.

Each source replicate uses 60 treated cells/condition and 120 plate-matched vehicle cells, the same frozen 18,205 genes and balanced k10 summed-count/depth1063/log1p processing. One source treated well per condition/replicate remains. Cell sampling, culture and plate differences are not separated. Low agreement does not establish absent biological response. Pathway scores are uniform membership-weighted RNA responses, not inferred pathway activity.

`provenance.json` preserves fixed source rows, preprocessing and source hashes. `source-well-audit.json` separately describes source plates/wells in the model-evaluation arms. Well labels must be interpreted with replicate and plate; they are reused. The two rep2 control arms share targets and nested controls. They do not add independent biological replicates.

Source-dependent reproduction: download and prepare the original data using the project protocol, then run `python scripts/audit_source_wells.py` and `python scripts/measure_assay_concordance.py` in a clean output workspace. These files are a transformed public SciPlex3 subset under upstream CC BY4.0 terms, with HGNC/WikiPathways CC0 resources; see [attribution](../sciplex3-pilot-v1/ATTRIBUTION.md). No model weights or credentials are included.
''',encoding='utf-8')
    write_json(destination/'SHA256.json',{p.name:sha256(p) for p in destination.iterdir()})
    print('Exported descriptive assay checks:',destination)


if __name__=='__main__':export()
