"""Fetch one pinned public SciPlex3 derivative; verify before decompressing."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import hashlib
import json
import shutil
import urllib.request
from datetime import datetime, timezone

URL = 'https://zenodo.org/api/records/14638780/files/sciplex3_A549.h5ad.gz/content'
SIZE = 94199460
MD5 = '6dcf553e0e2026f0945fa2c36e49edca'
REVISION = '6212145e0131d3744171739ea5232afc6aaa7c76'


def resources(output: Path):
    sources = {
        'hgnc_complete_set.txt':'https://storage.googleapis.com/public-download-files/hgnc/tsv/tsv/hgnc_complete_set.txt',
        'wikipathways-20190110.gmt':'https://zenodo.org/api/records/7720670/files/wikipathways-20190110-gmt-Homo_sapiens.gmt/content',
    }
    for name in ['config.json','model.safetensors','mean_delta_global.json']:
        sources['model-inputs/decoders/sciplex/'+name]=f'https://huggingface.co/google/cellgemma-e4b/resolve/{REVISION}/decoders/sciplex/{name}'
    records={}
    for name,url in sources.items():
        path=output/name
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            temporary=path.with_suffix(path.suffix+'.partial')
            with urllib.request.urlopen(url,timeout=45) as source,temporary.open('wb') as stream:
                shutil.copyfileobj(source,stream)
            temporary.rename(path)
        data=path.read_bytes()
        if name=='wikipathways-20190110.gmt' and hashlib.md5(data).hexdigest()!='bd257da3c99dcae0641958e3e0594f29':
            raise ValueError('Pinned pathway GMT checksum mismatch')
        records[name]=dict(source=url,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
    records['retrieved_utc']=datetime.now(timezone.utc).isoformat()
    (output/'resource-downloads.json').write_text(json.dumps(records,indent=2)+'\n')


def fetch(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output).free < 2 * 1024**3:
        raise ValueError('Reserve at least 2 GiB for source and extracted pilot')
    archive = output / 'sciplex3_A549.h5ad.gz'
    if not archive.exists():
        chunk = 4 * 1024**2
        ranges = [(start, min(start + chunk, SIZE) - 1) for start in range(0, SIZE, chunk)]
        def part(pair):
            start, end = pair
            req = urllib.request.Request(URL + f'?range_start={start}', headers={'Range': f'bytes={start}-{end}'})
            with urllib.request.urlopen(req, timeout=45) as response:
                data = response.read(end - start + 2)
                expected = f'bytes {start}-{end}/{SIZE}'
                if response.status != 206 or response.headers.get('Content-Range') != expected or len(data) != end-start+1:
                    raise ValueError(f'Unexpected range response for {start}')
            print(f'Fetched {start}-{end}', flush=True)
            return data
        temporary = output / 'download.partial'
        with ThreadPoolExecutor(max_workers=3) as pool, temporary.open('wb') as stream:
            for data in pool.map(part, ranges):
                stream.write(data)
        if hashlib.md5(temporary.read_bytes()).hexdigest() != MD5:
            raise ValueError('Published MD5 mismatch; archive not promoted')
        temporary.rename(archive)
    digest = hashlib.md5(archive.read_bytes()).hexdigest()
    if archive.stat().st_size != SIZE or digest != MD5:
        raise ValueError('Pinned source size/checksum mismatch')
    raw = output / 'sciplex3_A549.h5ad'
    if not raw.exists():
        temporary = output / 'extract.partial'
        with gzip.open(archive, 'rb') as source, temporary.open('wb') as stream:
            shutil.copyfileobj(source, stream)
        temporary.rename(raw)
    record = dict(source=URL, record='https://zenodo.org/records/14638780',
                  derivative_license='CC-BY-4.0', gzip_bytes=SIZE, gzip_md5=digest,
                  h5ad_bytes=raw.stat().st_size, h5ad_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
                  checkpoint_exposure='unknown at compound/condition level; SciPlex3 is a named training corpus',
                  original_accession='GSE139944')
    (output / 'download.json').write_text(json.dumps(record, indent=2) + '\n')
    resources(output)
    print(json.dumps(record), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('data/sciplex3-pilot'))
    fetch(parser.parse_args().output)
