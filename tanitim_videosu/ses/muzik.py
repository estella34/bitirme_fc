"""Müziği sahne sürelerine göre bölümlü olarak ElevenLabs'e besteletir. Kullanım: muzik.py <no> <tohum>
Çıktı: var.nosync/tanitim/ses/muzik/<no>.mp3 (48 kHz). Bölüm sınırları kurgu/zaman.py ile aynıdır."""
import json, os, sys
from el import iste
K = os.path.dirname(os.path.abspath(__file__)); C = K + "/../../var.nosync/tanitim/ses/muzik/"; os.makedirs(C, exist_ok=True); no, tohum = sys.argv[1], int(sys.argv[2])
S = json.load(open(K + "/../../var.nosync/tanitim/veri/zaman.json"))["sahne"]; ORT = ["108 BPM", "instrumental", "modern minimal electronic", "great production quality"]
YOK = ["vocals", "singing", "spoken word", "rap", "distorted guitar", "dubstep", "trap hi-hats", "aggressive", "epic orchestral trailer", "risers and impacts", "boomy sub bass", "muddy mix"]
B = [("Intro", "s1", "s2", ["technology product film score", "D minor", "sparse felt piano", "airy glassy synth pulse", "tight controlled low end", "curious", "cinematic", "spacious", "bright clean mix"]),
     ("Tension", "s2", "s3", ["muted ticking pluck", "suspended chord", "thin and sparse", "waiting", "no drums"]),
     ("Reveal", "s3", "s4", ["warm analog synth swell", "opening up", "hopeful", "soft kick drum enters", "wide pads"]),
     ("Verse", "s4", "s5", ["bright precise synth arpeggio", "punchy tight kick", "crisp electronic percussion", "sleek", "confident", "cool", "steady groove", "leaves room for a voice over"]),
     ("Groove", "s5", "s6", ["fuller groove", "bright marimba-like plucks", "melodic bass line", "confident", "forward motion", "airy top end"]),
     ("Playful Break", "s6", "s7", ["playful syncopated plucks", "lighter drums", "bass and percussion only", "witty"]),
     ("Breakdown", "s7", "s8", ["drums drop out", "low held pulse", "quiet suspense", "then the beat gently returns"]),
     ("Drive", "s8", "s9", ["beat returns", "driving arpeggio", "discovery", "open and bright", "lifting melody"]),
     ("Peak", "s9", "s10", ["full arrangement", "uplifting lead melody", "F major", "wide shimmering pads", "inspiring", "most energetic section"]),
     ("Outro", "s10", "son", ["drums fade away", "felt piano melody", "warm pad", "calm", "resolves to a major chord", "definite ending with a long ringing final note"])]
P = dict(chunks=[dict(text=f"[{a}]", duration_ms=int(round((S[e] - S[b]) * 1000)), positive_styles=st + ORT, negative_styles=YOK) for a, b, e, st in B])
r = iste("/v1/music?output_format=mp3_48000_192", dict(composition_plan=P, model_id="music_v2_5", seed=tohum), ham=True, sure=600); open(C + no + ".mp3", "wb").write(r); print(no, len(r))
