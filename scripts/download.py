"""Download official monthly data in verified, resumable ranges. Run from project root."""
import concurrent.futures as cf
import hashlib, json, os, time, urllib.request, zipfile, shutil
from pathlib import Path

ROOT = Path('data')
HEAD = 'ride_id,rideable_type,started_at,ended_at,start_station_name,start_station_id,end_station_name,end_station_id,start_lat,start_lng,end_lat,end_lng,member_casual'
CHUNK = 8 * 1024**2
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def fetch(job):
    url, path, start, stop, size = job
    if path.exists() and path.stat().st_size == stop-start: return
    for i in range(7):
        try:
            req = urllib.request.Request(url,headers={'Range':f'bytes={start}-{stop-1}'})
            with urllib.request.urlopen(req,timeout=60) as r:
                if r.headers.get('Content-Range')!=f'bytes {start}-{stop-1}/{size}':
                    raise ValueError(r.headers.get('Content-Range'))
                b=r.read()
                if len(b)!=stop-start: raise IOError('short read')
                path.write_bytes(b)
                return
        except Exception as e:
            print(path.name,repr(e),flush=True)
            if i==6: raise
            time.sleep(2**i)

def main():
    (ROOT/'csv').mkdir(parents=True,exist_ok=True)
    records=[]
    with cf.ThreadPoolExecutor(max_workers=10) as pool:
        for m,size,n in [(7,973875638,5),(8,1000258641,6),(9,1032411368,6)]:
            tag=f'2025{m:02}-citibike-tripdata'
            url='https://s3.amazonaws.com/tripdata/'+tag+'.zip'
            target=ROOT/(tag+'.zip')
            if not target.exists():
                parts=[(url,ROOT/f'{tag}.{i}.part',i,min(i+CHUNK,size),size) for i in range(0,size,CHUNK)]
                for i,_ in enumerate(pool.map(fetch,parts),1):
                    if i%10==0: print(m,i,len(parts),flush=True)
                with target.with_suffix('.tmp').open('wb') as out:
                    for _,p,*_ in parts:
                        with p.open('rb') as f: shutil.copyfileobj(f,out)
                target.with_suffix('.tmp').replace(target)
                for _,p,*_ in parts: p.unlink()
            if target.stat().st_size!=size: raise ValueError(target)
            with zipfile.ZipFile(target) as z:
                files=sorted(e for e in z.namelist() if e.startswith(tag+'_') and e.endswith('.csv'))
                if len(files)!=n: raise ValueError(files)
                for name in files:
                    path=ROOT/'csv'/Path(name).name
                    with z.open(name) as src, path.with_suffix('.tmp').open('wb') as dest:
                        header=src.readline()
                        if header.decode('utf-8-sig').strip()!=HEAD: raise ValueError(header)
                        dest.write(header)
                        shutil.copyfileobj(src,dest)
                    path.with_suffix('.tmp').replace(path)
                    records.append(dict(source=url,file=path.name,bytes=path.stat().st_size,sha256=sha(path)))
            print('verified',m,flush=True)
    Path('results').mkdir(exist_ok=True)
    Path('results/manifest.json').write_text(json.dumps(records,indent=2))
if __name__=='__main__': main()
