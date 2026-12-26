"""Kabin arayüzü kaydındaki Türkçe yazıları yerinde İngilizceye çevirir (video İngilizce teslim ediliyor).
Koordinatlar 1920x1080 kırpmaya göredir. Sürüş durumu kutusu ("ELLE SÜRÜŞ") ve kumanda kutusu silinir.
kabin.py <girdi klasörü> <çıktı klasörü> <kab4|kab7> [tek kare no]"""
import cv2, numpy as np, glob, os, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
cv2.setNumThreads(1); DIN = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"
BE, YE, KA, AC = (236, 238, 238), (104, 232, 150), (18, 24, 22), (44, 48, 52)
# (kutu x0,y0,x1,y1 | temizleme: "fark" yazı pikselleri, ("dolgu", çokgen, renk) düz renk | yeni yazı, x, y (orta satır), büyük harf boyu, renk, hiza, açı, gölge)
ORTAK = [
    ((428, 15, 527, 38), "fark", ("FRONT CAM", 430.3, 26.9, 13.0, BE, "l", 0, 1)),
    ((944, 11, 1092, 43), "fark", None),
    ((512, 467, 542, 487), "fark", ("SPEED", 515, 476.8, 11.2, (222, 224, 224), "l", 0, 1)),
    ((512, 529, 602, 549), "fark", ("MODE: FINE", 515, 539.6, 11.2, (222, 224, 224), "l", 0, 1)),
    ((1346, 466, 1399, 488), "fark", ("TURN", 1396, 476.8, 11.2, (222, 224, 224), "r", 0, 1)),
    ((1277, 706, 1304, 724), "fark", ("REV", 1290, 714.7, 10.2, (225, 227, 228), "m", 2.5, 0)),
    ((1355, 711, 1384, 729), "fark", ("FWD", 1369, 720.0, 10.2, (225, 227, 228), "m", 2.5, 0)),
    ((1408, 720, 1448, 736), "fark", ("FINE", 1430, 727.6, 10.0, (225, 227, 228), "m", 2.5, 0)),
    ((1496, 724, 1524, 741), "fark", ("FAST", 1510, 732.6, 10.0, (225, 227, 228), "m", 2.5, 0)),
    ((1449, 884, 1500, 899), "fark", ("DEPTH", 1474.7, 892.0, 10.4, AC, "m", 0, 0)),
    ((1535, 868, 1569, 883), "fark", ("MAST", 1552, 876.0, 10.4, AC, "m", 0, 0)),
    ((1507, 883, 1548, 897), "fark", ("UP", 1527.4, 890.6, 10.4, AC, "m", 0, 0)),
    ((1562, 880, 1597, 897), "fark", ("DOWN", 1579.5, 889.6, 10.4, AC, "m", 0, 0))]
