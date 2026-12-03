"""Warm only selected CSR vectors using two independent HDF5 readers."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json
from remote_sciplex import RangeFile


def warm(rows):
    import h5py
    r=RangeFile(Path('data/sciplex3-pilot/original-ranges'))
    with h5py.File(r,'r') as f:
        p=f['X/indptr'][...]
        for row in rows:
            start,end=int(p[row]),int(p[row+1])
            f['X/data'][start:end]
            f['X/indices'][start:end]
    return len(rows)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,default=Path('data/sciplex3-pilot/pilot-plan.json'))
    args=p.parse_args()
    plan=json.loads(args.plan.read_text())
    rows=sorted({i for group in plan['source_rows'].values() for i in group})
    # Main reader already consumes rows in forward order; start warm readers at the tail.
    chunks=[list(reversed(rows[0::2])),list(reversed(rows[1::2]))]
    with ProcessPoolExecutor(max_workers=2) as pool:
        for count in pool.map(warm,chunks):print('Warmed',count,'selected rows',flush=True)
