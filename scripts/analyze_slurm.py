"""Validate the finished Slurm / Spark trials against all local output keys."""
import base64,csv,hashlib,json,re,statistics as st
from pathlib import Path
from datetime import datetime

OUT=Path('results/cluster')
SOURCE=Path('build')
manifest=json.loads(Path('results/manifest.json').read_text())
checks=''.join(f"{r['sha256']}  data/csv/{r['file']}\n" for r in manifest).encode()
assert checks==(SOURCE/'SHA256SUMS').read_bytes()
jar=hashlib.sha256((SOURCE/'spark-bike.jar').read_bytes()).hexdigest()
files=hashlib.sha256(checks).hexdigest()
ref=base64.b64encode(hashlib.sha256((OUT/'reference.tsv').read_bytes()).digest()).decode()
trials=[]
summary=[]
stageproof=''
for f in ('stage.log','stage567.log'):
    log=(SOURCE/f).read_text()
    stageproof+='\n'.join(s for s in log.splitlines() if 'verified 17 files' in s or 'copied ' in s or 'Granted job' in s)+'\n'
(OUT/'staging.txt').write_text(stageproof)
for n,fn in [(1,'single.log'),(2,'two.log'),(4,'four-final.log')]:
    lines=(SOURCE/fn).read_text().splitlines()
    job=next(s for s in lines if s.startswith('JOB ')).split()
    app=next(s for s in lines if s.startswith('APP\t')).split()
    assert int(job[3])==n==int(app[3]) and int(app[4])==4
    assert any(s.startswith(f'FINISH {job[1]} ') for s in lines),fn
    assert jar+'  spark-bike.jar' in lines and files+'  SHA256SUMS' in lines
    mapping={s.split()[2]:s.split()[1] for s in lines if s.startswith('WORKER ')}
    assert len(mapping)==n and all(h+' verified 17 files' in stageproof for h in mapping.values())
    keep=[]
    these=[]
    for line in lines:
        if not line.startswith(('JOB ','APP\t','WORKER ','RESULT\t','FINISH ',jar,files)):continue
        for ip,host in sorted(mapping.items(),key=lambda kv:-len(kv[0])):
            line=line.replace(ip,host)
        assert not re.search(r'\b\d+\.\d+\.\d+\.\d+\b',line)
        if line.startswith('WORKER '):
            p=line.split()
            line=' '.join(p[:2]+p[3:])
        keep.append(line)
        if not line.startswith('RESULT'): continue
        _,nodes,index,seconds,dep,arr,hours,preds,sha,workers,shuffle,remote,slow,failed,read,hosts=line.split('\t')
        assert int(nodes)==int(workers)==n and sha==ref and int(failed)==0
        assert list(map(int,[dep,arr,hours,preds]))==[15344656,15344656,3365727,50512]
        hostcounts=dict((h,int(c)) for h,c in (s.split(':') for s in hosts.strip(',').split(',')))
        assert set(hostcounts.keys())==set(mapping.values()) and min(hostcounts.values())>0
        assert (int(remote)>0)==(n>1)
        trial=dict(job=int(job[1]),app=app[1],nodes=n,cores_per_executor=4,trial=int(index),
                   seconds=float(seconds),shuffle_bytes=int(shuffle),remote_bytes=int(remote),
                   longest_task_ms=int(slow),failed_tasks=int(failed),input_bytes=int(read),
                   tasks=sum(hostcounts.values()),host_tasks=hosts.rstrip(','),sha256_base64=sha)
        these.append(trial)
        trials.append(trial)
    assert [t['trial'] for t in these]==[0,1,2,3]
    (OUT/f'{n}nodes.txt').write_text('\n'.join(keep)+'\n')
    official=these[1:]
    times=[t['seconds'] for t in official]
    mid=st.median(times)
    if n==1: baseline=mid
    duration=(datetime.fromisoformat(keep[-1].split()[-1])-datetime.fromisoformat(job[-1])).total_seconds()
    summary.append(dict(nodes=n,job=job[1],app=app[1],hostnames=sorted(mapping.values()),times=times,
         median=mid,warmup=these[0]['seconds'],speedup=baseline/mid,efficiency=baseline/mid/n,
         seconds_with_setup_and_warmup=duration,
         shuffle=st.median(t['shuffle_bytes'] for t in official),remote=st.median(t['remote_bytes'] for t in official),
         longest=st.median(t['longest_task_ms'] for t in official)))
with (OUT/'trials.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(trials[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(trials)
data=dict(bytes=sum(r['bytes'] for r in manifest),jar=jar,files=files,reference=ref,summary=summary)
(OUT/'summary.json').write_text(json.dumps(data,indent=2))
print(json.dumps(data,indent=2))
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 350" width="1000" height="350">',
     '<rect width="1000" height="350" fill="#f4f8f8"/>',
     '<g font-family="Microsoft YaHei, sans-serif" fill="#173644" font-size="17">',
     '<text x="34" y="42" font-size="24" font-weight="bold">相同的 3.01 GB 行程数据，增加节点带来多大提速？</text>',
     '<text x="34" y="75" fill="#526e7c">Slurm + Spark 3.3.1　｜　每节点 4 个计算核　｜　正式三轮的中位耗时，越短越好</text>']
for i,r in enumerate(summary):
    y=112+66*i
    width=590*r['median']/baseline
    color=['#526e7c','#269b95','#007568'][i]
    svg+=[f'<text x="34" y="{y+25}">{r["nodes"]} 节点</text>',
          f'<rect x="122" y="{y}" rx="4" width="{width:.2f}" height="34" fill="{color}"/>',
          f'<text x="{140+width}" y="{y+24}">{r["median"]:.2f} s</text>',
          f'<text x="854" y="{y+25}" font-size="22" font-weight="bold" fill="{color}">{r["speedup"]:.2f}×</text>']
svg.append('<text x="34" y="324" fill="#526e7c">含 CSV 解析、全局去重、借还聚合、预测和结果摘要。部署、数据分发、预热另计。</text></g></svg>')
(OUT/'speedup.svg').write_text(''.join(svg),encoding='utf-8')

