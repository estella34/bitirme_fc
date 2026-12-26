"""Sahne 5: 0:34 kamerasında, etiketlerin asılı olduğu alınların yerine geçen sanal raf (tek kare, Cycles).
-- <örnek> <yüzde> <çıktı> <kip: tam|kirp>"""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp
a = sys.argv[sys.argv.index("--") + 1:]; T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, a[4] if len(a) > 4 else "CYCLES", int(a[0]), yuzde=int(a[1])); dunya(sc, (.30, .31, .33), .75)
dp.KATLAR = (1.30, 2.470, 3.095, 3.80, 4.55); D = dp.Depo(sc, 9)
D.boylar = [(.58, .60, .40), (.46, .55, .36), (.38, .50, .42), (.62, .60, .44), (.42, .50, .30), (.52, .55, .43)]; D.kme = [dp.kutu_me(f"k5_{i}", *b, [D.kar, D.ban, D.ciz]) for i, b in enumerate(D.boylar)]
G = dp.GOZ
def cizgi(P, der, n_uzak, et, no0):   # P: yüzeydeki nokta, der: raf boyunca yön (derece); n_uzak: robottan uzağa
    u = Vector((math.cos(math.radians(der)), math.sin(math.radians(der)), 0)); n = Vector((0, 0, 1)).cross(u)
    if n.dot(Vector(n_uzak)) < 0: u = -u; n = -n
    M = Matrix.Translation(Vector((P[0], P[1], 0))) @ Matrix((u, n, Vector((0, 0, 1)))).transposed().to_4x4(); Mi = M.inverted(); L = [(k, no, Mi @ Vector(p)) for k, no, p in et]; x0 = L[0][2].x - 4.5 * G - no0; oz = {"z": {}}
    for k, no, q in L:
        i = int((q.x - x0) // G); xx = q.x - (x0 + (i + .5) * G); oz["z"][k] = q.z - dp.KATLAR[k]; oz.setdefault((i, k), []).append((xx, no, 5)); print("etiket", no, "göz", i, "kat", k, "x", round(xx, 2), "z", round(oz["z"][k], 3))
    for (i, k), lst in list((q, v) for q, v in oz.items() if q != "z"):
        dolu = [(x - .27, x + .27) for x, _, _ in lst]
        for x, no, b in ((-1.02, 12, 4), (-.50, 27, 2), (.02, 9, 1), (.55, 33, 4), (1.03, 18, 2)):
            w = D.boylar[b][0] / 2
            if all(x + w < s - .012 or x - w > e + .012 for s, e in dolu): lst.append((x, no, b)); dolu.append((x - w, x + w))
    D.raf(M, 9, x0=x0, ad="A", ozel=oz, doluluk=.97)
cizgi((-.121, -.53), 176.5, (0, -1, 0), [(2, 2, (-.127, -.53, 3.192)), (1, 4, (-.115, -.53, 2.629))], .35)
cizgi((.845, 1.36), -93.2, (1, 0, 0), [(1, 2, (.809, .588, 2.647)), (1, 3, (.883, 1.909, 2.655))], -.2)
alan(sc, (-1.2, 2.2, 5.2), (0, -.6, 3.0), 2.2, 130, (1, .97, .92)); alan(sc, (-2.6, .2, 4.6), (.9, .8, 2.9), 1.6, 60, (.93, .96, 1))
k = json.load(open(T + "calisma/k34.json")); z, cx, cy = (2.4, 2200, 500) if a[3] == "kirp" else (1, 1920, 1080)
kam = kamera(sc, k["R"], k["t"], k["f"]); kam.data.lens *= z; kam.data.shift_x = (cx - 1920) * z / 3840; kam.data.shift_y = -(cy - 1080) * z / 3840
dp.sis(.02, (.10, .11, .125), .5)
s = sc.render.image_settings; s.file_format = "PNG"; sc.render.filepath = a[2]; bpy.ops.render.render(write_still=True)