# sol ekran sekmeleri (eğik)
q = lambda P: [(360 + x / 3.2, 680 + y / 3.2) for x, y in P]
KAB4 = ORTAK + [
    ((741, 11, 800, 43), "fark", None),
    ((929, 498, 945, 518), "fark", ("R", 937, 508.4, 12, (104, 107, 108), "m", 0, 0)), ((992, 496, 1006, 518), "fark", ("F", 998.5, 508.4, 12, (104, 107, 108), "m", 0, 0)),
    ((512, 495, 565, 523), "fark", ("0.00", 515, 508.9, 19.6, (244, 246, 246), "l", 0, 1)),
    ((1330, 529, 1399, 550), "fark", ("PATH CLEAR", 1396, 539.6, 11.2, (222, 224, 224), "r", 0, 1)),
    ((731, 619, 790, 638), "fark", ("Camera 1", 734, 629.0, 10.0, BE, "l", 0, 1)),
    ((962, 619, 1024, 637), "fark", ("READ 2", 1020.5, 628.6, 9.4, YE, "r", 0, 0)),
    ((716, 754, 1034, 781), ("dolgu", [(722, 760), (900, 760.4), (900, 776), (722, 775.6)], None), ("READ  KL-4", 727.5, 768.0, 11.4, KA, "l", 0, 0)),
    ((768, 783, 824, 799), ("dolgu", [(772, 784.5), (820, 784.5), (820, 797), (772, 797)], (34, 38, 36)), ("CAMERA", 796, 791.0, 10.0, (92, 97, 96), "m", 0, 0)),
    ((934, 781, 975, 799), ("dolgu", [(934, 782.5), (975, 782.5), (975, 798), (934, 798)], None), ("ENLARGE", 954, 790.4, 10.4, KA, "m", 0, 0)),
    (None, ("egik", q([(58, 150), (300, 108), (306, 148), (68, 190)])), None), (None, ("egik", q([(146, 462), (306, 426), (314, 462), (152, 500)])), None),
    (None, ("dolgu", q([(336, 470), (456, 446), (464, 502), (344, 526)]), None), ("MAP", *q([(398, 489)])[0], 9.2, KA, "m", -11.5, 0)),
    (None, ("dolgu", q([(493, 449), (646, 416), (654, 463), (502, 494)]), (14, 15, 17)), ("MAPPING", *q([(574, 454)])[0], 8.5, (226, 228, 230), "m", -11.5, 0)),
    (None, ("dolgu", q([(672, 409), (798, 384), (806, 430), (680, 455)]), None), ("AUTO", *q([(738, 415)])[0], 8.8, (226, 228, 230), "m", -11.5, 0))]
KAB7 = [o for o in ORTAK if not (o[2] and o[2][0] in ("SPEED", "MODE: FINE", "TURN"))] + [
    ((720, 10, 824, 43), "fark", None), ((511, 466, 604, 551), "fark", None), ((1330, 466, 1400, 526), "fark", None),
    (None, ("egik", q([(58, 150), (236, 122), (242, 164), (68, 190)]), "k"), ("Camera 1", *q([(152, 157)])[0], 9.4, BE, "m", -9.5, 0)),
    (None, ("egik", q([(570, 66), (730, 40), (736, 80), (576, 106)]), "k"), ("READ 3", *q([(672, 72)])[0], 8.6, YE, "m", -9.5, 0)),
    (None, ("egik", q([(120, 462), (262, 436), (268, 474), (126, 500)]), "k"), None),
    (None, ("dolgu", q([(232, 508), (380, 480), (388, 512), (240, 542)]), (30, 34, 33)), ("CAMERA", *q([(308, 512)])[0], 8.6, (84, 89, 88), "m", -10.5, 0)),
    (None, ("dolgu", q([(600, 426), (706, 406), (712, 438), (606, 460)]), (28, 32, 32)), ("ENLARGE", *q([(655, 435)])[0], 8.6, (228, 230, 230), "m", -10.5, 0)),
    ((729, 619, 814, 637), "acik", None), ((991, 618, 1032, 634), "acik", None), ((734, 760, 788, 775), "acik", None),
    ((812, 782, 858, 798), ("dolgu", [(812, 783), (858, 783), (858, 797), (812, 797)], None), ("MAP", 835.5, 790.4, 10.4, KA, "m", 0, 0)),
    ((888, 782, 944, 798), ("dolgu", [(888, 783), (944, 783), (944, 797), (888, 797)], None), ("MAPPING", 916, 790.4, 10.0, (226, 228, 230), "m", 0, 0)),
    ((971, 782, 1020, 798), ("dolgu", [(971, 783), (1020, 783), (1020, 797), (971, 797)], None), ("AUTO", 998, 790.4, 10.0, (226, 228, 230), "m", 0, 0))]
