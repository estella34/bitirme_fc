"""ElevenLabs istekleri. Anahtar depoda durmaz: ELEVENLABS_API_KEY ya da ~/.config/elevenlabs/ (önce anahtar2, sonra anahtar)."""
import json, os, urllib.request, urllib.error
def _anahtar():
    if os.environ.get("ELEVENLABS_API_KEY"): return os.environ["ELEVENLABS_API_KEY"]
    for ad in ("anahtar2", "anahtar"):
        y = os.path.expanduser("~/.config/elevenlabs/" + ad)
        if os.path.exists(y): return open(y).read().strip()
    raise SystemExit("ElevenLabs anahtarı bulunamadı")
def iste(yol, govde=None, ham=False, sure=120):
    r = urllib.request.Request("https://api.elevenlabs.io" + yol, data=None if govde is None else json.dumps(govde).encode(), headers={"xi-api-key": _anahtar(), "Content-Type": "application/json", "User-Agent": "tts-client"})
    try:
        with urllib.request.urlopen(r, timeout=sure) as c: b = c.read()
    except urllib.error.HTTPError as h: raise SystemExit(f"HTTP {h.code} {yol.split('?')[0]}: {h.read().decode(errors='replace')[:400]}")
    return b if ham else json.loads(b)
