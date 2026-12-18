"""Bundle only aggregates into a portable, network-free HTML dashboard."""
from dispatch import *

def main():
    stations,points,preds,actual=load()
    nearby,_=neighbors(points)
    ids=sorted(stations)
    idx={k:i for i,k in enumerate(ids)}
    dates=sorted(set(k[0] for k in preds))
    days=sorted(actual)
    data={name:json.loads((OUT/(name+'.json')).read_text()) for name in ('nyc','quality','spatial','local')}
    cluster=OUT/'cluster/summary.json'
    if cluster.is_file():
        data['cluster']=json.loads(cluster.read_text())
    data['combiner']=[]
    if (OUT/'combiner.csv').exists():
        samples=list(read('combiner'))
        for flag in ('false','true'):
            trials=[r for r in samples if int(r['trial']) and r['enabled']==flag]
            data['combiner'].append([flag,int(trials[0]['input']),int(trials[0]['shuffle']),median(float(r['seconds']) for r in trials)])
    data['stations']=[[s,stations[s]['label'] or s,*(points[s] or [None,None])] for s in ids]
    data['dates']=dates
    data['days']=days
    data['net']=[[actual[d][s] for s in ids] for d in days]
    data['traffic']=[[r['dt'],int(r['hr']),int(r['departures']),int(r['arrivals'])] for r in read('traffic')]
    data['scenarios']={}
    for (day,method),p in preds.items():
        plan,_=dispatch(p,nearby,500)
        data['scenarios'][day+method]={'pred':[p[s] for s in ids],
            'routes':[[idx[a],idx[b],n,d] for a,b,n,d in plan]}
    text=json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    html=Path('src/dashboard.html').read_text(encoding='utf-8').replace('/*DATA*/null',text)
    (OUT/'index.html').write_text(html,encoding='utf-8')
if __name__=='__main__':main()
