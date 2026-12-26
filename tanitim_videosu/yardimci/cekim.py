"""Robotun ham çekimini okur: kareler (mjpeg/png16 + csv), durum satırları."""
import csv, json, bisect, numpy as np, cv2
KOK='/Users/emreercin/Desktop/bitirme/var.nosync/video/'
class Akis:
    def __init__(s, cekim, ad, uz='mjpeg'):
        d=f'{KOK}{cekim}/'
        r=list(csv.DictReader(open(f'{d}{ad}.csv')))
        s.t=[float(x['t']) for x in r]; s.k=[(int(x['konum']),int(x['boy'])) for x in r]
        s.f=open(f'{d}{ad}.{uz}','rb')
    def i(s,t): return max(0,bisect.bisect_right(s.t,t)-1)
    def ham(s,i):
        a,b=s.k[i]; s.f.seek(a); return s.f.read(b)
    def kare(s,i): return cv2.imdecode(np.frombuffer(s.ham(i),np.uint8),cv2.IMREAD_UNCHANGED)
    def an(s,t): return s.kare(s.i(t))
def satir(cekim,ad='veri.jsonl'):
    return [json.loads(x) for x in open(f'{KOK}{cekim}/{ad}')]
