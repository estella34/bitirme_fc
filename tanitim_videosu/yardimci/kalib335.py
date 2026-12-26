import sys; sys.path.insert(0,'calisma')
import numpy as np,json
from scipy.optimize import least_squares
from oda import Rk
F=3165.; q=json.load(open('calisma/k137.json'))['q']; MX,RY,RZ=-0.018,0.022,0.576
g=lambda x,y:(1780+x/1.5,1260+y/1.5)
sc=lambda x,y,z:(MX-x/1000,RY-y/1000,RZ+z/1000)
O=[('taban on-dis alt',g(825,383),sc(-100,-125,0),1),('taban ark-dis alt',g(1130,308),sc(100,-125,0),1),('taban on-ic alt',g(688,300),sc(-100,-17.5,0),1),
 ('plaka sol ust',g(97,905),(.3222,-.199,.181),1),('plaka sag ust',g(482,1262),(.3222,.199,.181),1),('plaka sol alt',g(99,1038),(.3222,-.199,.101),1),
 ('ark sol gobek',g(1275,1203),(-.172,.250,.090),1),('lidar tepe',g(530,238),(.110,-.045,.607),.4),('on sol gobek',g(768,1352),(.172,.250,.090),.6)]
X=np.array([o[2] for o in O]); p=np.array([o[1] for o in O]); w=np.array([o[3] for o in O])
def proj(X,R,t,f=F): Y=(R@np.asarray(X,float).T).T+t; return np.stack([f*Y[:,0]/Y[:,2]+1920,f*Y[:,1]/Y[:,2]+1080],1)
def r(v): return ((proj(X,Rk(v[1],v[2],v[0]),v[3:6])-p)*w[:,None]).ravel()
if __name__=='__main__':
    b=None
    for y in np.radians(np.arange(-180,180,20)):
        for pt in (-.45,-.2):
            s=least_squares(r,[y,pt,0,0,.3,3.2],loss='soft_l1',f_scale=4)
            if (b is None or s.cost<b.cost) and s.x[5]>0: b=s
    v=b.x; R=Rk(v[1],v[2],v[0]); t=v[3:6]; C=-R.T@t; e=proj(X,R,t)-p
    print('maliyet',b.cost.round(1),'yaw',np.degrees(v[0]).round(1),'eğim',np.degrees(v[1]).round(2),'yatık',np.degrees(v[2]).round(2),'kamera',C.round(3))
    for o,a in zip(O,e): print(o[0],a.round(1),end=' | ')
    json.dump(dict(f=F,R=R.tolist(),t=t.tolist(),C=C.tolist()),open('calisma/k335.json','w'))
