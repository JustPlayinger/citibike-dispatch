import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit_report import *
from PIL import Image, ImageFont, ImageDraw
from functools import lru_cache
S=3
out=Path('build/report')
out.mkdir(parents=True,exist_ok=True)
navy='#194C70';teal='#00796F';orange='#AE461F';grey='#425769';grid='#CCD8DE';black='#162C3F'
@lru_cache(None)
def font(sz,bold):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',sz*S)
def init(h):
    global im,d
    im=Image.new('RGB',(S*1000,S*h),'white')
    d=ImageDraw.Draw(im)
def label(x,y,t,sz=21,c=black,anchor='mm',b=False):
    d.text((round(x*S),round(y*S)),str(t),font=font(sz,b),fill=c,anchor=anchor)
def line(x,y,u,v,c=grid,w=1.4):
    d.line((x*S,y*S,u*S,v*S),c,round(w*S))
def dot(x,y,c,r=5):
    d.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=c)
def rect(x,y,r,b,c):
    d.rectangle([x*S,y*S,r*S,b*S],c)
def save(name):im.save(out/(name+'.png'),dpi=(450,450))
init(357)
def X(h):return 94+h*37.9
def Y(n):return 307-n*.014
rect(X(7),45,X(9),307,'#E4F4F1')
label(5,15,'日均借车量（次）',21,grey,'lm')
for v in (0,4500,9000,13500,18000):
    y=Y(v);line(94,y,970,y)
    label(80,y,f'{v:,}',19,grey,'rm')
for x,c,t in [(510,navy,'周一至周五（66 天）'),(785,teal,'周末（26 天）')]:
    line(x,16,x+35,16,c,4);dot(x+17,16,c);label(x+46,16,t,20,c,'lm',True)
for h in [*range(0,23,2),23]:label(X(h),332,f'{h:02}',19,grey)
for vals,c in zip(series,(navy,teal)):
    for h in range(23):line(X(h),Y(vals[h]),X(h+1),Y(vals[h+1]),c,4)
    for h,v in enumerate(vals):dot(X(h),Y(v),c,4.5)
label(X(8),Y(series[0][8])-21,'12,271',22,navy,b=True)
label(X(8),Y(series[1][8])+28,'4,110',21,teal,b=True)
save('time')
init(314)
label(5,18,'压力减少量（辆）',21,grey,'lm')
label(985,18,'每日预算 100 辆，正值表示改善',20,grey,'rm')
for v in (-25,0,25,50,75,100):
    y=213-1.52*v
    line(62,y,993,y,grey if v==0 else grid,2 if v==0 else 1)
    label(51,y,v,19,grey,'rm')
for i,(t,p) in enumerate(sorted(daily['avg4'].items())):
    x=84+42*i;v=p[2];y=213-v*1.52;c=orange if v<0 else navy if v==92 else teal
    rect(x-13,min(y,213),x+13,max(213,y),c)
    label(x,y-16 if v>0 else y+14,v,19,c,b=True)
    label(x,293,t[-2:],19,grey)
save('days')
init(333)
label(0,16,'相对调入站的位置（米）',20,grey,'lm')
dot(640,16,teal,7);label(660,16,'调出站',20,teal,'lm')
dot(785,16,navy,9);label(806,16,'调入站',20,navy,'lm')
label(980,16,'北 ↑',20,grey,'rm')
st={r['station']:(float(r['lat']),float(r['lon'])) for r in rows('stations')}
for idx,(target,name) in enumerate([('6756.01','W 43 St & 10 Ave'),('5584.04','E 6 St & Ave B')]):
    routes=[r for r in rows('routes') if r['dt']=='2025-09-17' and r['method']=='avg4' and r['dest']==target]
    x=223+idx*505;y=143 if idx==0 else 158
    label(250+idx*505,310,name+'   调入 '+str(sum(int(r['bikes']) for r in routes))+' 辆',22,navy,b=True)
    scale=.152
    a,b=st[target]
    line(x-135,y,x+135,y);line(x,y-90,x,y+90)
    shifts=[(33,6),(-25,-15),(21,-6),(16,13),(12,-15),(0,17),(-28,12)] if not idx else [(-15,17),(21,0),(-4,-18)]
    for j,r in enumerate(routes):
        lat,lon=st[r['source']]
        u=x+(lon-b)*111195*math.cos(math.radians(a))*scale;v=y-(lat-a)*111195*scale
        n=int(r['bikes'])
        line(u,v,x,y,teal,1.5+n*.16)
        dot(u,v,teal,5)
        dx,dy=shifts[j];label(u+dx,v+dy,n,19,teal,b=True)
    dot(x,y,navy,10)
    u=376+idx*505
    line(u,224,u+76,224,grey,2);line(u,219,u,229,grey,2);line(u+76,219,u+76,229,grey,2)
    label(u+38,205,'500 m',18,grey)
line(500,50,500,325)
save('routes')
init(225)
label(4,16,'计算耗时（秒）',21,grey,'lm')
label(985,16,'色条为实测中位数，竖线为理想线性耗时',20,grey,'rm')
for v in (0,20,40,60,80):
    x=126+v*10.4;line(x,37,x,192);label(x,209,v,19,grey)
for i,n in enumerate((1,2,4)):
    y=62+53*i;med=median(times[i]);end=126+med*10.4;ideal=126+median(times[0])/n*10.4
    label(5,y,str(n)+' 节点',22,grey,'lm',True)
    rect(126,y-15,end,y+15,navy if i==0 else teal)
    line(ideal,y-21,ideal,y+21,orange,4)
    label(end+10,y,f'{med:.2f}',22,black,'lm',True)
save('perf')


