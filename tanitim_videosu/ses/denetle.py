"""Okumayı ElevenLabs yazıya dökme ile metne geri çevirir. Kullanım: denetle.py <no> [klasör] -> <klasör>/<no>.stt.json"""
import json, os, subprocess, sys, uuid, urllib.request
from el import _anahtar
C = os.path.dirname(os.path.abspath(__file__)) + "/../../var.nosync/tanitim/ses/" + (sys.argv[2] if len(sys.argv) > 2 else "okuma") + "/"; no = sys.argv[1]; s = uuid.uuid4().hex; g = b""
for a, v in (("model_id", "scribe_v1"), ("language_code", "eng"), ("tag_audio_events", "true"), ("timestamps_granularity", "word")): g += f'--{s}\r\nContent-Disposition: form-data; name="{a}"\r\n\r\n{v}\r\n'.encode()
g += f'--{s}\r\nContent-Disposition: form-data; name="file"; filename="ses.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n'.encode() + open(C + no + ".mp3", "rb").read() + f"\r\n--{s}--\r\n".encode()
r = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=g, headers={"xi-api-key": _anahtar(), "Content-Type": "multipart/form-data; boundary=" + s, "User-Agent": "tts-client"})
try: d = json.load(urllib.request.urlopen(r, timeout=180))
except urllib.error.HTTPError as h: raise SystemExit(f"HTTP {h.code}: {h.read().decode(errors='replace')[:300]}")
json.dump(d, open(C + no + ".stt.json", "w"), ensure_ascii=False)
