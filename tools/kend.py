# Turn one downloaded GLB into the game's compact vehicle file. blender -b --factory-startup -P tools/kend.py -- <src.glb> <cfg.json> <out base>
import bpy, sys, json, re, math, struct, os, time
import numpy as np, mathutils as M
from mathutils.bvhtree import BVHTree
src, cfgp, out = sys.argv[sys.argv.index('--') + 1:][:3]; C = json.load(open(cfgp, encoding='utf8')); T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
dg = bpy.context.evaluated_depsgraph_get()
# class -> colour (linear), roughness, metal, kind. kind: 0 plain 1 head 2 tail 3 left ind 4 right ind 5 always on 6/7 beacon 8 paint 9 glass
K = dict(drop=((0,0,0),1,0,0), paint=(None, .2, 0, 8), glass=((.006, .008, .010), .04, 0, 9), black=((.012, .012, .013), .55, 0, 0), rubber=((.014, .014, .015), .8, 0, 0), chrome=((.62, .63, .65), .12, 1, 0), alloy=((.42, .43, .45), .3, .7, 0), grey=((.16, .165, .17), .45, .5, 0), head=((.75, .76, .78), .12, .3, 1), lens=((.30, .31, .33), .08, .5, 0), tail=((.20, .006, .006), .12, 0, 2), ind=((.5, .2, .02), .2, 0, 3), beacon=((.02, .08, .5), .1, 0, 6), reverse=((.5, .5, .5), .15, 0, 0), white=((.72, .72, .70), .4, 0, 0))
def base(m):
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.node_tree else None
    if not b: return dict(col=(.5, .5, .5), r=.5, m=0, a=1, img=None)
    def up(s, d=0):
        if d > 6 or not s.is_linked: return None
        n = s.links[0].from_node
        if n.type == 'TEX_IMAGE': return n.image
        for i in n.inputs:
            r = up(i, d + 1)
            if r: return r
    L = b.inputs['Base Color']; f = lambda k: float(b.inputs[k].default_value) if not b.inputs[k].is_linked else None
    return dict(col=tuple(L.default_value)[:3], r=f('Roughness'), m=f('Metallic'), a=f('Alpha'), img=up(L))
yaw = math.radians(C.get('yaw', 0)); Rm = M.Matrix.Rotation(yaw, 4, 'Z') @ M.Matrix.Rotation(math.radians(C.get('pitch', 0)), 4, 'X')
imgs, F, drop, info = [], [], re.compile(C['drop']) if C.get('drop') else None, {}
rules = [(re.compile(a, re.I), b) for a, b in C.get('mats', [])]; keep = re.compile(C['keep']) if C.get('keep') else None
P, N, UV, MI, OB = [], [], [], [], []; mats = []; mkey = {}
for o in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
    if (drop and drop.search(o.name)) or (keep and not keep.search(o.name)): continue
    e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
    if not n: continue
    W = np.array(Rm @ o.matrix_world); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    tv = np.empty(n * 3, int); me.loop_triangles.foreach_get('vertices', tv); tl = np.empty(n * 3, int); me.loop_triangles.foreach_get('loops', tl); mi = np.empty(n, int); me.loop_triangles.foreach_get('material_index', mi)
    ln = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get('vector', ln); NM = np.linalg.inv(W[:3, :3]).T; ln = ln.reshape(-1, 3) @ NM.T; ln /= np.linalg.norm(ln, axis=1, keepdims=True) + 1e-9
    uv = np.zeros((len(me.loops), 2)); L = me.uv_layers.active
    if L: a = np.empty(len(me.loops) * 2); L.uv.foreach_get('vector', a); uv = a.reshape(-1, 2)
    ids = []
    for s in (o.material_slots or [None]):
        m = s.material if s else None; nm = m.name if m else 'none'; full = o.name + '|' + nm; cl = next((b for a, b in rules if a.search(full)), 'src')
        k = (nm, cl)
        if k not in mkey:
            mkey[k] = len(mats); mats.append((nm, cl, base(m)))
            if m and mats[-1][2]['img'] is None and len(me.color_attributes) and any(x.type == 'VERTEX_COLOR' or x.type == 'ATTRIBUTE' for x in m.node_tree.nodes): c = me.color_attributes[0].data; a = np.empty(len(c) * 4); c.foreach_get('color', a); mats[-1][2]['col'] = tuple(a.reshape(-1, 4).mean(0)[:3])
        ids.append(mkey[k])
    P.append(co[tv].reshape(-1, 3, 3)); N.append(ln[tl].reshape(-1, 3, 3)); UV.append(uv[tl].reshape(-1, 3, 2)); MI.append(np.array(ids)[np.clip(mi, 0, len(ids) - 1)]); OB.append(np.array([o.name] * n, object))
