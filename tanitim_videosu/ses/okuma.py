"""Bütün metni tek istekte okutur (ton baştan sona aynı kalsın diye). Kullanım: okuma.py <no> <tohum> [stability]
Çıktı: var.nosync/tanitim/ses/okuma/<no>.mp3 + .json (karakter zamanları, satır yerleri)."""
import base64, json, os, sys
from el import iste
K = os.path.dirname(os.path.abspath(__file__)); C = K + "/../../var.nosync/tanitim/ses/okuma/"; os.makedirs(C, exist_ok=True)
J = json.load(open(K + "/metin.json")); no, tohum = sys.argv[1], int(sys.argv[2]); st = float(sys.argv[3]) if len(sys.argv) > 3 else .62
t, yer, on = "", {}, None
for x in J["sahneler"]:
    if t: t += "\n\n" if x["sahne"] != on else "\n"
    yer[x["id"]] = [len(t), len(t) + len(x["metin"])]; t += x["metin"]; on = x["sahne"]
r = iste(f"/v1/text-to-speech/{J['ses_no']}/with-timestamps?output_format=mp3_44100_128", dict(text=t, model_id="eleven_v4", seed=tohum, voice_settings=dict(stability=st, similarity_boost=.75)), sure=300)
a = r["alignment"]; assert "".join(a["characters"]) == t, "metin eşleşmedi"
open(C + no + ".mp3", "wb").write(base64.b64decode(r["audio_base64"])); json.dump(dict(yer=yer, metin=t, b=a["character_start_times_seconds"], e=a["character_end_times_seconds"]), open(C + no + ".json", "w"))
print(no, "süre", a["character_end_times_seconds"][-1])
