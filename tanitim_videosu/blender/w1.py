"""Sahne 1: iki yanı raflı koridorda yavaş ilerleyen kamera (16 sn)."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import depo as dp
mot, orn, yz, i0, i1, ad, cik = arg(); T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, mot, orn, yuzde=yz); dunya(sc, (.10, .115, .14), .50)
D = dp.Depo(sc, 11); W = 1.55
D.raf(Matrix.Translation((-48.2, W, 0)), 20, ad="A"); D.raf(Matrix.Translation((5.8, -W, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), 20, ad="B")
D.zemin(-60, 14, -9, 9, (-W + .22, W - .22)); D.tavan(-58, 10, -9, 9, lamba_y=(0,), guc=330)
D.ob("son", dp.duz("son", [(-56, -9, 0), (-56, 9, 0), (-56, 9, 7.2), (-56, -9, 7.2)], dp._m("sonm", (.55, .60, .66), 0, .7)), Matrix())
dp.sis(.027, (.42, .49, .58), .55)
N = 510; c = bpy.data.cameras.new("k"); k = bpy.data.objects.new("k", c); sc.collection.objects.link(k); sc.camera = k; c.sensor_width = 36; c.lens = 27; c.dof.use_dof = True; c.dof.aperture_fstop = 3.2; c.dof.focus_distance = 5.0; c.clip_end = 200
for f in range(0, N + 1, 6):
    t = f / N; x = 2.6 - 12.0 * (t * .86 + .14 * yumusak(t)); y = -.62 + .72 * yumusak(t); z = 1.25 + .75 * yumusak(t)
    bak(k, (x, y, z), (x - 6.5, .78 - .62 * yumusak(t), 2.02 + .10 * t), f)
for fc in getattr(k.animation_data.action, "fcurves", []) or []:
    for kp in fc.keyframe_points: kp.interpolation = "BEZIER"
if i0 == 0: disa(sc, k, N, T + "veri/w1.json", koliler=D.koliler)
ciz(sc, i0, i1, ad, cik); print("koli", len(D.koliler))