P, N, UV, MI, OB = map(np.concatenate, (P, N, UV, MI, OB)); cls = np.array([m[1] for m in mats], object)[MI]
k = cls != 'drop'; P, N, UV, MI, OB, cls = P[k], N[k], UV[k], MI[k], OB[k], cls[k]
lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
if C.get('clip'): c = P.mean(1); q = np.array(C['clip'], float); r = (c - lo) / (hi - lo); k = np.all((r >= q[:3]) & (r <= q[3:]), axis=1); P, N, UV, MI, OB, cls = P[k], N[k], UV[k], MI[k], OB[k], cls[k]; lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
ob = np.array([int((re.findall(r'\d+', n) or ['0'])[0]) for n in OB]); full = OB + '|' + np.array([m[0] for m in mats], object)[MI]
def sub(k):
    global P, N, UV, MI, OB, cls, ob, full; P, N, UV, MI, OB, cls, ob, full = [a[k] for a in (P, N, UV, MI, OB, cls, ob, full)]
if C.get('pick'): sub(eval(C['pick'], dict(ob=ob, np=np))); lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
S = C['len'] / (hi[1] - lo[1]); P = (P - [(lo[0] + hi[0]) / 2 if 'cx' not in C else C['cx'], (lo[1] + hi[1]) / 2 if 'oy' not in C else C['oy'], lo[2]]) * S
sq = np.array(C.get('squash', [1, 1, 1]), float); P = P * sq; N = N / sq; N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9
for ax_, key in ((1, 'remap'), (2, 'remapz')):   # squeeze or stretch the middle of a long vehicle; [[old, new]...] in metres, ascending
    if C.get(key): a = np.array(C[key], float); v = P[..., ax_]; q = np.interp(v, a[:, 0], a[:, 1]); q += np.where(v < a[0, 0], v - a[0, 0], 0) + np.where(v > a[-1, 0], v - a[-1, 0], 0); P[..., ax_] = q
# position / colour rules: [[expression, class]...] in metres, front = +y
def texc():
    r = np.array([m[2]['col'] for m in mats], float)[MI] ** (1 / 2.2); u = UV.mean(1)
    for i, m in enumerate(mats):
        im = m[2]['img']; k = MI == i
        if im is None or not k.any(): continue
        w, h = im.size; a = np.empty(w * h * 4, 'f4'); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); r[k] = a[(np.floor((u[k, 1] % 1) * h)).astype(int) % h, (np.floor((u[k, 0] % 1) * w)).astype(int) % w, :3]
    return r