F_ = {}
def yazi(img, t, x, y, boy, renk, hiza, aci, golge, s):
    N = 4; k = (t, round(boy, 2), s); px = boy * s * N / .712
    f = F_.setdefault((round(px),), ImageFont.truetype(DIN, round(px))); w = f.getlength(t); W, H = int(w + 60 * s), int(px * 1.7); L = Image.new("L", (W, H), 0); d = ImageDraw.Draw(L); d.text(((W - w) / 2, H / 2), t, font=f, fill=255, anchor="ls"); b = L.getbbox()
    # büyük harf ortasını merkeze al
    cap = f.getbbox("H", anchor="ls"); L2 = Image.new("L", (W, H), 0); ImageDraw.Draw(L2).text(((W - w) / 2, H / 2 - cap[1] / 2), t, font=f, fill=255, anchor="ls")
    cx = {"l": x + w / N / s / 2, "r": x - w / N / s / 2, "m": x}[hiza]; a = np.asarray(L2, np.float32) / 255; M = cv2.getRotationMatrix2D((W / 2, H / 2), -aci, 1 / N); hw, hh = int(W / N) + 8, int(H / N) + 8 + int(abs(aci) * W / N * .02)
    X, Y = cx * s, y * s; x0, y0 = int(X - hw / 2), int(Y - hh / 2); M[0, 2] += X - x0 - W / 2; M[1, 2] += Y - y0 - H / 2; a = cv2.GaussianBlur(a, (0, 0), N * .42); m = cv2.warpAffine(a, M, (hw, hh), flags=cv2.INTER_LINEAR)
    y1, x1 = min(img.shape[0], y0 + hh), min(img.shape[1], x0 + hw); sy, sx = max(0, -y0), max(0, -x0); r = img[y0 + sy:y1, x0 + sx:x1]; m = m[sy:sy + r.shape[0], sx:sx + r.shape[1]]
    if golge: g = np.clip(cv2.GaussianBlur(np.roll(m, round(1.2 * s), 0), (0, 0), 1.1 * s) * 1.1, 0, .62)[..., None]; r[:] = r * (1 - g)
    r[:] = r * (1 - m[..., None]) + np.array(renk[::-1], np.float32) * m[..., None]
def temizle(img, kutu, yol, s):
    if yol == "acik":                          # açık harita üstündeki soluk yazı: gri piksel -> yerel açık renk
        x0, y0, x1, y1 = [int(round(v * s)) for v in kutu]; r = img[y0:y1, x0:x1]; f = np.clip(r, 0, 255).astype(np.uint8); b = f.max(2).astype(int) - f.min(2); z = cv2.dilate(f, np.ones((int(5 * s) | 1, 1), np.uint8)); z = cv2.GaussianBlur(z, (0, 0), 2.5 * s).astype(np.float32); m = cv2.GaussianBlur(((b < 40)).astype(np.float32), (0, 0), .7)[..., None]; r[:] = r * (1 - m) + z * m; return
    if yol[0] == "egik":                       # eğik yazı: çokgen içindeki aykırı pikseller çevreyle doldurulur
        P = np.array(yol[1], np.float32) * s; x, y, w, h = cv2.boundingRect(P); r = np.clip(img[y:y + h, x:x + w], 0, 255).astype(np.uint8); m = np.zeros((h, w), np.uint8); cv2.fillPoly(m, [np.round(P - (x, y)).astype(np.int32)], 1); b = r.max(2).astype(int) - r.min(2); m = (m > 0) & (b < 46) if len(yol) < 3 else m > 0
        md = cv2.medianBlur(r, int(17 * s) | 1).astype(np.float32); a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8 * s)[..., None]; img[y:y + h, x:x + w] = r * (1 - a) + ((md * .75 + np.array((222, 224, 224)) * .25) if len(yol) < 3 else cv2.GaussianBlur(cv2.medianBlur(r, int(27 * s) | 1), (0, 0), 3 * s).astype(np.float32)) * a; return
    if yol == "fark":
        x0, y0, x1, y1 = [int(round(v * s)) for v in kutu]; y0 = max(y0, 0); p = int(5 * s); X0, Y0, X1, Y1 = max(x0 - p, 0), max(y0 - p, 0), x1 + p, y1 + p; r = np.clip(img[Y0:Y1, X0:X1], 0, 255).astype(np.uint8); k = int(13 * s) | 1; z = cv2.medianBlur(r, k)
        m = (np.abs(r.astype(int) - z).max(2) > 11).astype(np.uint8); i = np.zeros_like(m); i[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = 1; m = cv2.dilate(m * i, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(3 * s) | 1,) * 2)) * i
        o = cv2.inpaint(r, m, 3 * s, cv2.INPAINT_TELEA).astype(np.float32); a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .7 * s)[..., None]; a = np.maximum(a, m[..., None]); img[Y0:Y1, X0:X1] = r * (1 - a) + o * a
    else:
        P = np.array(yol[1], np.float32) * s; m = np.zeros(img.shape[:2], np.uint8); cv2.fillPoly(m, [np.round(P * 8).astype(np.int32)], 255, cv2.LINE_AA, 3); x, y, w, h = cv2.boundingRect(P); x -= 4; y -= 4; w += 8; h += 8; r = img[y:y + h, x:x + w]; a = m[y:y + h, x:x + w, None] / 255.
        c = np.array(yol[2][::-1], np.float32) if yol[2] else np.median(r[m[y:y + h, x:x + w] > 250].reshape(-1, 3)[lambda_(r[m[y:y + h, x:x + w] > 250])], 0); r[:] = r * (1 - a) + c * a
