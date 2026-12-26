import cv2,numpy as np,json,sys
sys.path.insert(0,'/Users/emreercin/Desktop/bitirme/tanitim_videosu/kurgu'); from renk import duzelt; from arka_w import der
w=json.load(open('veri/w5b.json')); r=der(cv2.imread('render/w5b.png')); R=np.zeros((1530+260,2720,3),np.uint8); yer=np.load('veri/s5b_yer.npy'); S=[]
for i in (2,110,250):
    g=duzelt(cv2.imread(f'klip/s5bk/{i:04d}.jpg'),ondalik=True); m=cv2.imread(f'klip/s5bk/{i:04d}.png',0)[...,None]/255.; b=r[-w['oy']:-w['oy']+1186,-w['ox']:-w['ox']+2424].astype(np.float32); o=(g[:1186]*m[:1186]+b*(1-m[:1186])).astype(np.uint8); c=int(yer[i]); S.append(o[30:930,c-330:c+330])
cv2.imwrite('kare/dene5b.jpg',np.hstack(S))