def env():
    c = P.mean(1); fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    def poly(u, v, pts):
        r = np.zeros(len(u), bool); n = len(pts)
        for i in range(n):
            (a, b), (d, e) = pts[i], pts[(i + 1) % n]
            if b != e: r ^= ((b > v) != (e > v)) & (u < (d - a) * (v - b) / (e - b) + a)
        return r
    X0, G0, K0, SG = C.get('px', [0, 0, 1, 1]); L = dict(np=np, ob=ob, x=c[:, 0], y=c[:, 1], z=c[:, 2], ax=np.abs(c[:, 0]), nx=fn[:, 0], ny=fn[:, 1], nz=fn[:, 2], M=lambda s: np.array([bool(re.search(s, f)) for f in full]), side=lambda p: poly(c[:, 1] / K0 * SG + X0, G0 - c[:, 2] / K0, p), front=lambda p: poly(np.abs(c[:, 0]) / K0, G0 - c[:, 2] / K0, p))
    if any('Cr' in e or 'Cg' in e for e, _ in C.get('reg', [])): t = texc(); L.update(Cr=t[:, 0], Cg=t[:, 1], Cb=t[:, 2])
    return L
if C.get('split'):   # cut faces along region outlines so painted-on lamps and glass get clean edges; [[view, extra test, points]...]
    X0, G0, K0, SG = C['px']
    for vw, ex, pts in C['split']:
        for i in range(len(pts)):
            a, b = np.array(pts[i], float), np.array(pts[(i + 1) % len(pts)], float); d = b - a; ln_ = np.linalg.norm(d); d /= ln_; ok = eval(ex, env())
            U_ = (P[..., 1] / K0 * SG + X0) if vw == 'side' else np.abs(P[..., 0]) / K0; V_ = G0 - P[..., 2] / K0; s_ = (U_ - a[0]) * d[1] - (V_ - a[1]) * d[0]; t_ = (U_ - a[0]) * d[0] + (V_ - a[1]) * d[1]
            k = ok & (s_.min(1) < -.15) & (s_.max(1) > .15) & (t_.max(1) > -2) & (t_.min(1) < ln_ + 2) & (np.abs(P[..., 0]).min(1) > (.001 if vw == 'front' else 0)); ii = np.where(k)[0]
            if not len(ii): continue
            nP, nN, nU, nI = [], [], [], []
            for j in ii:
                q = s_[j]; pos = q >= 0; lone = [m for m in range(3) if (pos == pos[m]).sum() == 1][0]; o_ = [lone, (lone + 1) % 3, (lone + 2) % 3]; A_, B_, C_ = o_; f1 = q[A_] / (q[A_] - q[B_]); f2 = q[A_] / (q[A_] - q[C_])
                T_ = []
                for arr in (P, N, UV): v = arr[j]; x1 = v[A_] + (v[B_] - v[A_]) * f1; x2 = v[A_] + (v[C_] - v[A_]) * f2; T_.append([[v[A_], x1, x2], [x1, v[B_], v[C_]], [x1, v[C_], x2]])
                nP += T_[0]; nN += T_[1]; nU += T_[2]; nI += [j] * 3
            keep_ = ~k; nI = np.array(nI); P, N, UV = [np.concatenate([a_[keep_], np.array(b_)]) for a_, b_ in ((P, nP), (N, nN), (UV, nU))]; MI, OB, cls, ob, full = [np.concatenate([a_[keep_], a_[nI]]) for a_ in (MI, OB, cls, ob, full)]
    print('SPLIT', len(P))
if C.get('reg'):
    L = env(); hit = np.zeros(len(P), bool)
    for ex, cl in C['reg']:
        k = eval(ex, L) & ~hit; hit |= k
        for i in np.unique(MI[k]):
            key = (mats[i][0], cl)
            if key not in mkey: mkey[key] = len(mats); mats.append((mats[i][0], cl, mats[i][2]))
            MI[k & (MI == i)] = mkey[key]
        cls[k] = cl; print('REG', cl, int(k.sum()), ex[:50])
    sub(cls != 'drop')