def lambda_(p): L = p.sum(1); md = np.median(L); return np.abs(L - md) < 40        # yazı piksellerini renge katma
def cevir(g, tur, t=None):
    s = g.shape[1] / 1920; img = g.astype(np.float32); L = KAB4 if tur == "kab4" else KAB7
    for kutu, yol, y in L: temizle(img, kutu, yol, s)
    for kutu, yol, y in L:
        if y: yazi(img, *y, s)
    if tur == "kab7":                          # durum yazısı rengine göre: kırmızı dur, turuncu yavaş, beyaz açık
        r = g[int(533 * s):int(547 * s), int(1300 * s):int(1397 * s)].astype(np.float32); f = r.max(2) - r.min(2); m = f > 60; c = r[m].mean(0) if m.sum() > 90 * s * s else None
        temizle(img, (1296, 528, 1400, 551), "fark", s); t_, rn = ("PATH CLEAR", (232, 234, 234)) if c is None else (("OBSTACLE: STOP", (255, 92, 84)) if c[1] - c[0] < 24 else ("OBSTACLE: SLOW", (255, 196, 92))); yazi(img, t_, 1396, 536, 15.5, rn, "r", 0, 1, s)
        k = g[int(500 * s):int(516 * s), int(955 * s):int(1020 * s)].astype(int); o = ((k[..., 2] - k[..., 0]) > 80).mean(0) > .5; ix = np.where(o)[0]
        if len(ix) > 12 * s:
            cx = 955 + (ix.min() + ix.max() + 1) / 2 / s; temizle(img, None, ("dolgu", [(cx - 6, 499), (cx + 6, 499), (cx + 6, 518), (cx - 6, 518)], (236, 188, 84)), s); yazi(img, "F", cx, 508.4, 12.5, KA, "m", 0, 0, s); temizle(img, (cx - 71, 498, cx - 53, 518), "fark", s); yazi(img, "R", cx - 61.6, 508.4, 12, (112, 115, 116), "m", 0, 0, s)
        return np.clip(img, 0, 255).astype(np.uint8), t_
    return np.clip(img, 0, 255).astype(np.uint8), None
if __name__ == "__main__":
    gi, ci, tur = sys.argv[1:4]; L = sorted(glob.glob(gi + "/*.jpg")); os.makedirs(ci, exist_ok=True)
    if len(sys.argv) > 4: L = [L[int(i)] for i in sys.argv[4].split(",")]
    def is_(p): o, d = cevir(cv2.imread(p), tur); cv2.imwrite(ci + "/" + os.path.basename(p), o, [cv2.IMWRITE_JPEG_QUALITY, 94]); return d
    with ThreadPoolExecutor(5) as ex: D = list(ex.map(is_, L))
    if tur == "kab7": import json; json.dump(D, open(ci + "/durum.json", "w")); print(D[::6])
    print(len(L))
