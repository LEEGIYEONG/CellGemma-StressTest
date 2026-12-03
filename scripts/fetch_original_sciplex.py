"""Complete the pinned original H5AD, reusing cached ranges, then verify publisher MD5."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import shutil
import urllib.request
from remote_sciplex import URL,SIZE,PUBLISHED_MD5


def digest(path,algorithm='md5'):
    h=hashlib.new(algorithm)
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(4*1024**2),b''):h.update(block)
    return h.hexdigest()


def save_verification(root,target,checksum):
    record=dict(source=URL,bytes=SIZE,published_md5=PUBLISHED_MD5,observed_md5=checksum,
                full_file_md5_verified=True,sha256=digest(target,'sha256'))
    (root/'full-source-verification.json').write_text(json.dumps(record,indent=2)+'\n')
    return record


def fetch(root=Path('data/sciplex3-pilot')):
    target=root/'SrivatsanTrapnell2020_sciplex3.h5ad'
    if target.exists():
        checksum=digest(target)
        if checksum!=PUBLISHED_MD5:raise ValueError('Existing full source fails publisher MD5')
        save_verification(root,target,checksum)
        print('Existing full original verified',flush=True);return target
    if shutil.disk_usage(root).free<4*1024**3:raise ValueError('Reserve at least4 GiB for full original download')
    temporary=target.with_suffix('.partial');state_path=root/'full-source-download-state.json'
    records=json.loads(state_path.read_text()) if state_path.exists() else {}
    if not temporary.exists():
        with temporary.open('wb') as stream:stream.truncate(SIZE)
        records={}
    valid=set();unit=1024**2
    with temporary.open('r+b') as stream:
        # Every existing partial interval must be rechecked before trusting resume state.
        for start_text,r in list(records.items()):
            start=int(start_text);stream.seek(start);data=stream.read(r['length'])
            if hashlib.sha256(data).hexdigest()==r['sha256']:
                valid.update(range(start//unit,(start+r['length']-1)//unit+1))
            else:records.pop(start_text)
        reused=0
        for block in (root/'original-ranges').glob('*.bin'):
            start=int(block.stem);expected=min(unit,SIZE-start)
            if start//unit in valid or block.stat().st_size!=expected:continue
            data=block.read_bytes();stream.seek(start);stream.write(data)
            records[str(start)]=dict(length=len(data),sha256=hashlib.sha256(data).hexdigest())
            valid.add(start//unit);reused+=len(data)
        stream.flush();state_path.write_text(json.dumps(records))
        ranges=[];start=0
        while start<SIZE:
            if start//unit in valid:start+=unit;continue
            end=start
            while end<SIZE and end//unit not in valid and end-start<16*unit:end+=unit
            ranges.append((start,min(end,SIZE)-1));start=end
        print('REUSE_MIB',round(reused/unit,1),'MISSING_MIB',round(sum(e-s+1 for s,e in ranges)/unit,1),'REQUESTS',len(ranges),flush=True)
        def download(pair):
            start,end=pair
            req=urllib.request.Request(URL+f'?full_range_start={start}',headers={'Range':f'bytes={start}-{end}'})
            with urllib.request.urlopen(req,timeout=60) as response:
                data=response.read(end-start+2)
                if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{end}/{SIZE}' or len(data)!=end-start+1:
                    raise ValueError(f'Invalid source range {start}-{end}')
            return start,data
        completed=0
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures=[pool.submit(download,pair) for pair in ranges]
            for future in as_completed(futures):
                position,data=future.result();stream.seek(position);stream.write(data);stream.flush()
                records[str(position)]=dict(length=len(data),sha256=hashlib.sha256(data).hexdigest())
                state_path.write_text(json.dumps(records));completed+=len(data)
                print('DOWNLOADED_MIB',round(completed/unit,1),flush=True)
    checksum=digest(temporary)
    if checksum!=PUBLISHED_MD5:raise ValueError(f'Full source MD5 mismatch: {checksum}')
    temporary.rename(target)
    record=save_verification(root,target,checksum)
    print('VERIFIED_FULL_ORIGINAL',json.dumps(record),flush=True)
    return target


if __name__=='__main__':fetch()