if C.get('dedupe'):   # two-sided sources hold every face twice: keep the one that faces outward
    v = P.reshape(-1, 3); _, inv = np.unique(np.round(v * 5000).astype(np.int64), axis=0, return_inverse=True); f = np.sort(inv.reshape(-1, 3), 1); c = P.mean(1); fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); out_ = fn[:, 0] * c[:, 0] + fn[:, 2] * (c[:, 2] - .7) + fn[:, 1] * c[:, 1] * .4
    o_ = np.lexsort((-out_, f[:, 2], f[:, 1], f[:, 0])); g_ = f[o_]; first = np.r_[True, np.any(g_[1:] != g_[:-1], axis=1)]; k = np.zeros(len(P), bool); k[o_[first]] = True; print('DEDUPE', len(P), '->', int(k.sum())); sub(k)
if C.get('smooth'):   # soft normals across nearly flat edges
    v = P.reshape(-1, 3); _, ix, inv = np.unique(np.round(v * 3000).astype(np.int64), axis=0, return_index=True, return_inverse=True); f = inv.reshape(-1, 3); a = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); u = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-12); fl = [[] for _ in range(len(ix))]; ca = math.cos(math.radians(C['smooth']))
    for i, t in enumerate(f.tolist()):
        for j in t: fl[j].append(i)
    for i, t in enumerate(f.tolist()):
        for q, j in enumerate(t): k = fl[j]; w = a[k][u[k] @ u[i] > ca].sum(0); l = np.linalg.norm(w); N[i, q] = w / l if l > 1e-12 else u[i]
# ---- wheels
wr = re.compile(C['wheel'], re.I) if C.get('wheel') else None ; iw = np.array([bool(wr and wr.search(f)) for f in full]); ce = P.mean(1); wheels = []; R0 = C.get('R')
if 'axles' in C:   # wheel faces picked by position: [y, x inner, radius]
    for y, xi, r in C['axles']: iw |= (np.abs(ce[:, 0]) > xi) & (np.hypot(P[..., 1] - y, P[..., 2] - r).max(1) < r * 1.03)
if C.get('wx'): iw |= eval(C['wx'], env())
if C.get('wmin'): iw &= np.abs(ce[:, 0]) > C['wmin']
if iw.any():
    ys = ce[iw][:, 1]; o = np.sort(ys); gaps = np.where(np.diff(o) > C.get('wgap', .25))[0]; cuts = [-1e9, *[(o[g] + o[g + 1]) / 2 for g in gaps], 1e9]
    for a, b in zip(cuts, cuts[1:]):
        for s in ((0,) if C.get('bike') else (1, -1)):
            k = iw & (ce[:, 1] > a) & (ce[:, 1] <= b) & (True if not s else ce[:, 0] * s > 0)
            if not k.any(): continue
            q = P[k].reshape(-1, 3); l, h = q.min(0), q.max(0); wheels.append(dict(s=s, y=(l[1] + h[1]) / 2, z=(l[2] + h[2]) / 2, x=(l[0] + h[0]) / 2, w=h[0] - l[0], r=max(h[1] - l[1], h[2] - l[2]) / 2, k=k))
wheels.sort(key=lambda w: (-w['y'], -w['s']))
body = ~iw; fk = eval(C['fork'], env()) & body if C.get('fork') else None; body0 = body.copy()
def ident(m): return M.Vector(m)
def tree(tri): v = tri.reshape(-1, 3); return BVHTree.FromPolygons(v.tolist(), np.arange(len(v)).reshape(-1, 3).tolist(), all_triangles=True)
g = (1 + 5 ** .5) / 2; dirs = [M.Vector((math.cos(6.28318 * i / g) * math.sqrt(1 - z * z), math.sin(6.28318 * i / g) * math.sqrt(1 - z * z), z)) for i in range(40) for z in [1 - (i + .5) / 40 * 1.3]]
def cull(tri, nrm):
    t = tree(tri); c = tri.mean(1); fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12; vis = np.zeros(len(tri), bool)
    order = dirs[::3] + dirs[1::3] + dirs[2::3]
    for i in range(len(tri)):
        o = M.Vector(c[i]); n = M.Vector(fn[i])
        for d in order:
            if t.ray_cast(o + n * (.002 if d.dot(n) > 0 else -.002), d)[0] is None: vis[i] = True; break
    return vis
