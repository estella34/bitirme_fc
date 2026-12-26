import sys, numpy as np
from sessiz import yukle, C, SR
for no in sys.argv[1:]:
    x = yukle(C + no + ".mp3")[::4]; sr = SR // 4; n = int(.04 * sr); F = []
    for i in range(0, len(x) - n * 2, int(.01 * sr)):
        s = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((s * s).mean()) < .02: continue
        f = np.fft.rfft(s * np.hanning(n), 2048); r = np.fft.irfft(np.abs(f) ** 2); r /= r[0] + 1e-9; a, b = int(sr / 330), int(sr / 120); k = a + r[a:b].argmax()
        if r[k] > .55: F.append(sr / k)
    F = np.array(F); st = 12 * np.log2(F / np.median(F)); print(no, "orta ton", round(np.median(F)), "Hz · oynaklık", round(st.std(), 2), "yarım ses · %5-%95", np.round(np.percentile(st, [5, 95]), 1))
