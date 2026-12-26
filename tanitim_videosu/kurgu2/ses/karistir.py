"""Yeni filmin ses karışımı: okuma + müzik + efekt + robotun gerçek yürüyüş sesi (48 kHz stereo).
Hiçbir ses sert kesilmez: her parçanın başı ve sonu yumuşatılır, okumaya ve efektlere kısa bir oda kuyruğu eklenir, müzik yalnız yumuşak eğrilerle kısılır.
Çıktı: var.nosync/tanitim/v2/ses/karisim.wav (−14 LUFS, −1 dBTP civarı) + yol/*.wav"""
import json, os, re, subprocess, sys, numpy as np, scipy.io.wavfile as wf, scipy.signal as sg
from scipy.ndimage import minimum_filter1d, uniform_filter1d
K = os.path.dirname(os.path.abspath(__file__)); T = K + "/../../../var.nosync/tanitim/"; os.chdir(T); R = 48000; Z = json.load(open(K + "/../zaman.json")); SA = json.load(open("v2/ses/satir/satir.json")); SON = Z["son"]; N = int(R * SON); dB = lambda d: 10 ** (d / 20); MUZ = sys.argv[1] if len(sys.argv) > 1 else "b"
sade = lambda s: re.sub(r"[^a-z0-9%çğıöşü]", "", s.lower())
def soz(i, k, n=1): return Z["satir"][i] + [w for w in SA[i]["kelime"] if sade(w[0]) == sade(k)][n - 1][1]
def oku(p, bas=None, sure=None):
    k = ["ffmpeg", "-v", "error"] + (["-ss", str(bas)] if bas is not None else []) + (["-t", str(sure)] if sure else []) + ["-i", p, "-f", "f32le", "-ac", "2", "-ar", str(R), "-"]; return np.frombuffer(subprocess.run(k, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(np.float64).copy()
def lufs(x):
    q = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(R), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode(); I = float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", q)[-1]); P = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", q); return I, float(P[-1]) if P else 0.
hp = lambda x, f, n=2: sg.sosfilt(sg.butter(n, f, "high", fs=R, output="sos"), x, axis=0); lp = lambda x, f, n=2: sg.sosfilt(sg.butter(n, f, "low", fs=R, output="sos"), x, axis=0)
def koy(B, x, t, g=0., gir=.004, cik=.05, pan=0.):
    x = x * dB(g); a, b = min(len(x) // 2, int(gir * R)), min(len(x) // 2, int(cik * R)); x[:a] *= np.sin(np.linspace(0, np.pi / 2, a))[:, None] ** 2; x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b))[:, None] ** 2
    if pan: x = x * np.array([min(1, 1 - pan), min(1, 1 + pan)])
    i = int(t * R); j = max(0, -i); i = max(0, i); n = min(len(x) - j, N - i)
    if n > 0: B[i:i + n] += x[j:j + n]
hizla = lambda x, k: sg.resample_poly(x, 100, int(round(100 * k)), axis=0)
norm = lambda x, tepe=-6.: x / np.abs(x).max() * dB(tepe)
def zarf(P): t = np.arange(N) / R; x = np.interp(t, [p[0] for p in P], [p[1] for p in P]); n = int(.12 * R); return uniform_filter1d(x, n)[:, None]
def sinirla(x, tavan=-1.4): y4 = np.abs(sg.resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)[:len(x)]; t = dB(tavan); g = np.minimum(1, t / np.maximum(y4, 1e-9)); n = int(.004 * R); g = minimum_filter1d(g, 2 * n + 1); return x * uniform_filter1d(g, 2 * n + 1)[:, None], 20 * np.log10(g.min())
def oda(x, sure, ust, alt=250, on=.018, tohum=3): r = np.random.RandomState(tohum); n = int(sure * 1.3 * R); h = r.normal(0, 1, (n, 2)) * np.exp(-6.9 * np.arange(n) / (sure * R))[:, None]; h = lp(hp(h, alt), ust); h[:int(.004 * R)] *= np.linspace(0, 1, int(.004 * R))[:, None]; h /= np.sqrt((h ** 2).sum(0)); y = sg.fftconvolve(np.r_[np.zeros((int(on * R), 2)), x], h, axes=0)[:len(x)]; return y
# ---------- okuma
V = np.zeros((N, 2)); hedefler = []
def satir(x): x = hp(x, 80); e = np.convolve((x ** 2).mean(1), np.ones(4800) / 4800, "same"); a = e > e.max() * dB(-26) ** 2; return x * dB(-20) / np.sqrt(e[a].mean())
for i, b in Z["satir"].items(): koy(V, satir(oku(f"v2/ses/satir/{i}.wav")), b, 0, .003, .01)
def kis(x, esik, oran, sal, bir, diz=6.):
    e = np.abs(x).max(1); e = np.maximum(sg.lfilter([1 - np.exp(-1 / (R * bir))], [1, -np.exp(-1 / (R * bir))], e), sg.lfilter([1 - np.exp(-1 / (R * sal))], [1, -np.exp(-1 / (R * sal))], e)); L = 20 * np.log10(np.maximum(e, 1e-7)) - esik; g = np.where(L < -diz / 2, 0, np.where(L > diz / 2, L, (L + diz / 2) ** 2 / (2 * diz))) * (1 / oran - 1); return x * dB(np.roll(g, -int(.0015 * R)))[:, None]
V *= dB(-20 - lufs(V)[0]); V = kis(V, -18, 2.6, .003, .10); V = kis(V, -10, 8, .0004, .05, 4); V *= dB(-16 - lufs(V)[0]); V = sinirla(V, -3.0)[0]; KU = V.copy(); V = V + oda(V, .75, 5200, 300) * dB(-17)
es = np.sqrt(np.convolve((KU ** 2).mean(1), np.ones(int(.03 * R)) / int(.03 * R), "same"))[::48]; var = es > dB(-44); d = np.zeros(len(var)); son = -1e9
for j, v in enumerate(var):
    if v: son = j
    d[j] = 1. if j - son < 480 else 0.
hd = np.r_[d[200:], np.zeros(200)]; y = np.zeros_like(hd); q = 0.
for j, h in enumerate(hd): q += (h - q) * (1 - np.exp(-1 / (70 if h > q else 420))); y[j] = q
KIS = np.interp(np.arange(N), np.arange(len(y)) * 48, uniform_filter1d(y, 60))[:, None]
# ---------- müzik: bölüm düzeyleri + durma anında süzgeçle geri çekilme (kesme yok)
M = oku(f"v2/ses/muzik/{MUZ}.mp3"); M = np.r_[M, np.zeros((max(0, N - len(M)), 2))][:N]; M = hp(M, 32); M *= dB(-18.0 - lufs(M)[0])
DUR = [(0, 0), (93.35, 0), (93.85, 1), (100.2, 1), (101.0, 0), (102.95, 0), (103.3, 1), (104.6, 1), (105.5, 0), (SON, 0)]; s = np.clip(zarf(DUR), 0, 1); M = M + oda(M, 2.6, 5000, 160, tohum=11) * dB(-9); M = M * np.sqrt(1 - s) + lp(M, 420, 2) * np.sqrt(s) * dB(1.5)
orta = lp(hp(M, 1200), 4200); M = M - orta * KIS * .28
M = M * dB(-11.5 * KIS) * dB(zarf(MZ := [(0, 5), (12, 4), (23, 4), (35, 1.5), (36, 0), (88, 0), (90, 2), (106, 2), (108, 0), (136, 0), (138, 3), (141, 2), (144.5, 2), (146, 4), (148.2, 3), (150.6, -40), (SON, -60)]))
# kesintisiz zemin: müzik sustuğunda bile ses boşluğa düşmesin (re–la beşlisi, çok alçak)
z_ = np.arange(N) / R; ped = sum(g * np.c_[np.sin(2 * np.pi * f * (1 - .0012) * z_ + p), np.sin(2 * np.pi * f * (1 + .0012) * z_ + p + .6)] * (1 + .25 * np.sin(2 * np.pi * z_ * h + p))[:, None] for f, g, p, h in ((73.42, 1, 0, .07), (110., .7, 1, .11), (146.83, .5, 2, .09), (220., .22, 3, .13), (293.66, .12, 4, .17)))
M = M + ped / np.abs(ped).max() * dB(zarf([(0, -60), (1.5, -27), (12, -27), (14, -24), (22, -24), (24, -25), (33, -30), (36, -60), (92.5, -60), (94, -27), (100.0, -27), (101.4, -60), (134, -60), (137, -30), (141.5, -26), (147.5, -23), (149.3, -27), (150.8, -70), (SON, -80)])) * dB(-3 * KIS)
# ---------- efektler
E = {a: oku(f"ses/efekt/{a}.mp3") for a in ("gecis1", "gecis2", "gecis3", "motor", "vurus", "kagit", "ortam")} | {a: oku(f"v2/ses/efekt/{a}.mp3") for a in ("fener", "isiklar", "mercek", "derin", "parilti")}
for a in ("gecis1", "gecis2", "gecis3"): E[a] = norm(hp(E[a], 95), -6)
E["vurus"] = norm(hp(E["vurus"], 32), -5); E["derin"] = norm(hp(E["derin"], 28), -4); E["motor"] = norm(lp(hp(hizla(E["motor"], .62), 110), 2600), -9); E["kagit"] = norm(lp(E["kagit"], 9000), -8); E["fener"] = norm(E["fener"], -6); E["isiklar"] = norm(hp(E["isiklar"], 45), -5); E["mercek"] = norm(hp(E["mercek"], 150), -9); E["parilti"] = norm(hp(E["parilti"], 500), -9)
def arindir(x, g, kat=1.6): f, t, X = sg.stft(x.T, R, nperseg=2048, noverlap=1536); _, _, G_ = sg.stft(g.T, R, nperseg=2048, noverlap=1536); gu = np.abs(G_).mean(-1, keepdims=True); m = np.clip(1 - kat * gu / (np.abs(X) + 1e-12), .08, 1); m = sg.medfilt(m.mean(0), (3, 5))[None]; return sg.istft(X * m, R, nperseg=2048, noverlap=1536)[1].T
HAM = K + "/../../../IMG_1528.MOV"; yur = arindir(oku(HAM, 146.2, 11.0), oku(HAM, 54, 3.0)); yur = hp(yur, 140); yur = norm(yur - .55 * hp(yur, 2800), -9)
def dongu(x, sure, k=1.0):
    y = hizla(x, k); g = int(.25 * R); o = y.copy()
    while len(o) < sure * R + g: w = np.linspace(0, 1, g)[:, None]; o = np.r_[o[:-g], o[-g:] * np.sqrt(1 - w) + y[:g] * np.sqrt(w), y[g:]]
    return o[:int(sure * R)]
F = np.zeros((N, 2)); C = np.zeros((N, 2)); G = np.zeros((N, 2)); rn = np.random.RandomState(5)
NOT = dict(D4=293.66, F4=349.23, A4=440., C5=523.25, D5=587.33, F5=698.46, G5=783.99, A5=880., C6=1046.5, D6=1174.7, F6=1396.9, A6=1760., D3=146.83, Ab3=207.65)
def cam(t, n, g=-18., son_=.9, pan=0., yum=.004):   # cam gibi tek ses: müziğin tonunda
    f = NOT[n] if isinstance(n, str) else n; k = int(son_ * 1.6 * R); z = np.arange(k) / R; x = sum(a * np.sin(2 * np.pi * f * o * z + p) * np.exp(-z * h / son_) for o, a, h, p in ((1, 1, 5, 0), (2.004, .32, 7, .4), (2.76, .20, 11, 1.1), (5.40, .07, 22, 2.))); koy(C, np.c_[x, np.roll(x, 9)] * dB(-7), t, g, yum, .08, pan)
def cift(t, a, b, g=-16., ar=.085, pan=0.): cam(t, a, g - 2, .5, pan); cam(t + ar, b, g, 1.1, pan)
def tara(t, sure, g, f0=350, f1=2600, pan=(-.5, .5)):
    n = int(sure * R); w = rn.normal(0, 1, n); o = np.zeros(n); m = 24; u = np.linspace(0, 1, n)
    for i in range(m): c = f0 * (f1 / f0) ** (i / (m - 1)); o += sg.sosfilt(sg.butter(2, [c / 1.12, c * 1.12], "band", fs=R, output="sos"), w) * np.exp(-.5 * ((u - i / (m - 1)) / .07) ** 2)
    p = np.linspace(*pan, n); koy(F, norm(np.c_[o * np.sqrt((1 - p) / 2), o * np.sqrt((1 + p) / 2)] * (np.sin(np.pi * u) ** .7)[:, None], -8), t, g, .02, .25)
def tane(a, b, r0, r1, g, L=("D5", "F5", "A5", "C6", "D6", "F6", "A6")):   # gittikçe sıklaşan küçük ışık sesleri
    t = a
    while t < b: u = (t - a) / (b - a); cam(t, L[rn.randint(len(L))], g + rn.uniform(-3, 1), .28, rn.uniform(-.8, .8), .002); t += rn.exponential(1 / (r0 + (r1 - r0) * u * u)) + .012
mo = lambda sure, k=1.: dongu(E["motor"], sure, k)
# S1–S2
koy(G, dongu(E["ortam"], 24), 0, 5, 1.2, 2.5); koy(F, E["derin"], .30, -13, .02, 1.5); cam(.75, "D5", -15, 1.6); tane(4.4, 6.6, 2.5, 9, -27); tane(6.6, 11.9, 9, 34, -31); koy(F, E["parilti"], 5.2, -17, .3, .8); koy(F, E["parilti"], 8.4, -16, .4, .9, .1)
t65 = soz("1d", "65%"); koy(F, E["derin"], t65 - .02, -7, .004, 1.6); koy(F, E["vurus"], t65, -14, .004, 1.0); koy(F, E["fener"], 16.78, -9, .002, .1); koy(F, hizla(E["fener"], .92), 22.72, -12, .002, .1)
# S3
koy(F, E["mercek"], 23.5, -9, .05, .3); cam(24.9, "A5", -20, 1.4); koy(F, E["gecis3"], 25.1, -12, .1, .8); cam(soz("3b", "Depo"), "D4", -14, 1.6, -.3); cam(soz("3b", "Göz"), "A4", -14, 1.6, .3); koy(F, E["derin"], soz("3b", "DepoGöz") - .05, -9, .006, 1.5); cam(soz("3b", "DepoGöz"), "D5", -16, 2.0)
# S4
koy(F, E["gecis1"], 34.65, -13, .05, .4); tara(35.9, 2.5, -15); cam(38.4, "A5", -21); cam(soz("4b", "behind") - .1, "F4", -19, 1.2, .3); koy(F, E["gecis1"], 42.2, -16, .05, .4); tara(soz("4b", "drives") - .2, 1.5, -18, 500, 1800, (0, .2)); cam(soz("4b", "backs"), "F4", -19, 1.0); koy(F, dongu(yur, 13.0), 35.2, -19, .8, 1.0); koy(F, E["gecis1"], 47.75, -16, .05, .4); tara(48.7, 2.4, -17, 500, 3000, (.4, -.4)); koy(F, E["gecis2"], 52.55, -11, .05, .4); cam(54.1, "D5", -20, .8, -.4); cam(54.9, "A5", -20, .8, .4)
koy(F, mo(7.0, .94), 57.0, -17, .5, .9); tane(61.2, 63.5, 5, 9, -30, ("D5", "F5", "A5")); cam(63.55, "D6", -18, 1.4); koy(F, E["gecis1"], 63.65, -15, .05, .4); cift(65.2, "D5", "A5", -15, pan=-.2); koy(F, mo(1.5, 1.2), 66.2, -17, .25, .35); cift(67.6, "D5", "A5", -15, pan=-.2)
# S5
koy(F, E["gecis3"], 68.4, -14, .1, .7); koy(F, dongu(yur, 2.3), 69.1, -17, .5, .6); cift(soz("5a", "reads") + .1, "D5", "A5", -13, pan=.15); koy(F, mo(2.4, 1.35), 71.3, -13, .25, .45); cift(soz("5a", "next") + .3, "D5", "A5", -13, pan=.15); cam(soz("5b", "picture"), "F5", -20, .7); cam(soz("5b", "place"), "A5", -20, .7); cam(soz("5b", "time"), "D6", -20, .9)
# S6: göster → okur → buruştur → göster → yine okur
koy(F, hizla(E["kagit"], .9)[:int(.5 * R)], 80.55, -21, .08, .3); cift(81.25, "D5", "A5", -11); koy(F, E["kagit"], 82.70, -9, .06, .4); koy(F, hizla(E["kagit"], 1.10), 83.95, -9, .08, .5, .15); koy(F, hizla(E["kagit"], .95)[:int(.9 * R)], 85.35, -17, .1, .5, -.1); cift(86.62, "D5", "A5", -10); cam(86.80, "D6", -15, 1.4)
# S7: gerçek yürüyüş sesi; araç durunca gerçekten duyulmaz olur. Renk anları kokpit kaydından ölçüldü (sarı 92,83 · kırmızı ~93,6 · yeşil 100,43; Emre'de kırmızı 103,07 · yeşil 104,77)
koy(F, E["gecis2"], 87.0, -13, .1, .5); koy(F, dongu(yur, 6.1), 87.75, -10, .5, .30); koy(F, E["gecis1"], 90.95, -17, .05, .4); koy(F, E["gecis1"], 91.75, -15, .05, .4); cam(92.83, "A4", -18, .8, .3); koy(F, E["vurus"], 93.62, -6, .005, 1.0); cam(93.64, "D3", -13, 1.3); koy(F, E["gecis1"], 97.5, -18, .05, .4); koy(F, E["gecis1"], 99.05, -18, .05, .4); cift(100.43, "A4", "D5", -15, pan=.3)
koy(F, dongu(yur, 2.35), 100.8, -12, .4, .28); koy(F, E["gecis1"], 101.5, -17, .05, .4); koy(F, E["vurus"], 103.05, -8, .005, 1.0); cam(103.07, "D3", -14, 1.3); cift(104.77, "A4", "D5", -15, pan=.3); koy(F, E["gecis1"], 105.2, -17, .05, .4); koy(F, dongu(yur, 2.2), 105.1, -12, .5, .7)
# S8
koy(F, E["gecis3"], 106.6, -13, .1, .7); koy(F, E["parilti"], 107.3, -15, .3, .9); tara(107.6, 2.4, -19); koy(F, dongu(yur, 3.6), 107.2, -20, .5, .9); cam(soz("8a", "finds"), "D5", -16, 1.4); cam(soz("8a", "itself"), "A5", -18, 1.4); tara(soz("8b", "drove") - .7, 1.3, -20, 500, 2600, (-.3, .3)); koy(F, dongu(yur, 2.0), 113.8, -15, .4, .5); koy(F, mo(1.2, 1.2), 114.95, -18, .2, .4); cift(soz("8b", "read") + .1, "D5", "A5", -12, pan=.2); cam(soz("8b", "read") + .28, "D6", -17, 1.6, .2)
# S9
koy(F, E["gecis1"], 119.1, -14, .05, .4); tane(119.8, 124.0, 6, 7, -25, ("D5", "F5", "A5", "D6")); ty = soz("9a", "wrong") + .05; cam(ty, "D3", -10, 1.6); cam(ty + .02, "Ab3", -13, 1.6); koy(F, E["gecis3"], 126.0, -11, .1, .7); t20, t140 = soz("9b", "20"), soz("9b", "140") + .35; tara(t20 - .3, 1.9, -20, 400, 2200); cam(t20, "D5", -19); cam(soz("9b", "without"), "F5", -19); tane(soz("9b", "found"), t140, 26, 40, -29); cam(t140, "D6", -15, 1.6)
# S10
koy(F, E["gecis1"], 135.75, -16, .05, .5); koy(F, E["isiklar"], 141.30, -13, .02, 1.6); koy(F, E["derin"], 141.50, -11, .006, 1.6); cam(141.8, "D5", -16, 2.2); koy(F, E["mercek"], 146.3, -17, .1, .4); cam(147.0, "A5", -21, 2.0)
F = F + C + oda(C, 2.2, 7000, 350) * dB(-6) + oda(F, 1.6, 4500, 300, tohum=8) * dB(-19); son_k = zarf([(0, 0), (149.2, 0), (150.8, -50), (SON, -60)]); F *= dB(-3.0 * KIS) * dB(son_k); G *= dB(-4 * KIS)
# ---------- toplam
X = V + M + F + G; X *= dB(-14.2 - lufs(X)[0]); X, az = sinirla(X); I, P = lufs(X); print("toplam", I, "LUFS, tepe", P, "dBTP, sınırlayıcı en çok", round(az, 1), "dB"); os.makedirs("v2/ses/yol", exist_ok=True)
for ad, y_ in (("okuma", V), ("muzik", M), ("efekt", F)): wf.write(f"v2/ses/yol/{ad}.wav", R, y_.astype(np.float32)); print(ad, lufs(y_))
wf.write("v2/ses/karisim.wav", R, (np.clip(X, -1, 1) * 32767).astype(np.int16))
rms = lambda x, a, b: 20 * np.log10(np.sqrt((x[int(a * R):int(b * R)] ** 2).mean()) + 1e-9); print("okuma−müzik / okuma−efekt (dB):", " ".join(f"{i} {rms(V, b, b + SA[i]['son']) - rms(M, b, b + SA[i]['son']):.0f}/{rms(V, b, b + SA[i]['son']) - rms(F + G, b, b + SA[i]['son']):.0f}" for i, b in Z["satir"].items()))
# ani düşüş taraması: 80 ms içinde 14 dB'den çok azalan yerler
for ad, y_ in (("okuma", V), ("müzik", M), ("efekt", F), ("toplam", X)):
    h = 960; e = 10 * np.log10((y_[:N // h * h].reshape(-1, h, 2) ** 2).mean((1, 2)) + 1e-9); D = [(round(i * .02, 2), round(e[i + 4] - e[i], 1)) for i in range(len(e) - 4) if e[i] > -34 and e[i + 4] - e[i] < -14]; g = []; [g.append(q) for q in D if not g or q[0] - g[-1][0] > .3]; print("ani düşüş", ad, g[:24])
