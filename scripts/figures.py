"""Build the report figures only from saved experiment results."""
from dispatch import *

def figure(rows):
    series=[[r for r in rows if r['method']==k] for k in ('avg4','prev')]
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 402" width="1080" height="402">',
         '<rect width="1080" height="402" fill="#fff"/>',
         '<g font-family="Microsoft YaHei, sans-serif" font-size="15" fill="#203744">',
         '<text x="36" y="40" font-size="22" font-weight="bold">9 月早高峰 · 每日减少的净流出压力（辆）</text>',
         '<text x="740" y="40" fill="#007b70">■ 四周均值</text><text x="880" y="40" fill="#b96621">■ 上周同日</text>']
    for t in range(-40,101,20):
        y=252-t*1.75
        color='#47636c' if t==0 else '#e5edef'
        out.append(f'<path stroke="{color}" d="M65 {y}H1040"/><text x="55" y="{y+5}" text-anchor="end">{t}</text>')
    for i,row in enumerate(series[0]):
        x=87+i*44
        out.append(f'<text x="{x}" y="348" text-anchor="middle">{row["dt"][-2:]}</text>')
        for j,col in enumerate(('#007b70','#df944e')):
            v=int(series[j][i]['improvement'])
            y=252-max(v,0)*1.75
            out.append(f'<rect x="{x-15+j*16}" y="{y}" width="14" height="{abs(v)*1.75}" rx="2" fill="{col}"/>')
            if i in (0,12) and not j:
                out.append(f'<text x="{x-9}" y="{252-v*1.75+(-6 if v>0 else 17)}" text-anchor="middle" fill="{col}">{v}</text>')
    out.append('<text x="36" y="386" fill="#5c7380">2025 年 9 月的周一至周五　｜　每日最多 100 辆　｜　半径 1 km　｜　负值表示压力增加</text></g></svg>')
    (OUT/'comparison.svg').write_text(''.join(out),encoding='utf-8')

def sensitivity():
    stations,pts,preds,actual=load()
    graph,_=neighbors(pts)
    rows=[]
    for b in (0,50,100,200,500):
        for method in ('prev','avg4'):
            group=[(d,p) for (d,m),p in preds.items() if m==method]
            total=sum(score(actual[d],[]) for d,p in group)
            residual=sum(score(actual[d],dispatch(p,graph,b)[0]) for d,p in group)
            rows.append([b,method,total,residual,total-residual])
    write('sensitivity','budget method base residual reduction',rows)
if __name__=='__main__':
    figure(list(read('backtest')))
    sensitivity()
