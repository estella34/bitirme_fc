"""Yeni filmin müziği: sahne sürelerine göre bölümlü beste (ElevenLabs). muzik.py <ad> <tohum> → var.nosync/tanitim/v2/ses/muzik/<ad>.mp3"""
import os, sys, json
K = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, K + "/../../ses"); from el import iste
C = K + "/../../../var.nosync/tanitim/v2/ses/muzik/"; os.makedirs(C, exist_ok=True); ad, tohum = sys.argv[1], int(sys.argv[2])
ORT = ["120 BPM", "instrumental", "sleek modern minimal electronic", "premium technology launch film", "pristine wide mix", "D minor"]; YOK = ["vocals", "singing", "spoken word", "choir words", "rap", "distorted guitar", "dubstep", "trap hi-hats", "epic orchestral trailer", "cheesy corporate ukulele", "abrupt stops", "sudden silence", "lo-fi", "muddy mix"]
B = [("Intro", 0, 6.6, ["deep warm sub drone", "single soft glassy pulse", "dark spacious", "curious"]),
     ("Build", 6.6, 12.3, ["pulsing synth sequence slowly opening its filter", "growing density", "ticking glass particles", "rising tension"]),
     ("Tension", 12.3, 23.1, ["one deep soft low hit then long reverb tail", "sparse", "uneasy low pulse", "thin high shimmer", "no drums"]),
     ("Reveal", 23.1, 35.1, ["wide analog pads bloom", "elegant wonder", "slow heartbeat kick", "bright felt piano notes with long reverb", "opening up"]),
     ("Verse", 35.1, 53.0, ["tight clean four on the floor kick", "precise plucked arpeggio", "crisp minimal percussion", "confident", "cool", "leaves room for a voice over"]),
     ("Lift", 53.0, 69.0, ["arpeggio climbs higher and higher", "rolling bass line", "witty syncopated pluck", "forward motion"]),
     ("Groove", 69.0, 80.4, ["full smooth groove", "warm melodic bass", "airy top end", "satisfying", "steady"]),
     ("Break", 80.4, 88.6, ["drums thin out to finger snaps and soft kick", "playful plucks", "dry and close"]),
     ("Suspense", 88.6, 107.1, ["low pulsing synth bass", "held breath", "soft ticking", "half-time beat returns gently", "deep and cinematic"]),
     ("Drive", 107.1, 119.5, ["driving arpeggio returns", "discovery", "wide pads", "emotional rising chord progression"]),
     ("Peak", 119.5, 136.2, ["full arrangement", "soaring bright synth lead melody", "F major", "euphoric but elegant", "most energetic section"]),
     ("Outro", 136.2, 152.0, ["drums fade out smoothly", "felt piano and warm pads", "one final deep soft hit", "resolves to a major chord", "very long ringing ending fading to silence"])]
P = dict(chunks=[dict(text=f"[{a}]", duration_ms=int(round((e - b) * 1000)), positive_styles=st + ORT, negative_styles=YOK) for a, b, e, st in B])
r = iste("/v1/music?output_format=mp3_48000_192", dict(composition_plan=P, model_id="music_v2_5", seed=tohum), ham=True, sure=600); open(C + ad + ".mp3", "wb").write(r); q = iste("/v1/user/subscription"); print(ad, len(r), "kullanılan", q.get("character_count"), "/", q.get("character_limit"))
