"""Video için ince efektler (ElevenLabs ses üretimi). Çıktı: var.nosync/tanitim/ses/efekt/<ad>.mp3. Var olan dosya yeniden istenmez."""
import os, sys, json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from el import iste
Y = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/ses/efekt/"; os.makedirs(Y, exist_ok=True)
E = {
 "gecis1": ("Soft airy cinematic whoosh transition, smooth and clean, gentle, no impact, no music", 1.3, .55),
 "gecis2": ("Fast camera zoom whoosh, swift rushing air that builds up and stops cleanly, cinematic, no music", 1.4, .55),
 "gecis3": ("Slow deep elegant swoosh pass-by, low frequency air movement, cinematic trailer, no music", 2.4, .5),
 "tik": ("Single short soft modern interface confirmation beep, two quick gentle clean tones, premium product sound", .6, .6),
 "tarama": ("Soft futuristic scanner sweep, gentle rising digital shimmer, subtle and elegant, no music", 2.2, .5),
 "motor": ("Small geared electric DC motor steadily winding a rope on a drum, soft mechanical whir, close microphone, indoors", 4.0, .6),
 "vurus": ("Deep soft cinematic low boom, single hit with a short smooth tail, elegant logo reveal, no music", 2.6, .5),
 "kagit": ("Hands crumpling a sheet of paper into a ball, close microphone, crisp, dry room", 1.8, .7),
 "ortam": ("Quiet large empty warehouse interior room tone, distant ventilation hum, very subtle, no voices", 10.0, .6),
 "teker": ("Small robot rolling slowly on a smooth stone floor, rubber wheels and quiet electric motor hum, indoors", 4.0, .6),
}
def yap(a):
    y = Y + a + ".mp3"
    if os.path.exists(y): return a, "var"
    p, s, e = E[a]; b = iste("/v1/sound-generation?output_format=mp3_44100_128", dict(text=p, duration_seconds=s, prompt_influence=e), ham=True, sure=180); open(y, "wb").write(b); return a, len(b)
if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(yap, sys.argv[1:] or list(E)): print(*r, flush=True)
    q = iste("/v1/user/subscription"); print("kullanılan", q.get("character_count"), "/", q.get("character_limit"))
