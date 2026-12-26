import cv2,numpy as np
cap=cv2.VideoCapture('proxy/dis_720p30.mp4'); a=310; cap.set(cv2.CAP_PROP_POS_MSEC,a*1000)
i=a*30; T=None; out=[]
# şablon: robotun orta kısmı (vinç + üst kat); her karede güncellenir
pos=None
while i<346*30:
    ok,f=cap.read()
    if not ok: break
    g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    if T is None:
        # 310 sn: robot sağda (x~1090..1270)
        x,y,w,h=1100,345,150,110
        T=g[y:y+h,x:x+w].copy(); pos=(x,y)
    if i%3==0:
        x,y=pos; h,w=T.shape
        x0,y0=max(0,x-40),max(0,y-25); R=g[y0:y+h+25,x0:x+w+40]
        r=cv2.matchTemplate(R,T,cv2.TM_CCOEFF_NORMED); _,s,_,m=cv2.minMaxLoc(r)
        if s>0.72:
            pos=(x0+m[0],y0+m[1])
            if s>0.8 and i%15==0: T=g[pos[1]:pos[1]+h,pos[0]:pos[0]+w].copy()
        out.append((i/30,pos[0],pos[1],s))
    i+=1
o=np.array(out); np.save('calisma/robot_x.npy',o)
for t in range(310,346):
    b=o[(o[:,0]>=t)&(o[:,0]<t+1)]
    print(t, 'x=%.1f y=%.1f s=%.2f'%(b[:,1].mean(),b[:,2].mean(),b[:,3].mean()), ' '.join('%d'%v for v in b[::2,1]))
