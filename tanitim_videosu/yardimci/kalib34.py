import sys; sys.path.insert(0,'calisma')
import numpy as np,json
from scipy.optimize import least_squares
from oda import Rk
W,H=3840,2160; F=3165.; PIT,ROL=np.radians(4.70),np.radians(-0.99); YAWODA=np.radians(-131.91)
k137=json.load(open('calisma/k137.json')); q=k137['q']
sc=lambda x,y,z:(q['mx']-x/1000,q['ry']-y/1000,q['rz']+z/1000)
def proj(X,R,t,f=F):
    Y=(R@np.array(X,float).T).T+t; return np.stack([f*Y[:,0]/Y[:,2]+W/2,f*Y[:,1]/Y[:,2]+H/2],1)
L=q['L']*1000
def fit(obs,y0s=np.arange(-180,180,20)):
    X=[o[1] for o in obs]; p=np.array([o[0] for o in obs],float); w=np.array([o[2] for o in obs],float)
    def r(v): return ((proj(X,Rk(PIT,ROL,v[0]),v[1:4])-p)*w).ravel()
    b=None
    for y in np.radians(y0s):
        s=least_squares(r,[y,0,.5,5],loss='soft_l1',f_scale=3)
        if b is None or s.cost<b.cost: b=s
    return b,(proj(X,Rk(PIT,ROL,b.x[0]),b.x[1:4])-p)
o34=[((1919,2008),sc(-100,-125,0),(1,1)),((2018.5,2027.5),sc(100,-125,0),(1,1)),((2075,2002),sc(100,-17.5,0),(.7,.7)),
 ((1987,1950),sc(-82.5,0,60),(1,0)),((2076,1950),sc(82.5,0,60),(1,0)),((1975,1160),sc(-82.5,0,L-10),(1,1)),((2062,1158),sc(82.5,0,L-10),(1,1))]
b,r=fit(o34); print('34: cost',b.cost.round(1),'yaw',np.degrees(b.x[0]).round(1),r.round(1).tolist())
R=Rk(PIT,ROL,b.x[0]); t=b.x[1:4]; C=-R.T@t; print('kamera (robot ekseninde)',C.round(2))
def tepe(px,xs,R,t,y=0):
    zs=np.linspace(1200,3500,4601); pp=proj([sc(xs,y,z) for z in zs],R,t); i=np.argmin(abs(pp[:,1]-px[1])); return round(q['rz']+zs[i]/1000,3),pp[i].round(0)
print('20lik tepe t=34',tepe((1992,300),-50,R,t),tepe((2040,280),50,R,t)); print('kamera kutusu orta ~',tepe((2140,320),0,R,t))
# robotun yatay düzlemde ilerlemesi: aynı yön, x boyunca kayma (t=20)
Rw=R; s=np.linspace(-1.5,1.5,3001)
for d in (0.3,0.35,0.4,0.45,0.5,.55,.6): 
    tt=t+R@np.array([-d,0,0]); print('geri',d,proj([sc(-82.5,0,L-10),sc(82.5,0,L-10)],R,tt).round(0).tolist(),'20lik tepe',tepe((2245,190),-50,R,tt),tepe((2300,175),50,R,tt))
json.dump(dict(f=F,R=R.tolist(),t=t.tolist(),yaw=float(b.x[0]),yaw_oda=float(YAWODA)),open('calisma/k34.json','w'))
