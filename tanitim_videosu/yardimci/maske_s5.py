"""Okuma sahnesinin yakın planında robotun (ray, kamera kutusu, kablo) maskesi: temiz duvardan fark."""
import cv2,numpy as np,glob,os,sys
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(2)
def temiz():
    def med(L): return np.median(np.stack([cv2.imread(p) for p in L]),0).astype(np.float32)
    A,B=sorted(glob.glob('klip/k2a/*.jpg')),sorted(glob.glob('klip/k2b/*.jpg')); K3=med(sorted(glob.glob('klip/k3/*.jpg'))[25::14])
    G=[med(sorted(glob.glob('klip/k1/*.jpg'))[::18]),med(A[20:60:6]),med(A[90:130:6]),med(B[10:50:6]),med(B[80:120:6]),K3]
    ref=lambda q:q[600:700,1100:1500].mean((0,1)); G=[q*(ref(K3)/ref(q)) for q in G]; P=np.median(np.stack(G),0).astype(np.float32)
    P[505:705,690:860]=np.median(np.stack(G[:4]),0)[505:705,690:860]
    P[:512,520:860]=G[-1][:512,520:860]                                    # direk aşağıdayken bu bölge tümüyle görünür
    x0,x1=545,680; sat=G[-1][478:508,x0:x1].mean(0); sl,sr=sat[:10].mean(0),sat[-10:].mean(0); B2=cv2.GaussianBlur(P,(0,0),2.0)
    for y in range(512,900):
        l=B2[y,x0-14:x0].mean(0); r=B2[y,x1:x1+14].mean(0); w=np.linspace(0,1,x1-x0)[:,None]; P[y,x0:x1]=sat*((1-w)*(l/sl)+w*(r/sr))
    return P
P=temiz(); cv2.imwrite('veri/duvar_temiz.png',P.astype(np.uint8)); PB=cv2.GaussianBlur(P,(0,0),1.2)
import json
DZ=json.load(open('veri/direk_z.json')); DT=DZ['t']; DD=DZ['z']
def yc(p):
    d,i=p.split('/')[-2],int(os.path.basename(p)[:-4])-1; t={'k1':35.5+i/30,'k2a':40+i/5,'k2b':72+i/5,'k3':101.5+i/30}[d]; z=np.interp(t,DT,DD); return 262+(3.13-z)/(3.13-2.58)*350
def isle(p,cik):
    g=cv2.imread(p).astype(np.float32); f=cv2.GaussianBlur(g,(0,0),1.0); o=(PB[600:700,1100:1500].mean((0,1))+1)/(f[600:700,1100:1500].mean((0,1))+1); f=f*o
    d=np.abs(f-PB); D=d.max(2); m=(D>12).astype(np.uint8); ya=int(yc(p))+72      # kolun altında yalnız ince şeyler (kablo) kalsın, gölge lekesi gitsin
    if ya<890:
        Z=m[ya:,690:860]; kal=cv2.morphologyEx(Z,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9))); kal=cv2.dilate(kal,np.ones((7,7),np.uint8)); Z[(kal>0)&(D[ya:,690:860]<34)]=0; m[:, 858:]=0; m[:, :500]=0
    y0=max(640,ya)
    if y0<728: m[y0:728,540:584]=0; m[y0:728,607:631]=0; m[y0:728,655:690]=0
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    n,l,s,_=cv2.connectedComponentsWithStats(m); k=np.zeros_like(m)
    for i in range(1,n):
        if s[i,4]>160: k[l==i]=255
    k=cv2.GaussianBlur(k,(0,0),1.1); cv2.imwrite(cik,k,[cv2.IMWRITE_PNG_COMPRESSION,4])
IS=[]
for d in ('k1','k2a','k2b','k3'):
    os.makedirs(f'klip/{d}m',exist_ok=True)
    for p in sorted(glob.glob(f'klip/{d}/*.jpg')): IS.append((p,f'klip/{d}m/'+os.path.basename(p)[:-4]+'.png'))
with ThreadPoolExecutor(5) as ex: list(ex.map(lambda a: isle(*a),IS))
S=[]
for d,i in (('k1',30),('k2a',110),('k2b',60),('k3',60)):
    g=cv2.imread(f'klip/{d}/{i:04d}.jpg').astype(np.float32); m=cv2.imread(f'klip/{d}m/{i:04d}.png',0)[...,None]/255.; S.append((g*m+np.array((90,40,20))*(1-m)).astype(np.uint8)[:,450:1000])
cv2.imwrite('kare/mask5.jpg',np.hstack(S)); print(len(IS))
