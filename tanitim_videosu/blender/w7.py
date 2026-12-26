"""Sahne 7: durma çekiminin (5:35) kamerasından, soldaki masa ve sandalyenin yerine geçen sanal raf. Tek kare, saydam;
gölgesi, gölge tutan zeminle gelir; "yansima" kipinde raf zemine göre ters çevrilir (cilalı zemindeki yansıma için).
-- <örnek> <yüzde> <çıktı> <kip: raf|yansima>"""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp
a = sys.argv[sys.argv.index("--") + 1:]; T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, "CYCLES", int(a[0]), yuzde=int(a[1])); dunya(sc, (.74, .75, .76), .62); sc.render.film_transparent = True
Y0, X0 = -1.22, .86                                          # rafın ön yüzü ve kameraya yakın sağ ucu (robotun ekseninde, metre)
dp.KATLAR = (.10, .98, 1.86, 2.74, 3.62); D = dp.Depo(sc, 21); G = dp.GOZ
D.boylar = [(.58, .60, .42), (.46, .55, .36), (.38, .50, .46), (.62, .60, .52), (.42, .50, .28), (.52, .55, .58)]
M = Matrix.Translation((0, Y0, 0)) @ Matrix(((-1, 0, 0), (0, -1, 0), (0, 0, 1))).to_4x4()      # yerel x → −x, derinlik → −y
D.raf(M, 3, x0=-X0 - 3 * G, ad="A", doluluk=.97)
pan = dp._m("panel", (.055, .070, .095), .2, .6)                    # alt iki katın arkası kapalı: gerçek masa ve sandalye aradan görünmesin
D.ob("panel", dp.duz("panel", [(-X0 - 3 * G, dp.DER - .05, .05), (-X0, dp.DER - .05, .05), (-X0, dp.DER - .05, 1.80), (-X0 - 3 * G, dp.DER - .05, 1.80)], pan), M)
yan = a[3] == "yansima"
if yan:
    for o in sc.collection.objects: o.matrix_world = Matrix.Scale(-1, 4, (0, 0, 1)) @ o.matrix_world
    dunya(sc, (.80, .80, .80), 1.1)
else:
  z = D.ob("golge", dp.duz("golge", [(-8, -9, 0), (9, -9, 0), (9, 3, 0), (-8, 3, 0)], dp._m("golge", (.42, .42, .42), 0, .35)), Matrix()); z.is_shadow_catcher = True
  dunya(sc, (.74, .75, .76), .42)
  alan(sc, (.6, -.2, 3.6), (1.6, -1.6, .8), 1.8, 165, (1, .975, .94)); alan(sc, (-1.4, -2.6, 3.4), (1.2, -1.9, .6), 1.4, 105, (1, .98, .95)); alan(sc, (1.6, 2.2, 3.0), (1.6, -1.2, 1.2), 2.2, 60, (1, .985, .96))
k = json.load(open(T + "veri/s7.json")); kam = kamera(sc, k["R"], k["t"], k["f"], W=1920)
s = sc.render.image_settings; s.file_format = "PNG"; s.color_mode = "RGBA"; sc.render.filepath = a[2]; bpy.ops.render.render(write_still=True)
