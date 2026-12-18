"""From the project root run python scripts/audit_report.py. Standard library only."""
from pathlib import Path
from collections import Counter,defaultdict
from datetime import date
from statistics import median
from csv import DictReader
import json,math
def rows(name):
    with open(Path('results')/(name+'.csv'),encoding='utf-8-sig') as f:
        return list(DictReader(f))
alias={x['raw_id']:x['station'] for x in rows('aliases')}
def key(s):return alias.get(s,s)
actual=defaultdict(Counter)
for r in rows('peak'):
    actual[r['dt']][key(r['station'])]+=int(r['dep'])-int(r['arr'])
forecasts=defaultdict(Counter)
for r in rows('forecast_mr'):
    for m in ('prev','avg4'):
        forecasts[r['dt'],m][key(r['station'])]+=float(r[m])
balances=defaultdict(Counter)
for r in rows('routes'):
    a=balances[r['dt'],r['method']]
    assert 0<float(r['meters'])<=1000 and r['source']!=r['dest']
    a[r['source']]-=int(r['bikes'])
    a[r['dest']]+=int(r['bikes'])
daily=defaultdict(dict)
for r in rows('backtest'):
    t,m=r['dt'],r['method']
    a=actual[t];b=balances[t,m]
    assert sum(b.values())==0 and sum(v for v in b.values() if v>0)==int(r['moved'])<=100
    base=sum(max(v,0) for v in a.values())
    gain=sum(min(max(a[s],0),v) for s,v in b.items() if v>0)
    cost=sum(max(a[s]-v,0)-max(a[s],0) for s,v in b.items() if v<0)
    assert (base,base-gain+cost,gain-cost)==tuple(int(r[k]) for k in ('base','residual','improvement'))
    if m!='none':
        f=forecasts[t,m]
        assert len(f)==2224 and set(a)<=set(f)
        mae=sum(abs(a[s]-v) for s,v in f.items())/len(f)
        assert math.isclose(mae,float(r['mae']))
        daily[m][t]=(gain,cost,gain-cost,mae)
for m,z in daily.items():
    assert len(z)==22
    print(m,'gain, cost, benefit, mean absolute error:',*[sum(p)/n for p,n in zip(zip(*z.values()),(1,1,1,22))])
print('wins over previous week',sum(v[2]>daily['prev'][d][2] for d,v in daily['avg4'].items()))
print('9/1 and 9/17',*[daily['avg4']['2025-09-'+t] for t in ('01','17')])
hours=Counter();peaks=Counter()
for r in rows('traffic'):
    t=r['dt'];h=int(r['hr']);n=int(r['departures'])
    if '2025-07-01'<=t<'2025-10-01':
        hours[date.fromisoformat(t).weekday()<5,h]+=n
        if h in (7,8):peaks[t]+=n
assert len(peaks)==92
series=[[hours[wd,h]/sum((date.fromisoformat(d).weekday()<5)==wd for d in peaks) for h in range(24)] for wd in (True,False)]
aug=sum(peaks['2025-08-'+x] for x in ('04','11','18','25'))/4
print('August Mondays, Sept 1, drop:',aug,peaks['2025-09-01'],1-peaks['2025-09-01']/aug)
trials=rows('cluster/trials')
ref=json.loads(Path('results/cluster/summary.json').read_text(encoding='utf-8'))['reference']
assert len(trials)==12 and all(t['sha256_base64']==ref and int(t['failed_tasks'])==0 and int(t['tasks'])==285 for t in trials)
times=[[float(t['seconds']) for t in trials if int(t['nodes'])==n and int(t['trial'])] for n in (1,2,4)]
for n,v in zip((1,2,4),times):
    assert len(v)==3
    print(n,median(v),median(times[0])/median(v),median(times[0])/median(v)/n)


import base64,hashlib
p=Path('results/cluster/reference.tsv').read_bytes()
assert base64.b64encode(hashlib.sha256(p).digest()).decode()==ref
summary=json.loads(Path('results/cluster/summary.json').read_text(encoding='utf8'))
for key_name,fn in [('jar','build/spark-bike.jar'),('files','build/SHA256SUMS')]:
    assert hashlib.sha256(Path(fn).read_bytes()).hexdigest()==summary[key_name]
for s,t in zip(summary['summary'],times):
    assert s['times']==t and s['median']==median(t)
    assert math.isclose(s['speedup'],median(times[0])/median(t))
for trial in trials:
    tasks=dict(pair.split(':') for pair in trial['host_tasks'].split(','))
    assert len(tasks)==int(trial['nodes']) and sum(map(int,tasks.values()))==285
assert len(alias)==72 and len(rows('stations'))-len(alias)==2224
for m,expect in [('prev',(1669,708,961)),('avg4',(1795,457,1338))]:
    assert tuple(sum(v[i] for v in daily[m].values()) for i in range(3))==expect
assert sum(v[2]>0 for v in daily['avg4'].values())==21
from dispatch import load,neighbors,score,dispatch
_,pts,pred,observed=load()
nearby,checks=neighbors(pts)
assert checks==89661 and sum(map(len,nearby.values()))==34782*2
for r in rows('sensitivity'):
    m=r['method']
    impact=0
    for t in daily[m]:
        plan,_=dispatch(pred[t,m],nearby,int(r['budget']))
        result=score(observed[t],[])-score(observed[t],plan)
        if t=='2025-09-01' and m=='avg4' and r['budget']=='50':assert result==-2
        if r['budget']=='100':assert daily[m][t][2]==result
        impact+=result
    assert impact==int(r['reduction'])
print('PASS: report totals, 10 budget scenarios, 12 cluster trials, JAR and reference digests')
