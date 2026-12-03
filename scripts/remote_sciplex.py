"""Read pinned public HDF5 ranges with a persistent, hash-audited local cache."""
from pathlib import Path
import io
import json
import hashlib
import urllib.request
import uuid

URL = 'https://zenodo.org/api/records/7041849/files/SrivatsanTrapnell2020_sciplex3.h5ad/content'
SIZE = 2456030368
PUBLISHED_MD5 = 'd1f51b9f8de35ca07638132539da9a99'


class RangeFile(io.RawIOBase):
    def __init__(self, cache: Path, block_size=1024**2):
        super().__init__()
        self.cache = cache
        cache.mkdir(parents=True, exist_ok=True)
        self.position = 0
        self.block_size = block_size
        self.hashes = {}

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.position

    def seek(self, offset, whence=0):
        self.position = offset if whence == 0 else (self.position + offset if whence == 1 else SIZE + offset)
        if self.position < 0:
            raise ValueError('Negative seek')
        return self.position

    def block(self, start):
        end = min(start + self.block_size, SIZE) - 1
        path = self.cache / f'{start:012d}.bin'
        if path.exists() and path.stat().st_size==end-start+1:
            data = path.read_bytes()
        else:
            req = urllib.request.Request(URL + f'?range_start={start}', headers={'Range': f'bytes={start}-{end}'})
            with urllib.request.urlopen(req, timeout=45) as response:
                data = response.read(end-start+2)
                if response.status != 206 or response.headers.get('Content-Range') != f'bytes {start}-{end}/{SIZE}':
                    raise ValueError('Server did not honor exact pinned-file byte range')
            if len(data) != end-start+1:
                raise ValueError('Incomplete byte range')
            temporary=path.with_suffix('.'+uuid.uuid4().hex+'.partial')
            temporary.write_bytes(data)
            temporary.replace(path)
            print(f'Downloaded original range {start}-{end}', flush=True)
        if len(data) != end-start+1:
            raise ValueError('Invalid cached range length')
        self.hashes[path.name] = hashlib.sha256(data).hexdigest()
        return data

    def read(self, size=-1):
        if size < 0:
            size = SIZE-self.position
        size = min(size, SIZE-self.position)
        pieces = []
        while size > 0:
            start = self.position // self.block_size * self.block_size
            block = self.block(start)
            offset = self.position-start
            n = min(size, len(block)-offset)
            pieces.append(block[offset:offset+n])
            self.position += n
            size -= n
        return b''.join(pieces)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    def save_audit(self):
        audit = dict(source=URL, source_bytes=SIZE, published_md5=PUBLISHED_MD5,
                     full_file_md5_verified=False, range_sha256=self.hashes,
                     downloaded_cached_bytes=sum(p.stat().st_size for p in self.cache.glob('*.bin')),
                     note='Selected byte ranges downloaded; full-file MD5 is publisher metadata, not independently verified.')
        (self.cache / 'range-audit.json').write_text(json.dumps(audit, indent=2)+'\n')


if __name__ == '__main__':
    import h5py
    from anndata.io import read_elem
    root = Path('data/sciplex3-pilot')
    remote = RangeFile(root / 'original-ranges')
    try:
        with h5py.File(remote, 'r') as f:
            print('ROOT', list(f), dict(f['X'].attrs), flush=True)
            import pandas as pd
            obs = pd.DataFrame({k:read_elem(f['obs'][k]) for k in
                                ['cell_line','replicate','perturbation','dose_value','dose_unit','time','plate']})
            var = pd.DataFrame({k:read_elem(f['var'][k]) for k in ['gene_symbol','ensembl_id']})
            print('OBS',obs.shape,obs.columns.tolist(), flush=True)
            print(obs.head(2).to_string(), flush=True)
            print('VAR',var.shape,var.head(3).to_string(), flush=True)
            obs.to_csv(root / 'original-obs.csv',index_label='source_row')
            var.to_csv(root / 'original-var.csv',index_label='source_column')
            subset=obs[(obs.cell_line=='A549') & (obs.replicate=='rep1')]
            print('A549_REP1',len(subset), 'DOSES',subset.dose_value.value_counts().to_dict(),flush=True)
            print('PERTURBATIONS',subset.perturbation.value_counts().head(10).to_dict(),flush=True)
    finally:
        remote.save_audit()
