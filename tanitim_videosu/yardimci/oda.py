import cv2,numpy as np,json
from scipy.optimize import least_squares
W,H=3840,2160
def cizgiler(im,mn=240):
    g=cv2.cvtColor(cv2.resize(im,(1920,1080),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
    L=np.asarray(cv2.createLineSegmentDetector(2).detect(g)[0]).reshape(-1,4)*2
    d=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1]); return L[d>mn]
def ray(p,f): return np.stack([(p[...,0]-W/2)/f,(p[...,1]-H/2)/f,np.ones(p.shape[:-1])],-1)
def Rk(pitch,roll,yaw):
    # dünya: X=1. duvar yönü, Y=2. yön, Z=yukarı; kamera: x sağ, y aşağı, z ileri
    cy,sy=np.cos(yaw),np.sin(yaw)
    ileri=np.array([cy*np.cos(pitch),sy*np.cos(pitch),np.sin(pitch)]); sag=np.array([sy,-cy,0.]); asagi=np.cross(ileri,sag)
    R=np.stack([sag,asagi,ileri]); c,s=np.cos(roll),np.sin(roll)
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])@R
def coz(D,f0=3183,fs=60):
    # D: {'z':[[x1,y1,x2,y2]..],'x':[...],'y':[...]}
    ek=dict(x=np.array([1.,0,0]),y=np.array([0,1.,0]),z=np.array([0,0,1.]))
    def res(v):
        f=v[0]*1000; R=Rk(*v[1:4]); out=[(f-f0)/fs]
        for k,L in D.items():
            for a in np.atleast_2d(np.array(L,float)):
                d=R@ek[k]; m=np.array([(a[0]+a[2])/2,(a[1]+a[3])/2])
                # orta noktadan yönün izdüşümü: m*d_z - K d → çizgi yönü
                u=np.array([f*d[0]-(m[0]-W/2)*d[2], f*d[1]-(m[1]-H/2)*d[2]]); u/=np.linalg.norm(u)+1e-9
                w=np.array([a[2]-a[0],a[3]-a[1]]); l=np.linalg.norm(w)
                out.append((w[0]*u[1]-w[1]*u[0])*0.5)   # uçta piksel sapması
        return np.array(out)
    best=None
    for yaw in np.radians(np.arange(-180,180,30)):
        s=least_squares(res,[f0/1000,0,0,yaw],loss='soft_l1',f_scale=2,max_nfev=500)
        if best is None or s.cost<best.cost: best=s
    return best,res
if __name__=='__main__':
    im=cv2.imread('kare/etiket/tam137.jpg'); L=cizgiler(im)
    a=np.degrees(np.arctan2(L[:,3]-L[:,1],L[:,2]-L[:,0]))%180
    z=L[abs(a-90)<4]
    # direk çizgileri de dikey sayılır ama odadan bağımsız bak
    oda=z[(z[:,0]<1850)|(z[:,0]>2060)]
    D=dict(z=oda,x=[[1434,269,1,94],[1,344,1136,444],[1,220,851,311],[1,1749,602,1670],[1996,341,2431,391]])
    b,r=coz(D); print('137 oda  f %.0f eğim %.2f yatık %.2f yaw %.2f cost %.1f'%(b.x[0]*1000,*np.degrees(b.x[1:4]),b.cost)); print(r(b.x).round(1))
    im=cv2.imread('kare/etiket/tam34.jpg'); L=cizgiler(im); a=np.degrees(np.arctan2(L[:,3]-L[:,1],L[:,2]-L[:,0]))%180; z=L[abs(a-90)<5]; oda=z[(z[:,0]<1760)|(z[:,0]>2100)]
    D=dict(z=oda,x=[[1472,688,1,471],[1,709,636,776],[1961,762,1473,690],[1971,1916,1641,1977]],y=[[1965,765,3840,360]])
    for f0,fs in ((3183,60),(3183,2000)):
        b,r=coz(D,f0,fs); print('34 oda  f %.0f eğim %.2f yatık %.2f yaw %.2f cost %.1f'%(b.x[0]*1000,*np.degrees(b.x[1:4]),b.cost)); print(r(b.x).round(1))
