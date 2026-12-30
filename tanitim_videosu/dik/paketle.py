# paketle.sh'in işçisi: 4530 karenin her biri için geçerli dosyayı bulur (aynı kareyi iki yama kapsıyorsa sonra çizilen), kareleri sırayla tek kodlayıcıya akıtır.
# setparams şart: ham akış renk bilgisini taşımaz, yazılmazsa ffmpeg bt601 sanıp renkleri kaydırır (eller kızarıyordu).
import glob, os, re, subprocess, sys
F, YATAY, C, ON, CRF = sys.argv[1:]; N = 4530; B = 1080 * 1920 * 3 // 2
P = {m[1]: (int(m[2]), int(m[3])) for m in re.finditer(r'(p\d+) "(\d+) (\d+)"', open("ciz.sh").read())}
Y = [(*map(int, os.path.basename(p)[:-4].split("-")), p) for p in sorted(glob.glob(F + "/yama/*.mp4"), key=os.path.getmtime)]; S = []
for n in range(N):
    a, p = next(((a, p) for a, b, p in reversed(Y) if a <= n <= b), None) or next((a, f"{F}/{q}.mp4") for q, (a, b) in P.items() if a <= n <= b)
    if S and S[-1][0] == p and S[-1][2] == n - a: S[-1][2] += 1
    else: S.append([p, n - a, n - a + 1])
k = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1080x1920", "-framerate", "30", "-i", "-", "-i", YATAY, "-map", "0:v", "-map", "1:a", "-vf", "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,noise=c0s=2:c0f=t,format=yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-preset", ON, "-crf", CRF, "-maxrate", "16M", "-bufsize", "24M", "-g", "60", "-bf", "2",
    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:a", "copy", "-movflags", "+faststart", "-metadata", "title=DepoGöz: The eye of the warehouse", "-metadata:s:a:0", "language=eng", C], stdin=subprocess.PIPE)
top = 0
for p, a, b in S:
    c = subprocess.Popen(["ffmpeg", "-v", "error", "-i", p, "-vf", f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE); s = 0
    while v := c.stdout.read(B): k.stdin.write(v); s += len(v) // B
    c.wait(); top += s
    if s != b - a: sys.exit(f"{p}: {b - a} kare beklenirken {s} geldi")
k.stdin.close(); k.wait(); print(len(S), "parça,", top, "kare")
