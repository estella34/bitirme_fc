import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
import bpy, json, math; from ortak import *; import robot as rb
T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/"
temizle(); sc = bpy.context.scene; motor(sc, "BLENDER_EEVEE", 24, yuzde=100); dunya(sc, (.42, .42, .40), 1.0)
K = rb.robot_kur(sc.collection); k = json.load(open(T + "calisma/k137.json")); e = 2.578 - 2.016; K.kayan.location.z = e; rb.tele_kablo(K, e)
kamera(sc, k["R"], k["t"], k["f"]); alan(sc, (2, 1, 4), (0, 0, 1), 3, 140); alan(sc, (0, 4, 3), (0, 0, 1), 2, 60)
sc.render.film_transparent = True; sc.render.filepath = T + "render/dene137.png"; sc.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True)
print("nesne", len(bpy.data.objects), "yüz", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"))
bpy.ops.wm.save_as_mainfile(filepath=T + "blend/robot.blend")
