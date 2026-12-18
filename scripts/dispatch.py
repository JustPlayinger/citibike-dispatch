"""Prediction-only planning, followed by evaluation against withheld outcomes."""
from collections import defaultdict
from math import sin, cos, radians, floor, sqrt, asin
from time import perf_counter
from statistics import median
import csv, json, re
from pathlib import Path

OUT=Path("results")
R=6371008.8

def read(name):
    with (OUT/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def distance(a,b):
    y1,x1=a
    y2,x2=b
    h=sin(radians(y2-y1)/2)**2+cos(radians(y1))*cos(radians(y2))*sin(radians(x2-x1)/2)**2
    return 2*R*asin(sqrt(min(1,h)))

def cell(point,radius):
    # Orthogonal projection of 3D Earth coords onto the local east/north plane.
    # Projected separation <= chord <= arc. The 8 adjacent cells therefore suffice.
    y,x=map(radians,point)
    a,b=radians(40.75),radians(-74)
    return (floor(R*cos(y)*sin(x-b)/radius),
            floor(R*(cos(a)*sin(y)-sin(a)*cos(y)*cos(x-b))/radius))

def neighbors(points,radius=1000,grid=True):
    cells=defaultdict(list)
    result={k:[] for k in points}
    checks=0
    for i,pt in sorted(points.items()):
        if not pt: continue
        x,y=cell(pt,radius) if grid else (0,0)
        for u in range(x-1,x+2):
            for v in range(y-1,y+2):
                for j in cells.get((u,v),()):
                    d=distance(pt,points[j])
                    checks+=1
                    if d<=radius:
                        result[i].append((d,j))
                        result[j].append((d,i))
        cells[x,y].append(i)
    for candidates in result.values(): candidates.sort()
    return result,checks

def dispatch(prediction, nearby, budget):
    if budget<0 or int(budget)!=budget: raise ValueError("invalid budget")
    supply={k:int(-v) for k,v in prediction.items() if v<=-1}
    routes=[]
    unmet=[]
    for dest,value in sorted(prediction.items(),key=lambda p:(-p[1],p[0])):
        if value<1: break
        need=int(value)
        for d,src in nearby[dest]:
            if not need or not budget: break
            n=min(need,budget,supply.get(src,0))
            if n:
                supply[src]-=n
                budget-=n
                need-=n
                routes.append((src,dest,n,round(d,1)))
        if need:
            reason="预算已用完" if not budget else ("无邻近站" if not nearby[dest] else "附近供给不足")
            unmet.append((dest,need,reason))
    return routes,unmet

def score(actual,routes):
    balance=defaultdict(int)
    for src,dst,n,_ in routes:
        balance[src]-=n
        balance[dst]+=n
    assert set(balance)<=set(actual) and sum(balance.values())==0
    return sum(max(0,net-balance[s]) for s,net in actual.items())

def write(name,fields,values):
    with (OUT/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(values)

def catalog():
    stations={r['station']:r for r in read('stations')}
    points={s:(float(r['lat']),float(r['lon'])) if r['lat'] and r['lon'] else None for s,r in stations.items()}
    aliases={}
    audit=[]
    for key,r in stations.items():
        if re.fullmatch(r'[0-9]+[.][0-9]',key): target=key+'0'
        elif key.endswith('_'): target=key[:-1]
        else: continue
        if target not in stations or not points[key] or not points[target]: continue
        if r['label'].strip().casefold()!=stations[target]['label'].strip().casefold(): continue
        dist=distance(points[key],points[target])
        if dist<=(40 if key.endswith('_') else 1):
            aliases[key]=target
            audit.append((key,target,r['label'],round(dist,2)))
    return stations,points,aliases,audit

def load():
    raw,points,aliases,_=catalog()
    stations={k:v for k,v in raw.items() if k not in aliases}
    points={k:points[k] for k in stations}
    preds=defaultdict(lambda:defaultdict(float))
    actual=defaultdict(lambda:defaultdict(int))
    # Both forecast models are linear. Merge proven historical aliases before rounding.
    for r in read('forecast_mr' if (OUT/'forecast_mr.csv').exists() else 'forecast'):
        s=aliases.get(r['station'],r['station'])
        for strategy in ['avg4','prev']: preds[r['dt'],strategy][s]+=float(r[strategy])
    for r in read('peak'):
        s=aliases.get(r['station'],r['station'])
        actual[r['dt']][s]+=int(r['dep'])-int(r['arr'])
    return stations,points,preds,actual

def main():
    stations,points,preds,actual=load()
    write('aliases','raw_id station label meters',catalog()[3])
    benchmark={'stations':len(stations)}
    for mode in (True,False):
        times=[]
        for i in range(4):
            t=perf_counter()
            graph,checks=neighbors(points,grid=mode)
            elapsed=perf_counter()-t
            if i: times.append(round(elapsed,6))
        if mode: nearby=graph
        elif graph!=nearby: raise ValueError('Grid and exhaustive candidates differ')
        benchmark['grid' if mode else 'all']={'checks':checks,'seconds':times,'median':median(times)}
    benchmark['pairs']=sum(map(len,nearby.values()))//2
    (OUT/'spatial.json').write_text(json.dumps(benchmark,indent=2))
    print(benchmark)
    rows=[]; routes=[]; unmet=[]
    days=sorted(set(k[0] for k in preds))
    assert len(days)==22
    for day in days:
        for method in ('none','prev','avg4'):
            pred=preds.get((day,method),dict.fromkeys(stations,0))
            assert pred.keys()==stations.keys()
            plan,missing=dispatch(pred,nearby,100)
            real=actual[day]
            assert real.keys()==pred.keys()
            mae=sum(abs(pred[s]-v) for s,v in real.items())/len(real) if method!='none' else ''
            base=score(real,[])
            residual=score(real,plan)
            moved=sum(t[2] for t in plan)
            assert moved<=100 and abs(base-residual)<=moved
            rows.append([day,method,base,residual,base-residual,moved,mae])
            routes.extend([[day,method,*r] for r in plan])
            unmet.extend([[day,method,*r] for r in missing])
    write('backtest','dt method base residual improvement moved mae',rows)
    write('routes','dt method source dest bikes meters',routes)
    write('unmet','dt method station bikes reason',unmet)
    for method in ('prev','avg4'):
        subset=[r for r in rows if r[1]==method]
        print(method,'pressure',sum(r[2] for r in subset),'saved',sum(r[4] for r in subset),
              'mae',sum(r[6] for r in subset)/len(days),'min/max',min(subset,key=lambda r:r[4]),max(subset,key=lambda r:r[4]))
if __name__=='__main__': main()

