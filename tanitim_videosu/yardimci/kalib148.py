"""2:28 çekiminin (ilerleme) kamerası: robotun bilinen ölçüleri ve iki etiketin yeri ile konum çözülür (2304x1296 kare)."""
import json,numpy as np,cv2
from scipy.optimize import least_squares
k=json.load(open('calisma/k137.json')); q=k['q']; g=json.load(open('calisma/geo137.json')); F=3165*2304/3840
sc=lambda x,y,z:(q['mx']-x/1000,q['ry']-y/1000,q['rz']+z/1000)
O=[('pl_TL',(1026.8,1227.5),(q['px'],-q['pw'],q['pz']+q['ph']),1.5),('pl_TR',(1156.3,1270),(q['px'],q['pw'],q['pz']+q['ph']),1.5),('pl_BL',(1026.8,1259.5),(q['px'],-q['pw'],q['pz']-q['ph']),1),
('tek_ark',(1330.8,1259.5),(-q['wb'],q['hy'],.09),2),('tek_on',(1220.8,1295.5),(q['wb'],q['hy'],.09),1.5),('OL_a',(1226.3,1215),(q['d1'],q['yl'],q['zb']),1),('OL_u',(1226.3,1088.8),(q['d1'],q['yl'],q['zt']),1),
('AL_a',(1270.8,1200),(q['d2'],q['yl'],q['zb']),1),('AL_u',(1270.8,1078.8),(q['d2'],q['yl'],q['zt']),1),('OR_a',(1131.3,1185),(q['d1'],q['yr'],q['zb']),1),
('tb_o_dis',(1217.5,1049.5),sc(-100,-125,0),1),('tb_a_dis',(1277,1033.8),sc(100,-125,0),1),('tb_o_ic',(1174.3,1040.8),sc(-100,-17.5,0),1),
('ray_o_u',(1158,457.3),sc(-82.5,0,q['L']*1000),1.5),('ray_a_u',(1221.7,456.7),sc(82.5,0,q['L']*1000),1.5),('KL4',(1305.7,156.7),None,3),('KL3',(805,103),None,3)]
P=np.array([o[1] for o in O]); w=np.array([o[3] for o in O])[:,None]
def nok(dx,dy,a): c,s_=np.cos(a),np.sin(a); return np.array([(o[2][0]*c-o[2][1]*s_+dx,o[2][0]*s_+o[2][1]*c+dy,o[2][2]) if o[2] else (g['KL2'] if o[0]=='KL4' else g['KL3']) for o in O],float)
def pr(v): R,_=cv2.Rodrigues(v[:3]); Y=nok(v[6],v[8],v[9])@R.T+v[3:6]; f=F*(1+v[7]); return np.c_[f*Y[:,0]/Y[:,2]+1152,f*Y[:,1]/Y[:,2]+648]
res=lambda v:np.r_[((pr(v)-P)*w).ravel(),v[7]/.004,v[6]/.6,v[8]/.1,v[9]/.15]
v0=np.r_[cv2.Rodrigues(np.array(k['R']))[0].ravel(),k['t'],.4,0,0,0]
s=least_squares(res,v0,loss='soft_l1',f_scale=3,max_nfev=4000); v=s.x; e=pr(v)-P; R=cv2.Rodrigues(v[:3])[0]; C=-R.T@v[3:6]
print('maliyet',round(s.cost,1),'kamera',C.round(3),'137 kamerası',np.round(k['C'],3),'robot x,y,açı',round(v[6],3),round(v[8],3),round(np.degrees(v[9]),2),'odak',round(F*(1+v[7]),1))
for o,x in zip(O,e): print(f'{o[0]:9s}',x.round(1))
json.dump(dict(R=R.tolist(),t=v[3:6].tolist(),f=F*(1+v[7]),x=v[6],y=v[8],a=v[9]),open('calisma/k148.json','w'))
