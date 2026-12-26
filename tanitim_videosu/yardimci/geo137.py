import json,numpy as np
from scipy.optimize import least_squares
k=json.load(open('calisma/k137.json')); R=np.array(k['R']); t=np.array(k['t']); C=-R.T@t; f=k['f']
def ray(u,v): return R.T@np.array([(u-1920)/f,(v-1080)/f,1.])
def zp(u,v,z): d=ray(u,v); return C+(z-C[2])/d[2]*d
a,b=zp(620,1920,0),zp(1860,1720,0); d=(b-a)[:2]; yon=np.degrees(np.arctan2(d[1],d[0])); print('duvar dibi',a.round(3),b.round(3),'yön',yon.round(2))
n=np.array([-d[1],d[0]])/np.hypot(*d); 
def dz(u,v,P,n):  # (P,n) dikey düzlem
    r=ray(u,v); s=np.dot(P[:2]-C[:2],n)/np.dot(r[:2],n); return C+s*r
ust=[dz(u,v,a,n) for u,v in ((1,344),(1136,444),(2100,528))]; print('duvar tepe z',[p.round(3).tolist() for p in ust]); Hc=np.median([p[2] for p in ust])
kn=[zp(u,v,Hc) for u,v in ((1,94),(1434,269),(1996,341),(2431,391))]; print('tavan',Hc.round(3),'alın kenarı',[p.round(3).tolist() for p in kn])
P=kn[1]; 
for ad,(u,v) in dict(KL2=(1845,290),KL3=(995,176)).items(): print(ad,dz(u,v,P,n).round(3))
# etiket boyu: KL-3 karekodu köşeleri ~ (977..1014, 157..194) 4K
q=[dz(u,v,P,n) for u,v in ((976,158),(1013,162),(1013,198),(976,196))]; print('qr kenarları (m)',[round(float(np.linalg.norm(q[i]-q[(i+1)%4])),3) for i in range(4)])
json.dump(dict(yon=float(yon),duvar=a.tolist(),alin=P.tolist(),n=n.tolist(),Hc=float(Hc),KL2=dz(1845,290,P,n).tolist(),KL3=dz(995,176,P,n).tolist()),open('calisma/geo137.json','w'))
