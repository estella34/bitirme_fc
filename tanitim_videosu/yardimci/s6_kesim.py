import cv2, sys, numpy as np
T="/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; sys.path.insert(0,T+"calisma"); from cam_kareler import *
W,H=1152,864; A=T+"klip/s6d/"; B=T+"klip/s6dm/"
bos=np.median(np.stack([kare(i)[::-1,::-1] for i in range(an(45.2),an(49.0),3)]),0).astype(np.float32)
np.save(T+"calisma/s6_bos.npy",bos)
def temiz(i, thr=20):
    g=cv2.imread(A+f"{i:05d}.jpg").astype(np.float32); m=cv2.resize(cv2.imread(B+f"{i:05d}.png",0),(W,H)).astype(np.float32)/255
    d=m<.02; k=np.array([np.median(bos[...,c][d])/max(1,np.median(g[...,c][d])) for c in range(3)],np.float32)
    # yerel aydınlık farkı: maskenin dışındaki oranı içeriye yay
    dis=(cv2.dilate(m,np.ones((9,9)))<.02).astype(np.float32); o=(bos.mean(2)+4)/(g.mean(2)+4); o=np.clip(o,.4,2.5)
    pay=cv2.GaussianBlur(o*dis,(0,0),60); pd=cv2.GaussianBlur(dis,(0,0),60); yer=np.where(pd>.02,pay/np.maximum(pd,1e-3),k.mean())
    D=np.abs(cv2.GaussianBlur(g*yer[...,None],(0,0),1.6)-cv2.GaussianBlur(bos,(0,0),1.6)).max(2)
    return g,m,D,yer
if __name__=="__main__":
    S=[]
    for t in (68.50,68.75,69.0,69.05,69.12,69.2):
        i=int(np.searchsorted(TT,t)); g,m,D,y=temiz(i); print(t,i,'dışta fark',np.percentile(D[m<.02],[50,90,97]).round(1),'içte',np.percentile(D[m>.9],[3,10,50]).round(1))
        S.append(np.hstack([g.astype(np.uint8),cv2.cvtColor((np.clip(D*4,0,255)).astype(np.uint8),cv2.COLOR_GRAY2BGR)]))
    cv2.imwrite(T+"kare/s6_kesim.jpg",cv2.resize(np.vstack([np.hstack(S[j:j+2]) for j in range(0,6,2)]),None,fx=.45,fy=.45,interpolation=cv2.INTER_AREA))
