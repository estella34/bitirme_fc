"""Güvenlik sahnesinde robotun ileri ekseni boyunca konumu (m): plakanın düzlemi kare kare aranır."""
import cv2,numpy as np,json,glob
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1); k=json.load(open('calisma/k335.json')); R=np.array(k['R']); t=np.array(k['t']); s=2304/3840; f=k['f']*s; L=sorted(glob.glob('klip/s7/*.jpg')); REF=156   # t=330+ (REF-1)/30 = 335.17
def pr(P): q=P@R.T+t; return np.c_[f*q[:,0]/q[:,2]+1152, f*q[:,1]/q[:,2]+648]
# robotun ön yüzü: plaka düzlemi (x≈.337); geniş yama: plaka + çevresi
XP=.337; Y=(-.22,.22); Z=(.085,.20); W,H=440,115
def hom(sx,yaw=0.0,dy=0.0):
    c,s_=np.cos(yaw),np.sin(yaw); P=np.array([(XP,Y[1],Z[1]),(XP,Y[0],Z[1]),(XP,Y[0],Z[0]),(XP,Y[1],Z[0])]); Q=np.c_[P[:,0]*c-P[:,1]*s_+sx,P[:,0]*s_+P[:,1]*c+dy,P[:,2]]
    return cv2.getPerspectiveTransform(pr(Q).astype(np.float32),np.float32([(0,0),(W,0),(W,H),(0,H)]))
def al(g,*a): return cv2.warpPerspective(g,hom(*a),(W,H),flags=cv2.INTER_AREA)
g0=cv2.imread(L[REF-1],0); T=al(g0,0).astype(np.float32); cv2.imwrite('kare/plaka_ref.jpg',T)
def ncc(a,b): a=a-a.mean(); b=b-b.mean(); return float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()+1e-6))
# hangi yöne görünür: s<0 geride (kameradan uzak), s>0 önde
def ara(i,s0,gen,adim):
    g=cv2.imread(L[i],0); best=(-1,0,0)
    for s_ in np.arange(s0-gen,s0+gen+1e-9,adim):
        try: v=ncc(T,al(g,s_).astype(np.float32))
        except cv2.error: continue
        if v>best[0]: best=(v,s_)
    v,s_=best[:2]
    for ad in (adim/3,adim/9):
        for x in (s_-2*ad,s_-ad,s_+ad,s_+2*ad):
            q=ncc(T,al(g,x).astype(np.float32))
            if q>v: v,s_=q,x
    return s_,v
S={REF-1:(0.,1.)}; p=0.; v=0
for i in range(REF-2,-1,-1):
    r=ara(i,p+v,.05,.01); 
    if r[1]>.55: v=.6*v+.4*(r[0]-p); p=r[0]
    else: p=p+v
    S[i]=(p,r[1])
p=0.; v=0
for i in range(REF,len(L)):
    r=ara(i,p+v,.05,.01)
    if r[1]>.55: v=.6*v+.4*(r[0]-p); p=r[0]
    else: p=p+v
    S[i]=(p,r[1])
A=np.array([S[i] for i in range(len(L))]); json.dump(dict(t0=330.0,fps=30,s=A[:,0].tolist(),skor=A[:,1].tolist()),open('veri/s7_konum.json','w'))
for i in range(0,len(L),10): print(round(330+i/30,2),A[i].round(3).tolist(),end=' | ')
