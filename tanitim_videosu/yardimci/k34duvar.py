# 0:34 karesinde alınların (etiketlerin asılı olduğu düşey yüzeyler) düzlemleri
import json,numpy as np,cv2
k=json.load(open('calisma/k34.json')); R=np.array(k['R']); t=np.array(k['t']); C=-R.T@t; f=k['f']
def ray(u,v): return R.T@np.array([(u-1920)/f,(v-1080)/f,1.])
def zp(u,v,z): d=ray(u,v); return C+(z-C[2])/d[2]*d
g=cv2.cvtColor(cv2.imread('kare/etiket/tam34.jpg'),cv2.COLOR_BGR2GRAY)
def kenar(x,y0,y1):  # sütunda koyu alın → açık tavan geçişi
    s=cv2.GaussianBlur(g[y0:y1,x-12:x+13].astype(np.float32),(0,0),4).mean(1); d=np.gradient(s); return y0+int(np.argmax(d))
sag=[(x,kenar(x,int(np.interp(x,(1980,3840),(700,300))),int(np.interp(x,(1980,3840),(840,430))))) for x in (2350,2700,3000,3300,3600)]
sol=[(x,kenar(x,int(np.interp(x,(0,1960),(420,690))),int(np.interp(x,(0,1960),(540,830))))) for x in (100,500,900,1300,1700)]
print('sağ kenar',sag); print('sol kenar',sol); Hc=2.592
for ad,L in (('sag',sag),('sol',sol)):
    P=np.array([zp(u,v,Hc)[:2] for u,v in L]); c=P.mean(0); _,_,V=np.linalg.svd(P-c); d=V[0]; print(ad,P.round(2).tolist(),'yön',np.degrees(np.arctan2(d[1],d[0])).round(1),'artık',np.abs((P-c)@np.array([-d[1],d[0]])).max().round(3))
    n=np.array([-d[1],d[0]])
    def dz(u,v): r=ray(u,v); s=np.dot(c-C[:2],n)/np.dot(r[:2],n); return C+s*r
    for e,(u,v) in (dict(KL2=(2279,312),KL4=(2283,655)) if ad=='sag' else dict(KL3=(488,495),KL2=(1371,640))).items(): print('  ',e,dz(u,v).round(3))