def ao(pos, nrm, t):
    r = np.empty(len(pos)); D = dirs[::2]
    for i in range(len(pos)):
        n = M.Vector(nrm[i]); o = M.Vector(pos[i]) + n * .006; h = w = 0
        for d in D:
            c = d.dot(n)
            if c <= .05: continue
            w += c; q = t.ray_cast(o, d, 1.2)
            if q[0] is not None: h += c * (1 - q[3] / 1.2 * .6)
        r[i] = 1 - h / w if w else .4
    return r
nb = int(body.sum()); hide = C.get('cull', 1)
if hide: kb = np.where(body)[0]; v = cull(P[kb], N[kb]); body[kb[~v]] = False
print('CULL', nb, '->', int(body.sum()), round(time.time() - T0, 1))
layer = {}
def vcol(mi):
    nm, cl, b = mats[mi]
    if cl != 'src': c, r, m, kd = K[cl]; return (c or (1, 1, 1)), r, m, kd, -1
    im = b['img']; L = -1
    if im is not None and im.size[0] > 4 and not C.get('notex'): L = layer.setdefault(im.name, len(layer)); imgs.append(im) if L == len(imgs) else None
    c = b['col'] if im is None else (1, 1, 1)
    if im is not None and L < 0: px = np.array(im.pixels[:4]); c = tuple(px[:3] ** 2.2)
    kd = 9 if b['a'] is not None and b['a'] < .7 else 0
    if kd: return (.006, .008, .010), .04, 0, 9, -1
    return c, max(.08, b['r'] if b['r'] is not None else .5), min(1, b['m'] if b['m'] is not None else 0), 0, L
MT = [vcol(i) for i in range(len(mats))]
def pack(tri, nrm, uv, mi, t=None, ctr=(0, 0, 0)):
    p = (tri - np.array(ctr)).reshape(-1, 3); n = nrm.reshape(-1, 3); u = uv.reshape(-1, 2); m = np.repeat(mi, 3); key = np.concatenate([np.round(p * 2000), np.round(n * 40), np.round(u * 2048), m[:, None]], 1).astype(np.int64)
    _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); p, n, u, m = p[ix], n[ix], u[ix], m[ix]; inv = inv.reshape(-1)
    A = ao(p, n, t) if t else np.ones(len(p)); X = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1); c = np.array([MT[i][0] for i in m]); rm = np.array([[MT[i][1], MT[i][2], MT[i][3] / 16, (MT[i][4] + 1) / 16] for i in m])
    side = np.array([MT[i][3] == 3 for i in m]) & (p[:, 0] > 0); rm[side, 2] = 4 / 16
    return dict(p=X(p).astype('<f4'), n=np.round(np.c_[X(n), np.zeros(len(n))] * 127).astype('i1'), c=np.round(np.c_[np.sqrt(np.clip(c, 0, 1)), np.clip(A, 0, 1)] * 255).astype('u1'), m=np.round(np.clip(rm, 0, 1) * 255).astype('u1'), u=np.stack([u[:, 0], 1 - u[:, 1]], 1).astype('<f4'), i=inv.astype('<u4'))
