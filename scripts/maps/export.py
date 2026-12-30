# Builds the terrain pictures of the extra maps: R corner height, G terrain class (+128 river), B vegetation (class*16 + density).
import json,math
from PIL import Image,ImageDraw
import numpy as np
F={n:json.load(open(n+'.json',encoding='utf8'))['features'] for n in ('ne_10m_land','ne_10m_lakes','ne_10m_lakes_europe','ne_10m_rivers_lake_centerlines','ne_10m_rivers_europe')}
mos=np.zeros((7*256,5*256))
for x in range(5):
    for y in range(7):
        t=np.asarray(Image.open(f't/8_{129+x}_{82+y}.png').convert('RGB')).astype(float); mos[y*256:y*256+256,x*256:x*256+256]=t[...,0]*256+t[...,1]+t[...,2]/256-32768
def blur(a,k):
    for ax in (0,1):
        p=np.pad(a,[(k,k) if i==ax else (0,0) for i in (0,1)],mode='edge'); c=np.cumsum(np.insert(p,0,0,axis=ax),axis=ax); n=a.shape[ax]
        a=(np.take(c,range(2*k+1,n+2*k+1),axis=ax)-np.take(c,range(0,n),axis=ax))/(2*k+1)
    return a
my=lambda b: math.log(math.tan(math.pi/4+math.radians(b)/2))
def noise(h,w,s,seed):
    r=np.random.RandomState(seed); g=r.rand(h//s+3,w//s+3).astype('float32')
    return np.asarray(Image.fromarray(g).resize(((w//s+3)*s,(h//s+3)*s),Image.BICUBIC))[:h,:w]
def make(name,L0,L1,B0,B1,H,smooth):
    K=H/(my(B1)-my(B0)); W=round(math.radians(L1-L0)*K); S=4
    P=lambda lon,lat,s=1:(math.radians(lon-L0)*K*s,(my(B1)-my(lat))*K*s)
    polys=lambda g:[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
    def hit(r):
        xs=[p[0] for p in r]; ys=[p[1] for p in r]; return max(xs)>L0-1 and min(xs)<L1+1 and max(ys)>B0-1 and min(ys)<B1+1
    im=Image.new('L',(W*S,H*S)); d=ImageDraw.Draw(im)
    for f in F['ne_10m_land']:
        for p in polys(f['geometry']):
            if hit(p[0]):
                d.polygon([P(*q[:2],S) for q in p[0]],fill=255)
                for h in p[1:]: d.polygon([P(*q[:2],S) for q in h],fill=0)
    for n in ('ne_10m_lakes','ne_10m_lakes_europe'):
        for f in F[n]:
            for p in polys(f['geometry']):
                if hit(p[0]) and f['properties'].get('name') in ('IJsselmeer','Lauwerszee'): d.polygon([P(*q[:2],S) for q in p[0]],fill=0)
    # The Zuiderzee was open sea: no closing dam.
    d.line([P(5.07,52.945,S),P(5.40,53.08,S)],fill=0,width=int(8*S*H/480))
    land=np.asarray(im.resize((W,H),Image.BOX))>127
    n=2**8*256
    gx=[(L0+i/W*(L1-L0)+180)/360*n-129*256 for i in range(W+1)]; gy=[(1-(my(B1)-j/K)/math.pi)/2*n-82*256 for j in range(H+1)]
    b=blur(blur(mos,smooth),smooth)
    m=b[np.clip(np.round(gy).astype(int),0,1791)][:,np.clip(np.round(gx).astype(int),0,1279)]
    yy,xx=np.mgrid[0:H,0:W]
    lon=L0+(xx+.5)/W*(L1-L0); lat=np.degrees(2*np.arctan(np.exp(my(B1)-(yy+.5)/K))-math.pi/2)
    hm=m[:H,:W]
    # Rivers as chains of side-connected tiles.
    riv=np.zeros((H,W),bool)
    keep={'IJssel','Nederrijn','Lek','Rhine','Waal','Mosel','Ems','Schelde','Maas','Vecht','Ruhr','Sarre','Somme','Aire'}
    for nme in ('ne_10m_rivers_lake_centerlines','ne_10m_rivers_europe'):
        for f in F[nme]:
            g=f['geometry']
            if not g or f['properties'].get('name') not in keep: continue
            for l in ([g['coordinates']] if g['type']=='LineString' else g['coordinates']):
                pr=None
                for q in l:
                    x,y=P(*q[:2])
                    if not(-20<x<W+20 and -20<y<H+20): pr=None; continue
                    if pr:
                        k=max(1,int(4*math.hypot(x-pr[0],y-pr[1])))
                        lx,ly=int(math.floor(pr[0])),int(math.floor(pr[1]))
                        for i in range(1,k+1):
                            cx,cy=int(math.floor(pr[0]+(x-pr[0])*i/k)),int(math.floor(pr[1]+(y-pr[1])*i/k))
                            if cx!=lx and cy!=ly and 0<=ly<H and 0<=cx<W: riv[ly,cx]=True
                            if 0<=cy<H and 0<=cx<W: riv[cy,cx]=True
                            lx,ly=cx,cy
                    pr=(x,y)
    riv&=land
    el=np.zeros((H+1,W+1)); l2=np.pad(land,1); all4=l2[:-1,:-1]&l2[1:,:-1]&l2[:-1,1:]&l2[1:,1:]
    # map edge corners count as land when the tiles beside them are
    all4[0]=all4[1]; all4[-1]=all4[-2]; all4[:,0]=all4[:,1]; all4[:,-1]=all4[:,-2]
    el[all4]=np.clip(4+np.maximum(m,0)*0.17,4,150)[all4]
    a,c,e=noise(H,W,14,1),noise(H,W,5,2),noise(H,W,3,3)
    zone=lambda la,lo,r:np.exp(-(((lat-la)*111)**2+((lon-lo)*69)**2)/(2*r*r))
    sand=zone(52.2,5.8,17)+zone(51.3,5.2,28)*.8+zone(52.85,6.5,20)*.6+zone(51.6,5.1,16)*.6
    wet=zone(52.2,4.7,30)+zone(53.1,5.7,28)+zone(53.2,6.6,25)*.7+zone(51.6,3.9,28)+zone(51.05,2.9,25)
    bog=zone(52.9,6.9,14)+zone(51.4,5.9,10)+zone(51.75,4.8,7)+zone(52.75,6.0,7)
    cls=np.full((H,W),5); mix=(a+c)/2
    cls[wet*0.7+mix>0.85]=6; cls[(sand+mix*.8>1.0)]=4; cls[(hm>250)&(mix>.45)]=6; cls[(hm>120)&(hm<=250)&(mix>.62)]=4; cls[(bog+c*.6>1.0)]=7
    cls[~land]=18
    forest=zone(52.2,5.85,14)*1.1+zone(52.05,5.4,8)*.8+np.clip((hm-230)/250,0,1)*1.1+zone(51.35,5.2,22)*.45+zone(51.2,6.2,10)*.5
    v=forest+(a-.5)*.9+(e-.5)*.7
    dens=np.where(v>.42,np.clip((v-.3)*9,2,8),0).astype(int)
    scatter=(e>.70)&(dens==0); dens[scatter]=1+(c[scatter]*3).astype(int)
    kind=np.where((sand>.45)|((hm>380)&(c>.45)),2,1)
    veg=np.where(dens>0,kind*16+dens,0); veg[~land|riv|(cls==7)&(e<.6)]=0
    o=np.zeros((H+1,W+1,3),'uint8'); o[...,0]=el.round(); o[:H,:W,1]=cls+riv*128; o[:H,:W,2]=veg
    Image.fromarray(o).save(f'../main/assets/maps/{name}.png',optimize=True)
    col={4:(150,160,70),5:(95,150,55),6:(60,135,50),7:(70,110,80),18:(40,70,120)}
    pv=np.zeros((H,W,3),'uint8')
    for k_,c_ in col.items(): pv[cls==k_]=c_
    pv[veg>0]=(pv[veg>0]*(1-.07*(veg[veg>0]&15))[:,None]).astype('uint8'); pv[riv]=(70,130,230)
    pj={'W':W,'H':H,'b':(L0,L1,B0,B1)}; print(name,pj,'max',el.max(),'river',riv.sum(),'trees',(veg>0).mean())
    Image.fromarray(pv).save(f'{name}_pv.png'); return W,H,P,land
if __name__=='__main__':
    make('benelux',2.35,7.25,49.35,53.62,480,2)
    make('nederland',3.25,7.3,50.70,53.62,500,1)
    a,b=Image.open('benelux_pv.png'),Image.open('nederland_pv.png'); s=Image.new('RGB',(a.width+b.width+10,500)); s.paste(a,(0,0)); s.paste(b,(a.width+10,0)); s.resize((s.width*2,1000),0).save('pv.png')
