# Prepare the X-ADV: one texture in thousands of scraps -> four plain materials read from the texture, then a lighter mesh.
# blender -b --factory-startup -P tools/xadv.py -- <src.glb> <out.glb>
import bpy, sys, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0])
ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']; im = next(n.image for n in ms[0].data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.outputs[0].links and n.outputs[0].links[0].to_socket.name in ('Base Color', 'Color', 'A', 'B', 'Factor') and n.image.colorspace_settings.name == 'sRGB')
print('TEX', im.name, im.size[:]); w, h = im.size; T = np.empty(w * h * 4, 'f4'); im.pixels.foreach_get(T); T = T.reshape(h, w, 4)[..., :3]
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]; bpy.ops.object.join(); o = ms[0]; bpy.ops.object.transform_apply(); me = o.data; me.calc_loop_triangles(); n = len(me.loop_triangles)
g = lambda s, k, at, t: (lambda x: (s.foreach_get(at, x), x)[1])(np.empty(len(s) * k, t))
tv = g(me.loop_triangles, 3, 'vertices', np.int32).reshape(-1, 3); tl = g(me.loop_triangles, 3, 'loops', np.int32); co = g(me.vertices, 3, 'co', 'f4').reshape(-1, 3); uv = g(me.uv_layers.active.uv, 2, 'vector', 'f4').reshape(-1, 2)[tl].reshape(-1, 3, 2)
S = np.zeros((n, 3))
for wt in ((1/3, 1/3, 1/3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6)): u = (uv * np.array(wt)[None, :, None]).sum(1) % 1; S += T[np.minimum((u[:, 1] * h).astype(int), h - 1), np.minimum((u[:, 0] * w).astype(int), w - 1)] / 4
R, G, Bl = S.T; L = S.mean(1); sat = (S.max(1) - S.min(1)) / (S.max(1) + 1e-4); k = np.zeros(n, int); k[L > .30] = 1; k[(sat > .45) & (R > .25) & (G > R * .55)] = 2; k[(sat > .6) & (R > .35) & (G < R * .55)] = 3
_, inv = np.unique(np.round(co / np.ptp(co, axis=0).max() * 40000).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); f = inv[tv]; nv = inv.max() + 1
for _ in range(3):   # majority vote among touching faces removes specks
    V = np.zeros((nv, 4), 'f4')
    for j in range(3): np.add.at(V, (f[:, j], k), 1)
    k = (V[f].sum(1) + np.eye(4)[k] * 2).argmax(1)
print('KELAS', np.bincount(k, minlength=4), 'tri', n); C = np.zeros((nv, 3)); C[inv] = co
out = []
for c, (nm, col) in enumerate((('hitam', (.02, .02, .022, 1)), ('perak', (.55, .56, .58, 1)), ('cat', (.7, .5, .05, 1)), ('jingga', (.8, .2, .02, 1)))):
    q = f[k == c]; q = q[(q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])]
    if not len(q): continue
    us, i2 = np.unique(q, return_inverse=True); m = bpy.data.meshes.new(nm); m.from_pydata(C[us].tolist(), [], i2.reshape(-1, 3).tolist(), shade_flat=False); m.validate(); mt = bpy.data.materials.new(nm); mt.use_nodes = True; next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = col; m.materials.append(mt)
    b = bpy.data.objects.new(nm, m); bpy.context.scene.collection.objects.link(b); d = b.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, 190000 / n); out.append(b)
bpy.data.objects.remove(o); bpy.ops.object.select_all(action='DESELECT')
for b in out: b.select_set(True)
bpy.ops.export_scene.gltf(filepath=a[1], use_selection=True, export_apply=True); print('SIAP')