def deci(tri, nrm, uv, mi, target):
    if len(tri) <= target: return tri, nrm, uv, mi
    v = tri.reshape(-1, 3); _, ix, inv = np.unique(np.c_[np.round(v * 5000), np.repeat(mi, 3) if C.get('seam') else np.zeros(len(v))].astype(np.int64), axis=0, return_index=True, return_inverse=True); f = inv.reshape(-1, 3); ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2]); f = f[ok]; uv = uv[ok]; mi = mi[ok]
    me = bpy.data.meshes.new('d'); me.from_pydata(v[ix].tolist(), [], f.tolist(), shade_flat=False)
    if len(me.polygons) != len(f): raise SystemExit('polygon count changed')
    for i in range(max(1, len(mats))): me.materials.append(bpy.data.materials.new(f'k{i}'))
    me.polygons.foreach_set('material_index', mi.astype(np.int32)); L = me.uv_layers.new(name='u'); L.uv.foreach_set('vector', uv.reshape(-1)); me.validate(); o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o)
    d = o.modifiers.new('d', 'DECIMATE'); d.ratio = target / len(f); w = o.modifiers.new('w', 'WEIGHTED_NORMAL'); w.keep_sharp = True; g2 = bpy.context.evaluated_depsgraph_get(); bpy.context.view_layer.update(); me.set_sharp_from_angle(angle=math.radians(38)); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles(); n = len(e.loop_triangles)
    G = lambda s, k, a, t=float: (lambda x: (s.foreach_get(a, x), x)[1])(np.empty(len(s) * k, t)); tv, tl, m2 = G(e.loop_triangles, 3, 'vertices', int), G(e.loop_triangles, 3, 'loops', int), G(e.loop_triangles, 1, 'material_index', int); co, cn = G(e.vertices, 3, 'co').reshape(-1, 3), G(e.corner_normals, 3, 'vector').reshape(-1, 3); u2 = G(e.uv_layers[0].uv, 2, 'vector').reshape(-1, 2)
    r = co[tv].reshape(-1, 3, 3), cn[tl].reshape(-1, 3, 3), u2[tl].reshape(-1, 3, 2), m2; bpy.data.objects.remove(o); return r
tr = tree(P[body]); fb = body & fk if fk is not None else None; body = body & ~fk if fk is not None else body; Bt = P[body], N[body], UV[body], MI[body]; hiT = deci(*Bt, C.get('hi', 60000)); loT = deci(*Bt, C.get('lo', 7000)); pkT = deci(*Bt, C.get('pk', 3000)) if C.get('parked') else None
parts = dict(hi=pack(*hiT, tr), lo=pack(*loT, tr))
if fb is not None: q = P[fb], N[fb], UV[fb], MI[fb]; c0 = (0, *C['pivot']); n = int(fb.sum()) / max(1, int(body.sum())); parts['f'] = pack(*deci(*q, int(C.get('hi', 60000) * min(1, n))), None, c0); parts['g'] = pack(*deci(*q, int(C.get('lo', 7000) * min(1, n))), None, c0); body = body | fb
W = [w for w in wheels if w['s'] >= 0]; axl = []
for i, w in enumerate(W):
    k = w['k']; ctr = (w['x'], w['y'], w['z']); q = P[k], N[k], UV[k], MI[k]; axl.append([round(float(w['x']), 4), round(float(w['z']), 4), round(float(-w['y']), 4), round(float(w['r']), 4), round(float(w['w']), 4)])
    if i < 2 or C.get('bike'): parts[f'w{i}'] = pack(*deci(*q, C.get('whi', 7000)), None, ctr); parts[f'v{i}'] = pack(*deci(*q, C.get('wlo', 700)), None, ctr)
if pkT:   # parked cars carry their wheels in one mesh
    a = [pkT] + [deci(P[w['k']], N[w['k']], UV[w['k']], MI[w['k']], 350) for w in wheels]; parts['pk'] = pack(*[np.concatenate([x[j] for x in a]) for j in range(4)], tr)
    a = [deci(*Bt, C.get('pq', 800))] + [deci(P[w['k']], N[w['k']], UV[w['k']], MI[w['k']], 70) for w in wheels]; parts['pq'] = pack(*[np.concatenate([x[j] for x in a]) for j in range(4)], tr)
