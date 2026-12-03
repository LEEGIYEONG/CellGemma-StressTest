"""Attach later whole-source integrity evidence without changing the fixed study bundle."""
from pathlib import Path
import json
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cellgemma_stresstest.data import sha256,write_json


source=Path('runs/measured-pilot-verified/full-source-supplement.json')
release=Path('results/sciplex3-pilot-v1')
record=json.loads(source.read_text())
if not record['full_source']['full_file_md5_verified'] or not record['all_initial_range_hashes_match_publisher_verified_full_source']:
    raise ValueError('Supplement is not verified')
hashes=json.loads((release/'SHA256.json').read_text())
for name,digest in hashes.items():
    if sha256(release/name)!=digest:raise ValueError(f'Original release artifact changed: {name}')
shutil.copyfile(source,release/'full-source-supplement.json')
readme=release/'README.md';text=readme.read_text(encoding='utf-8')
note='Later whole-source validation'
if note not in text:
    readme.write_text(text+'\n## '+note+'\n\nThe complete original source now matches its published MD5. All 701 originally used byte ranges match that verified full source. See full-source-supplement.json. This supplementary check changes neither the study bundle nor the saved predictions.\n',encoding='utf-8')
hashes['README.md']=sha256(readme)
hashes['full-source-supplement.json']=sha256(release/'full-source-supplement.json')
write_json(release/'SHA256.json',hashes)
print('Source-integrity supplement attached; original study and predictions unchanged.')
