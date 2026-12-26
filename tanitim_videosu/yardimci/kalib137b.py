import sys; sys.path.insert(0,'calisma')
import numpy as np,cv2,json
from scipy.optimize import least_squares
from oda import Rk
import kalib137 as k
W,H=3840,2160; F=3165.; PIT,ROL=np.radians(-1.74),np.radians(-1.10)
# v: yaw, tx,ty,tz, yapı
def proj(X,R,t,f=F):
    Y=(R@np.array(X,float).T).T+t; return np.stack([f*Y[:,0]/Y[:,2]+W/2,f*Y[:,1]/Y[:,2]+H/2],1)
def res(v,ay=False):
    R=Rk(PIT,ROL,v[0]); q=dict(zip(k.names,v[4:]))
    p=proj([o[2](q) for o in k.obs],R,v[1:4]); r=p-np.array([o[1] for o in k.obs])
    if ay: return p,r,q
    w=np.array([o[3] for o in k.obs])[:,None]
    return np.concatenate([(r*w/2).ravel(),[(q[n]-k.P[n])/k.S[n] for n in k.names]])
if __name__=='__main__':
    best=None
    for y in np.radians(np.arange(-180,180,20)):
        s=least_squares(res,np.r_[y,0,.8,4.6,[k.P[n] for n in k.names]],loss='soft_l1',f_scale=3,max_nfev=1500)
        if best is None or s.cost<best.cost: best=s
    v=best.x; p,r,q=res(v,True); print('maliyet',best.cost.round(2),'yaw',np.degrees(v[0]).round(2),{n:round(float(a),3) for n,a in q.items()})
    for o,a,b in zip(k.obs,p,r): print(f'{o[0]:9s} {b.round(1)}',end=' | ')
    R=Rk(PIT,ROL,v[0]); C=-R.T@v[1:4]; print('\nkamera',C.round(3),'uzaklık',np.linalg.norm(C[:2]).round(2))
    for px,xs in (((1922,247),-50),((1985,252),50)):
        zs=np.linspace(1500,4500,3001); X=[k.sc(q,xs,0,z) for z in zs]; pp=proj(X,R,v[1:4]); i=np.argmin(abs(pp[:,1]-px[1])); print('20lik tepe z (yerden)',round(X[i][2],3),pp[i].round(0),px)
    json.dump(dict(f=F,R=R.tolist(),t=list(v[1:4]),q={a:float(b) for a,b in q.items()},C=C.tolist()),open('calisma/k137.json','w'))
