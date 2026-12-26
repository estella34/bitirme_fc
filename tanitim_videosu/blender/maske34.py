"""0:34 kamerasında robotun saydam zeminli görüntüsü: hizalama denetimi ve maske için. -- <motor> <örnek> <yüzde> <e listesi virgüllü> x x <çıktı>"""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import robot as rb
a = sys.argv[sys.argv.index("--") + 1:]; T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, a[0], int(a[1]), yuzde=int(a[2])); dunya(sc, (.42, .42, .40), 1.0); K = rb.robot_kur(sc.collection); k = json.load(open(a[5] if len(a) > 5 else T + "calisma/k34.json")); kamera(sc, k["R"], k["t"], k["f"])
sc.render.film_transparent = True; s = sc.render.image_settings; s.file_format = "PNG"; s.color_mode = "RGBA"; s.compression = 20
for e in map(float, a[3].split(",")): K.kayan.location.z = e; rb.tele_kablo(K, e); sc.render.filepath = a[4] + f"{int(round(e*1000)):04d}.png"; bpy.ops.render.render(write_still=True)
