"""Fetch the pinned Hadoop client for local compilation and testing."""
import concurrent.futures, urllib.request, hashlib
from pathlib import Path
def get(spec):
    group,name,v=spec.split(':')
    f=Path('tools')/f'{name}-{v}.jar'
    url=f'https://repo.maven.apache.org/maven2/{group.replace(".", "/")}/{name}/{v}/{f.name}'
    def read(suffix):
        with urllib.request.urlopen(url+suffix,timeout=90) as r: return r.read()
    b=f.read_bytes() if f.exists() else read('')
    if hashlib.sha1(b).hexdigest()!=read('.sha1').decode().split()[0]: raise ValueError(name)
    f.write_bytes(b)
    print(name,len(b),flush=True)
Path('tools').mkdir(exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(5) as ex:
    list(ex.map(get,['com.globalmentor:hadoop-bare-naked-local-fs:0.1.0','org.apache.hadoop:hadoop-client-api:3.3.6','org.apache.hadoop:hadoop-client-runtime:3.3.6',
                     'org.slf4j:slf4j-api:1.7.36','org.slf4j:slf4j-simple:1.7.36','commons-logging:commons-logging:1.2']))

