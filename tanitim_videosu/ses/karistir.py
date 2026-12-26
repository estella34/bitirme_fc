"""Ses karışımı: okuma + müzik + ince efektler + robotun gerçek yürüyüş sesi. 48 kHz, stereo.
Müzik okuma sırasında kısılır (önden bakışlı), kanıt anlarında ve kapanış logosundan önce geri çekilir.
Çıktı: var.nosync/tanitim/ses/karisim.wav (−14 LUFS, −1 dBTP) ve ayrı yollar (ses/yol/)."""
import json, os, subprocess, re, sys, numpy as np, scipy.io.wavfile as wf, scipy.signal as sg
T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"; os.chdir(T); R = 48000; Z = json.load(open("veri/zaman.json")); SON = Z["sahne"]["son"]; N = int(R * SON); dB = lambda d: 10 ** (d / 20)
def oku(p, bas=None, sure=None):
    k = ["ffmpeg", "-v", "error"] + (["-ss", str(bas)] if bas is not None else []) + (["-t", str(sure)] if sure else []) + ["-i", p, "-f", "f32le", "-ac", "2", "-ar", str(R), "-"]; return np.frombuffer(subprocess.run(k, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(np.float64).copy()
def lufs(x):
    q = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(R), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode(); I = float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", q)[-1]); P = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", q); return I, float(P[-1]) if P else 0.
hp = lambda x, f, n=2: sg.sosfiltfilt(sg.butter(n, f, "high", fs=R, output="sos"), x, axis=0); lp = lambda x, f, n=2: sg.sosfiltfilt(sg.butter(n, f, "low", fs=R, output="sos"), x, axis=0)
def koy(B, x, t, g=0., gir=.004, cik=.03, pan=0.):
    x = x * dB(g); a, b = int(gir * R), int(cik * R); x = x.copy(); x[:a] *= np.linspace(0, 1, a)[:, None] ** 2; x[-b:] *= np.linspace(1, 0, b)[:, None] ** 2
    if pan: x = x * np.array([min(1, 1 - pan), min(1, 1 + pan)])
    i = int(t * R); j = 0
    if i < 0: j = -i; i = 0
    n = min(len(x) - j, N - i)
    if n > 0: B[i:i + n] += x[j:j + n]
def hizla(x, k): return sg.resample_poly(x, 100, int(round(100 * k)), axis=0)     # k>1: hızlı ve tiz
def norm(x, tepe=-6.): return x / np.abs(x).max() * dB(tepe)
def zarf(P, n=N):   # [(t, dB)] → örnek başına kazanç
    t = np.arange(n) / R; return dB(np.interp(t, [p[0] for p in P], [p[1] for p in P]))[:, None]
def sinirla(x, tavan=-1.4):
    y4 = np.abs(sg.resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)[:len(x)]; t = dB(tavan); g = np.minimum(1, t / np.maximum(y4, 1e-9)); n = int(.004 * R); from scipy.ndimage import minimum_filter1d, uniform_filter1d; g = minimum_filter1d(g, 2 * n + 1); return x * uniform_filter1d(g, 2 * n + 1)[:, None], 20 * np.log10(g.min())
# ---- okuma
V = np.zeros((N, 2))
def satir(x):                                       # her cümle aynı gürlüğe: konuşulan kısımların ortalaması
    x = hp(x, 80); e = np.convolve((x ** 2).mean(1), np.ones(4800) / 4800, "same"); a = e > e.max() * dB(-26) ** 2 * 1; return x * dB(-20) / np.sqrt(e[a].mean()) * .9
for k, s in Z["ses"].items(): x = oku(f"ses/{k}.wav"); y_ = satir(x); print(k, "kazanç", round(20 * np.log10(np.abs(y_).max() / np.abs(hp(x, 80)).max()), 1), end="  "); koy(V, y_, s["dosya_b"], 0, .003, .02)
print(); V *= dB(-20 - lufs(V)[0])
def kis(x, esik, oran, sal, bir, diz=6.):         # basınç: yumuşak dizli, ön gecikmesiz
    e = np.abs(x).max(1); e = np.maximum(sg.lfilter([1 - np.exp(-1 / (R * bir))], [1, -np.exp(-1 / (R * bir))], e), sg.lfilter([1 - np.exp(-1 / (R * sal))], [1, -np.exp(-1 / (R * sal))], e)); L = 20 * np.log10(np.maximum(e, 1e-7)) - esik; g = np.where(L < -diz / 2, 0, np.where(L > diz / 2, L, (L + diz / 2) ** 2 / (2 * diz))) * (1 / oran - 1); return x * dB(np.roll(g, -int(.0015 * R)))[:, None]
V = kis(V, -18, 2.6, .003, .10); V = kis(V, -10, 8, .0004, .05, 4); V *= dB(-16 - lufs(V)[0]); V = sinirla(V, -3.0)[0]
# ---- okuma var mı (önden bakışlı kısma eğrisi, 0–1)
es = np.sqrt(np.convolve((V ** 2).mean(1), np.ones(int(.03 * R)) / int(.03 * R), "same"))[::48]; var = es > dB(-44); d = np.zeros(len(var)); i = 0; son = -1e9
for j, v in enumerate(var):
    if v: son = j
    d[j] = 1. if j - son < 420 else 0.                 # 0,42 sn tutma
hedef = np.r_[d[160:], np.zeros(160)]; y = np.zeros_like(hedef); q = 0.   # 160 ms önden bakış
for j, h in enumerate(hedef): q += (h - q) * (1 - np.exp(-1 / (45 if h > q else 260))); y[j] = q
KIS = np.interp(np.arange(N), np.arange(len(y)) * 48, y)[:, None]
# ---- müzik
M = oku("ses/muzik/4.mp3")[:N]; M = np.r_[M, np.zeros((N - len(M), 2))] if len(M) < N else M; M = hp(M, 60); M *= dB(-18.5 - lufs(M)[0])
orta = lp(hp(M, 1200), 4200); M = M - orta * (KIS * .28)                       # okuma varken anlaşılırlık bandı biraz açılır
M = M * dB(-11.5 * KIS) * zarf([(0, -1), (72, -1), (74, -3.5), (79, -3.5), (80, -1), (99.5, -1), (100.7, -5), (103, -4), (105, -1), (138.8, 0), (139.3, -3), (140.05, -22), (140.28, -22), (140.36, 1.5), (144, 1), (147.2, -1), (148.9, -50), (SON, -60)])
# ---- robotun gerçek yürüyüş sesi (2:26–2:37, konuşmasız) → oda sesinden arındırılır
def arindir(x, g, kat=1.6):
    f, t, X = sg.stft(x.T, R, nperseg=2048, noverlap=1536); _, _, G = sg.stft(g.T, R, nperseg=2048, noverlap=1536); gu = np.abs(G).mean(-1, keepdims=True); m = np.clip(1 - kat * gu / (np.abs(X) + 1e-12), .08, 1); m = sg.medfilt(m.mean(0), (3, 5))[None]; return sg.istft(X * m, R, nperseg=2048, noverlap=1536)[1].T
HAM = "/Users/emreercin/Desktop/bitirme/IMG_1528.MOV"; oda = oku(HAM, 54, 3.0); yur = oku(HAM, 146.2, 11.0); yur = arindir(yur, oda); yur = hp(yur, 140); yur = yur - .55 * hp(yur, 2800); yur = norm(yur, -9)
def dongu(x, sure, k=1.0):
    y = hizla(x, k); g = int(.25 * R); o = y.copy()
    while len(o) < sure * R + g: w = np.linspace(0, 1, g)[:, None]; o = np.r_[o[:-g], o[-g:] * np.sqrt(1 - w) + y[:g] * np.sqrt(w), y[g:]]
    return o[:int(sure * R)]
E = {a: oku(f"ses/efekt/{a}.mp3") for a in ("gecis1", "gecis2", "gecis3", "tik", "motor", "vurus", "kagit", "ortam")}
for a in ("gecis1", "gecis2", "gecis3"): E[a] = hp(E[a], 95, 2); E[a] = norm(E[a], -6)
E["tik"] = norm(E["tik"], -8); E["vurus"] = norm(hp(E["vurus"], 32), -5); E["motor"] = norm(lp(hp(hizla(E["motor"], .62), 110), 2600), -9); E["kagit"] = norm(lp(E["kagit"], 9000), -8)
F = np.zeros((N, 2)); G = np.zeros((N, 2))
def tik(t, g=-15., k=1.0, pan=0.): koy(F, hizla(E["tik"], k), t - .012, g, .001, .05, pan)
def tara(t, sure, g, f0=350, f1=2600, pan=(-.5, .5)):   # süzülen ince hava: lazer taraması
    n = int(sure * R); rn = np.random.RandomState(int(t * 100)); w = rn.normal(0, 1, n); o = np.zeros(n); m = 24
    u = np.linspace(0, 1, n); 
    for i in range(m): c = f0 * (f1 / f0) ** (i / (m - 1)); b = sg.sosfilt(sg.butter(2, [c / 1.12, c * 1.12], "band", fs=R, output="sos"), w); o += b * np.exp(-.5 * ((u - i / (m - 1)) / .07) ** 2)
    p = np.linspace(*pan, n); x = np.c_[o * np.sqrt((1 - p) / 2), o * np.sqrt((1 + p) / 2)] * (np.sin(np.pi * u) ** .7)[:, None]; koy(F, norm(x, -8), t, g, .02, .2)
# S1
koy(G, dongu(E["ortam"], 24), 0, 6, 1.0, 2.0)
for i, t in enumerate((2.95, 3.35, 3.75, 4.2, 4.65, 5.1)): tik(t, -23 - (i % 2) * 2, 1.0 + .03 * (i % 3), (-.4, .3, .1, -.2, .5, 0)[i])
koy(F, hizla(E["vurus"], 1.15), 7.62, -13, .005, .6); koy(F, E["vurus"], 13.42, -9, .005, .8)
# S2 → S3
koy(F, E["gecis1"], 16.72, -13, .02, .3)
for i in range(8): tik(18.75 + i * .55, -23, 1.04 if i % 2 else 1.0, -.35 + .1 * i)
koy(F, E["gecis2"], 23.36 - .52, -5, .02, .2); tik(24.25, -12); koy(F, E["gecis3"], 25.1, -11, .05, .6); koy(F, E["gecis1"], 32.32, -9, .02, .3); koy(F, E["vurus"], 32.5, -13, .005, .8)
# S4
koy(F, E["gecis3"], 35.1, -12, .05, .5); tara(37.9, 2.4, -17); tik(40.1, -21); koy(F, hizla(E["vurus"], 1.25), 44.1, -15, .005, .6); tara(47.2, 1.6, -21, 1400, 300, (.4, -.4)); tara(51.2, 2.0, -18, 500, 3200, (.2, -.2)); tik(56.9, -21); tik(59.9, -20, 1.0); koy(F, E["gecis1"], 62.3, -15, .02, .3)
mo = lambda sure, k=1.0: dongu(E["motor"], sure, k); koy(F, mo(3.4, .92), 65.4, -21, .5, .5); koy(F, mo(3.35, 1.0), 68.75, -16, .5, .45)
# S5
koy(F, E["gecis3"], 72.05, -10, .05, .5); tik(74.55, -9.5, 1, .15); koy(F, mo(1.75, 1.32), 76.0, -14, .25, .3); tik(78.0, -9.5, 1, .15); koy(F, E["gecis1"], 79.45, -13, .02, .3)
koy(F, dongu(yur, 1.0), 79.6, -13, .3, .25); koy(F, dongu(yur, 2.3, 1.38), 80.3, -9, .3, .35); tik(82.7, -9.5, 1, -.15); koy(F, E["gecis1"], 84.35, -12, .02, .3)
for i, t in enumerate((86.15, 86.95, 87.75)): tik(t, -17, 1.0 + .06 * i, (-.4, 0, .4)[i])
# S6
koy(F, E["gecis1"], 89.3, -13, .02, .3)
for t in (90.1, 91.65, 92.5): tik(t, -11)
koy(F, E["kagit"], 93.80, -12, .05, .3); koy(F, hizla(E["kagit"], 1.12), 94.75, -14, .1, .5, .15); tik(96.38, -8)
# S7: gerçek yürüyüş sesi, durunca kesilir (334,5 → 100,9), yol açılınca yeniden başlar
koy(F, dongu(yur, 3.05), 97.86, -8, .25, .10); koy(F, E["vurus"], 100.88, -7, .004, .8); tik(102.82, -12, 1.0); koy(F, dongu(yur, 2.35), 103.0, -8, .3, .4); koy(F, E["gecis1"], 105.12, -11, .02, .3)
# S8
tara(106.0, 2.6, -18); tara(108.6, 2.2, -22, 600, 2200, (.3, -.3)); tik(113.4, -17); koy(F, dongu(yur, 2.6, 1.0), 113.6, -17, .4, .5); tik(116.0, -10.5)
# S9
koy(F, E["gecis3"], 117.35, -10, .05, .5); koy(F, hizla(E["tik"], .66), 122.85, -9, .001, .05); koy(F, hizla(E["tik"], .56), 123.03, -10, .001, .05); koy(F, E["gecis1"], 125.1, -14, .02, .3); tik(127.6, -13); tik(131.9, -13)
# S10
koy(F, E["gecis3"], 133.2, -11, .05, .5); koy(F, E["vurus"], 140.30, -3.5, .003, 1.2); koy(F, E["gecis3"], 139.75, -12, .05, .5); tik(143.25, -20)
F *= dB(-3.0 * KIS); G *= dB(-4 * KIS)
# ---- toplam
X = V + M + F + G; I, P = lufs(X); X *= dB(-14.2 - I)
X, az = sinirla(X); I, P = lufs(X); print("toplam", I, "LUFS, tepe", P, "dBTP, sınırlayıcı en çok", round(az, 1), "dB")
os.makedirs("ses/yol", exist_ok=True)
for ad, y in (("okuma", V), ("muzik", M), ("efekt", F), ("ortam", G)): wf.write(f"ses/yol/{ad}.wav", R, y.astype(np.float32)); print(ad, lufs(y))
wf.write("ses/karisim.wav", R, (np.clip(X, -1, 1) * 32767).astype(np.int16))
# ---- denetim: her satırda okuma ile kalanlar arasındaki fark
rms = lambda x, a, b: 20 * np.log10(np.sqrt((x[int(a * R):int(b * R)] ** 2).mean()) + 1e-9)
print("satır: okuma−müzik / okuma−efekt (dB):", " ".join(f"{k} {rms(V, s['b'], s['e']) - rms(M, s['b'], s['e']):.0f}/{rms(V, s['b'], s['e']) - rms(F + G, s['b'], s['e']):.0f}" for k, s in Z["ses"].items()))
