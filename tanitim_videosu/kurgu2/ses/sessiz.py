"""Okumadaki satır aralarını ölçer: her sınırda gerçek sessizlik nerede, ne kadar. Kullanım: sessiz.py <no>"""
import json, os, subprocess, sys, numpy as np
K = os.path.dirname(os.path.abspath(__file__)); C = K + "/../../../var.nosync/tanitim/v2/ses/okuma/"; SR = 48000
def yukle(yol): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", yol, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).astype(np.float64)
def zarf(x, w=.010): n = int(SR * w); y = np.sqrt(np.convolve(x * x, np.ones(n) / n, "same") + 1e-12); return 20 * np.log10(y / np.abs(x).max())
def sessizlikler(x, es=-46, en=.09):
    z = zarf(x) < es; d = np.flatnonzero(np.diff(np.r_[0, z.astype(int), 0])); return [(a / SR, b / SR) for a, b in zip(d[::2], d[1::2]) if (b - a) / SR >= en]
def sinirlar(no):
    x = yukle(C + no + ".mp3"); J = json.load(open(C + no + ".json")); S = sessizlikler(x); ids = list(J["yer"]); R = [(0, S[0][1] if S and S[0][0] < .02 else 0)]
    for p, q in zip(ids, ids[1:]):
        a = J["e"][J["yer"][p][1] - 1]; b = J["b"][J["yer"][q][0]]; W = [(s, e) for s, e in S if e > a - .45 and s < b + .45]
        R.append(max(W, key=lambda w: w[1] - w[0]) if W else (a, a))
    R.append((S[-1][0] if S and S[-1][1] > len(x) / SR - .05 else len(x) / SR, len(x) / SR)); return x, J, ids, R
if __name__ == "__main__":
    for no in sys.argv[1:]:
        x, J, ids, R = sinirlar(no); print(no, "toplam", round(len(x) / SR, 1), "sn"); print(" ".join(f"{i}:{R[k + 1][0] - R[k][1]:.2f}s|{(R[k + 1][1] - R[k + 1][0]) * 1000:.0f}" for k, i in enumerate(ids)))
