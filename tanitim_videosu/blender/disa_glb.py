"""Robotu GLB olarak dışa verir (kurgu2 çizim motoru için). Hareketli parçalar ayrı düğüm: kayan kat, tambur, dört teker."""
import sys; sys.path.insert(0, "/Users/emreercin/Desktop/bitirme/tanitim_videosu/blender")
from ortak import *; import robot as rb
T = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/v2/model/"; temizle(); sc = bpy.context.scene; K = rb.robot_kur(sc.collection)
for i, t in enumerate(K.tekerler): t.name = f"teker{i}"
K.tamb.name = "tamburd"; say = 0
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
for o in list(sc.collection.objects):          # eğriler ve pahlar örgüye çevrilir
    if o.type not in ("MESH", "CURVE"): continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg); me.calc_loop_triangles(); say += len(me.loop_triangles)
    if o.type == "CURVE":
        n = bpy.data.objects.new(o.name + "_m", me); sc.collection.objects.link(n); n.parent = o.parent; n.matrix_parent_inverse = o.matrix_parent_inverse.copy(); n.matrix_basis = o.matrix_basis.copy(); n["grup"] = o.get("grup", ""); bpy.data.objects.remove(o)
    else: o.modifiers.clear(); o.data = me
print("üçgen", say, "nesne", len(sc.collection.objects))
bpy.ops.export_scene.gltf(filepath=T + "robot.glb", export_format="GLB", export_yup=False, export_extras=True, export_apply=False, export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
import os; print("bitti", os.path.getsize(T + "robot.glb") // 1024, "KB")
