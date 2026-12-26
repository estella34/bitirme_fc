"""Bütün metni tek istekte okutur (ton baştan sona aynı kalsın), her satır ayrı paragraf: araya gerçek duraklama girsin.
Kullanım: oku.py <no> <tohum> [stability]  ->  var.nosync/tanitim/v2/ses/okuma/<no>.mp3 + .json"""
import base64, json, os, sys
K = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, K + "/../../ses"); from el import iste
C = K + "/../../../var.nosync/tanitim/v2/ses/okuma/"; J = json.load(open(K + "/metin.json")); no, tohum = sys.argv[1], int(sys.argv[2]); st = float(sys.argv[3]) if len(sys.argv) > 3 else .5
t, yer = "", {}
for x in J["satirlar"]:
    if t: t += "\n\n"
    yer[x[0]] = [len(t), len(t) + len(x[1])]; t += x[1]
r = iste(f"/v1/text-to-speech/{J['ses_no']}/with-timestamps?output_format=mp3_44100_128", dict(text=t, model_id="eleven_v4", seed=tohum, voice_settings=dict(stability=st, similarity_boost=.75)), sure=300)
a = r["alignment"]; assert "".join(a["characters"]) == t, "metin eşleşmedi"
open(C + no + ".mp3", "wb").write(base64.b64decode(r["audio_base64"])); json.dump(dict(yer=yer, metin=t, b=a["character_start_times_seconds"], e=a["character_end_times_seconds"]), open(C + no + ".json", "w")); print(no, len(t), "harf · süre", a["character_end_times_seconds"][-1])