B = P[body]; f = MI[body]; cc = B.mean(1); lamp = {}
for nm, kd in (('h', 1), ('t', 2)):
    k = np.array([MT[i][3] == kd for i in range(len(mats))])[f] & (cc[:, 1] * (1 if kd == 1 else -1) > 0)
    if k.any(): a = np.linalg.norm(np.cross(B[k][:, 1] - B[k][:, 0], B[k][:, 2] - B[k][:, 0]), axis=1) + 1e-9; r = [(np.abs(cc[k][:, 0]) * a).sum() / a.sum(), (cc[k][:, 2] * a).sum() / a.sum(), -(cc[k][:, 1].max() if kd == 1 else cc[k][:, 1].min())]; lamp[nm] = [round(float(x), 3) for x in r]
def probe(z, s):   # number plate sits on the outermost surface over its whole area
    R_ = [h[0].y * s for x in np.linspace(-.23, .23, 9) for q_ in (-.05, -.025, 0, .025, .05) for h in [tr.ray_cast(M.Vector((x, 20 * s, z + q_)), M.Vector((0, -s, 0)))] if h[0]]
    if not R_: return None
    f_ = lambda q_: max([h[0].y * s for x in np.linspace(-.23, .23, 9) for h in [tr.ray_cast(M.Vector((x, 20 * s, z + q_)), M.Vector((0, -s, 0)))] if h[0]] or [max(R_)]); u_, d_ = f_(.05), f_(-.05); g_ = lambda v: max(v, max(R_) - .10); u_, d_ = g_(u_), g_(d_)
    return [round(-s * max((u_ + d_) / 2, max(R_) - .02), 3), round(math.atan2(d_ - u_, .1), 3)]
pl = {k: [C[k][0], *(probe(C[k][0], s) or [0, 0])] for k, s in (('pf', 1), ('pr', -1)) if k in C}
q = B.reshape(-1, 3); head = dict(axles=axl, lamp=lamp, plate=pl, box=[[round(float(x), 3) for x in q.min(0)], [round(float(x), 3) for x in q.max(0)]], layers=len(imgs), parts={}, **({'pivot': C['pivot']} if fk is not None else {}))
blob = b''
for nm, p in parts.items():
    e = dict(nv=len(p['p']), ni=len(p['i']), off={})
    if len(p['p']) < 65536: p['i'] = p['i'].astype('<u2'); e['s'] = 1
    for a in 'pncmui': blob += b'\0' * (-len(blob) % 4); e['off'][a] = len(blob); blob += p[a].tobytes()
    head['parts'][nm] = e
js = json.dumps(head, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); open(out + '.bin', 'wb').write(__import__('gzip').compress(struct.pack('<I', len(js)) + js + blob, 9, mtime=0))
if imgs:
    z = C.get('tex', 512); strip = bpy.data.images.new('s', z, z * len(imgs), alpha=bool(C.get('alpha'))); A = np.ones((z * len(imgs), z, 4), 'f4')
    if C.get('texsub'): imgs[0] = bpy.data.images.load(os.path.abspath(C['texsub']))
    for i, im in enumerate(imgs): c = im.copy(); c.scale(z, z); a = np.empty(z * z * 4, 'f4'); c.pixels.foreach_get(a); A[(len(imgs) - 1 - i) * z:(len(imgs) - i) * z] = a.reshape(z, z, 4)
    if not C.get('alpha'): A[..., 3] = 1
    strip.pixels.foreach_set(A.reshape(-1)); strip.filepath_raw = out + '.png'; strip.file_format = 'PNG'; strip.save()
print('OUT', os.path.getsize(out + '.bin'), {k: (v['nv'], v['ni'] // 3) for k, v in head['parts'].items()}, 'axles', axl, 'lamp', lamp, 'plate', pl, 'box', head['box'], 'layers', len(imgs), 'sec', round(time.time() - T0, 1))
for m, t in zip(mats, MT): print('MAT', m[0], '->', m[1], [round(float(x), 3) for x in t[0]], t[1:])
