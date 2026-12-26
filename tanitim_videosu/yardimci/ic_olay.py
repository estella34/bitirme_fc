import cv2,numpy as np,sys
k=int(sys.argv[1]); cap=cv2.VideoCapture(f'proxy/ic/p{k}.mp4'); i=0; R=[]
while True:
    ok,f=cap.read()
    if not ok: break
    t=k*71+i/10
    b=f[438:449,500:670].reshape(-1,3).astype(int)   # okundu bandı
    yes=((b[:,1]>200)&(b[:,0]<190)&(b[:,2]<150)).mean()
    led=f[327:336,560:720].reshape(-1,3).astype(int); m=led[led.max(1)>150]; c=m.mean(0) if len(m)>20 else np.zeros(3)
    pan=cv2.cvtColor(f[352:436,496:672],cv2.COLOR_BGR2GRAY)
    R.append((t,yes,*c,pan.mean(),pan.std()))
    i+=1
np.save(f'calisma/ic_{k}.npy',np.array(R))
