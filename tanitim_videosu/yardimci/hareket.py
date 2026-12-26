import cv2,numpy as np,sys
a,b=float(sys.argv[1]),float(sys.argv[2])
cap=cv2.VideoCapture('proxy/dis_720p30.mp4'); cap.set(cv2.CAP_PROP_POS_MSEC,a*1000)
prev=None; i=int(a*30); out=[]
while i<b*30:
    ok=cap.grab()
    if not ok: break
    if i%6==0:
        f=cap.retrieve()[1]
        g=cv2.GaussianBlur(cv2.cvtColor(cv2.resize(f,(640,360),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY),(5,5),0)
        if prev is not None:
            (dx,dy),r=cv2.phaseCorrelate(np.float32(prev),np.float32(g))
            w=cv2.warpAffine(g,np.float32([[1,0,-dx],[0,1,-dy]]),(640,360)) if abs(dx)+abs(dy)>0.05 else g
            m=cv2.absdiff(w,prev)[8:-8,8:-8]>14
            ys,xs=np.nonzero(m)
            out.append((i/30,dx,dy,m.mean()*100,(np.median(xs) if len(xs)>30 else -1),(np.median(ys) if len(ys)>30 else -1)))
        prev=g
    i+=1
np.save(f'calisma/hareket_{int(a)}.npy',np.array(out))
