# Bakes the whole playable district: roads, lanes, buildings, lake, trees, lamps, colliders and road graph.
import time; T0 = time.time()
import json, math, random, collections, os, gzip, sys
_p = print
def print(*a): _p(round(time.time() - T0), *a, flush=True)
import numpy as np, shapely, scipy.ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union, polygonize
from shapely.strtree import STRtree
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = HERE + '/../data/'; OLD = 'C:/Users/User/AI APP/ac_dwitasik_v2/'
SHOT = r'C:\Users\User\.claude\projects\C--Users-User-Desktop-game-ai\64945b24-cf2e-4e4a-a604-423eaa3badbe\tool-results\image-af0457cfd252ebd981e35fdabea67a844996f5cf4df80a52eea5d13d25036fa7.png'
LATC, LONC = 3.10025, 101.713; KX = 111320 * math.cos(math.radians(LATC)); KY = 110574; rnd = random.Random(7)
xy = lambda p: ((p['lon'] - LONC) * KX, (p['lat'] - LATC) * KY)
el = json.load(open(HERE + '/src/area.json', encoding='utf8')); el = el['elements'] if isinstance(el, dict) else el
FIT = [101.70645136, 3.10551018, 2.46067366e-5]
def px(ix, iy): return ((FIT[0] + ix * FIT[2] - LONC) * KX, (FIT[1] - iy * FIT[2] - LATC) * KY)
parts = lambda g: [q for q in shapely.get_parts(g) if q.geom_type == 'Polygon' and q.area > .02] if g.geom_type != 'Polygon' else ([g] if g.area > .02 else [])
# ---- border and lake from the user's own screenshot
im = np.array(Image.open(SHOT).convert('RGB')).astype(int); red = (im[..., 0] > 200) & (im[..., 1] < 70) & (im[..., 2] < 80); red = ndi.binary_dilation(red, iterations=2)
lab, n = ndi.label(~red); big = lab[160, 160]; inside = ndi.binary_dilation(lab == big, iterations=3)
def trace(mask, simp):
    rows = [];
    for y in range(mask.shape[0]):
        d = np.diff(np.r_[0, mask[y].astype(int), 0]); 
        for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]): rows.append(box(a, y - .02, b, y + 1.02))
    g = unary_union(rows).buffer(2.2).buffer(-2.2); g = shapely.transform(g, lambda c: np.c_[(FIT[0] + c[:, 0] * FIT[2] - LONC) * KX, (FIT[1] - c[:, 1] * FIT[2] - LATC) * KY]); return g.simplify(simp)
B = max(parts(trace(inside, 2)), key=lambda p: p.area); print('border area km2', B.area / 1e6, B.bounds)
R = Polygon(B.buffer(30).exterior).simplify(1.); W = Polygon(R.buffer(110).exterior)
blue = (abs(im[..., 0] - 144) < 16) & (abs(im[..., 1] - 218) < 16) & (abs(im[..., 2] - 238) < 16); blue = ndi.binary_closing(blue, iterations=3)
lakes = [p.buffer(4).buffer(-4) for p in parts(trace(blue, 1.5)) if p.area > 250]
waterO = [Polygon([xy(p) for p in e['geometry']]).buffer(0) for e in el if e.get('tags', {}).get('natural') == 'water' and e.get('geometry') and len(e['geometry']) > 3]
WATER = unary_union(lakes + [w for w in waterO if not any(w.intersects(l) for l in lakes)]).intersection(W); print('lakes', [round(p.area) for p in parts(WATER)])
K = box(-333, -271, 333, 370); X0, Y0, NX, NY = -720, -1430, 1016, 1031   # 2 m height grid
# ---- roads
CLS = {'trunk': 0, 'motorway': 0, 'secondary': 1, 'tertiary': 2, 'secondary_link': 3, 'tertiary_link': 3, 'trunk_link': 3, 'motorway_link': 3, 'unclassified': 4, 'residential': 5, 'service': 6, 'footway': 8, 'path': 8}
ways = []
for e in el:
    t = e.get('tags', {}); h = t.get('highway')
    if h not in CLS or not e.get('geometry') or e['type'] != 'way' or t.get('tunnel') == 'yes' or t.get('area') == 'yes': continue
    P = [xy(p) for p in e['geometry']]; P = [p for i, p in enumerate(P) if not i or math.dist(p, P[i - 1]) > .05]
    if len(P) < 2: continue
    g = LineString(P)
    if not g.intersects(W): continue
    ow = t.get('oneway') in ('yes', '1', '-1'); c = CLS[h]; sv = t.get('service'); ln = t.get('lanes'); ln = int(ln) if ln and ln.isdigit() else None
    if t.get('oneway') == '-1': P = P[::-1]; g = LineString(P)
    if c == 8: w, ln = 2.6, 1
    elif c == 6: w = {'alley': 5.2, 'parking_aisle': 6.0, 'driveway': 4.2}.get(sv, 5.6); ln = ln or 1
    else:
        ln = ln or {0: 3, 1: 2, 2: 2, 3: 1, 4: 2, 5: 2}[c]
        w = ln * 3.35 + .9 if ow else {5: 6.6, 4: 7.6}.get(c, ln * 3.4 + .8)
        if ow and ln == 1: w = 5.0
        if ow and c in (4, 5): w = max(w, 6.0)
    ways.append(dict(P=P, g=g, w=w, ow=ow, c=c, ln=ln, name=t.get('name') or '', sv=sv, br=t.get('bridge') == 'yes'))
# the red line runs along the trunk roads: where a main carriageway weaves out and back in, let the edge follow it
import shapely.ops as _so
_m = _so.linemerge(unary_union([a['g'] for a in ways if a['c'] <= 2 or a['c'] == 3])); _add = []
_o = _so.linemerge(unary_union([a['g'] for a in ways if a['c'] <= 2]).difference(R)); _eb = R.exterior.buffer(.6)
_ls = [l for l in (_o.geoms if hasattr(_o, 'geoms') else [_o]) if l.length > .5]
# pieces meet at junctions, so join them as groups instead of single lines
_grp = unary_union([l.buffer(.4) for l in _ls])
for g in (_grp.geoms if hasattr(_grp, 'geoms') else [_grp]):
    t = g.intersection(_eb); n = len(t.geoms) if hasattr(t, 'geoms') else 1; b_ = g.bounds
    for l in [l for l in _ls if g.intersects(l)]:
        e = [Point(l.coords[0]), Point(l.coords[-1])]
        if l.length < 330 and all(_eb.contains(q) for q in e): _add.append(l.buffer(11))
print('carriageway pieces taken in', len(_add)); R = Polygon(max(parts(unary_union([R, *_add]).buffer(6).buffer(-6)), key=lambda p: p.area).exterior).simplify(.8); W = Polygon(R.buffer(110).exterior)
T = STRtree([w['g'] for w in ways])
for a in ways:   # leave a median between the two sides of a dual carriageway
    if not a['ow'] or a['c'] > 5: continue
    ds = []; L = a['g'].length
    for s in np.linspace(.15, .85, 7):
        p = a['g'].interpolate(s * L); q = a['g'].interpolate(min(L, s * L + .5)); an = math.atan2(q.y - p.y, q.x - p.x); best = 99
        for j in T.query(p.buffer(18)):
            b = ways[j]
            if b is a or not b['ow'] or b['c'] > 5: continue
            u = b['g'].project(p); r = b['g'].interpolate(u); r2 = b['g'].interpolate(min(b['g'].length, u + .5)); d = math.hypot(r.x - p.x, r.y - p.y)
            if d > 3 and math.cos(math.atan2(r2.y - r.y, r2.x - r.x) - an) < -.85: best = min(best, d)
        ds.append(best)
    m = np.percentile(ds, 30)
    if m < 50: a['w'] = max(4.6, min(a['w'], m - .9))
key = lambda p: (round(p[0], 1), round(p[1], 1)); deg = collections.Counter()
for a in ways:
    if a['c'] == 8: continue
    for i, p in enumerate(a['P']): deg[key(p)] += 1 if i in (0, len(a['P']) - 1) else 2
J = [k for k, v in deg.items() if v >= 3]
buf = lambda a: a['g'].buffer(a['w'] / 2, cap_style='round', quad_segs=5)
ROAD = unary_union([buf(a) for a in ways if a['c'] < 8]); near = unary_union([Point(j).buffer(13) for j in J]); ROAD = ROAD.union(ROAD.buffer(4.5).buffer(-4.5).intersection(near)); ROAD = ROAD.buffer(.7).buffer(-1.0).buffer(.3)
# ---- buildings
lay = json.load(open(OLD + 'data/layout.json')); HERO = unary_union([Polygon(l['pts']).buffer(0) for l in lay['lots'] if l['hero']]); hp = shapely.prepared.prep(HERO.buffer(.3))
bl = []
for e in el:
    t = e.get('tags', {})
    if 'building' not in t or not e.get('geometry') or e['type'] != 'way' or len(e['geometry']) < 4 or t['building'] in ('roof', 'construction', 'ruins'): continue
    p = Polygon([xy(q) for q in e['geometry']]).buffer(0); p = max(parts(p), key=lambda q: q.area, default=None)
    if p is None or p.area < 12 or not p.intersects(W.buffer(170)) or hp.contains(p.representative_point()): continue
    lv = t.get('building:levels', ''); lv = int(float(lv)) if lv.replace('.', '').isdigit() else None; bl.append(dict(p=shapely.geometry.polygon.orient(p.simplify(.15)), k=t['building'], lv=lv, name=t.get('name', ''), near=p.intersects(W)))
print('surfaces ready'); print('new buildings', len(bl), collections.Counter(b['k'] for b in bl).most_common(8))
BLD = unary_union([b['p'] for b in bl if b['near']]); BALL = unary_union([BLD, HERO])
ROAD = ROAD.difference(BLD.buffer(.4))
# parking lots and stadium / school pitches
park = [Polygon([xy(q) for q in e['geometry']]).buffer(0) for e in el if e.get('tags', {}).get('amenity') == 'parking' and e.get('geometry') and len(e['geometry']) > 3 and 'building' not in e['tags']]
aisle = unary_union([a['g'].buffer(8.2, cap_style='flat') for a in ways if a['sv'] == 'parking_aisle']); LOT = unary_union(park + [aisle]).difference(BLD.buffer(1.2)).difference(WATER)
A = ROAD.union(LOT).buffer(.4).buffer(-.4).difference(WATER)
def tagpoly(f): return unary_union([Polygon([xy(q) for q in e['geometry']]).buffer(0) for e in el if e['type'] == 'way' and e.get('geometry') and len(e['geometry']) > 3 and f(e.get('tags', {}))])
PARK = tagpoly(lambda t: t.get('leisure') in ('park', 'garden')); WOOD = tagpoly(lambda t: t.get('natural') == 'wood' or t.get('landuse') == 'forest'); PITCH = tagpoly(lambda t: t.get('leisure') in ('pitch', 'stadium', 'playground')); 
PATH = unary_union([a['g'].buffer(1.35) for a in ways if a['c'] == 8 and a['g'].intersects(PARK)]).difference(WATER)
N = W.difference(K)   # everything newly surfaced
Ag = A.intersection(N); houses = unary_union([b['p'].buffer(5.2, join_style='mitre') for b in bl if b['near'] and b['k'] in ('house', 'semidetached_house', 'residential')]); shops = unary_union([b['p'].buffer(4) for b in bl if b['near'] and b['k'] not in ('house', 'semidetached_house')])
WALK = A.buffer(2.1).intersection(N).difference(A).difference(BLD).difference(WATER); PAD = houses.union(shops).intersection(N).difference(A).difference(BLD).difference(WALK).difference(WATER); PTH = PATH.intersection(N).difference(A).difference(WALK).difference(PAD).difference(BLD)
GRASS = N.difference(unary_union([A, WALK, PAD, PTH, BLD, WATER]))
print('polygons done')
# ---- height field: surveyed 2 m grid in the middle, smooth continuation outside, lakes flat
g0 = np.load(OLD + 'data/ground.npz'); gx, gy, Z0 = g0['gx'], g0['gy'], g0['Z']; GX = X0 + 2 * np.arange(NX); GY = Y0 + 2 * np.arange(NY); mx, my = np.meshgrid(GX, GY)
cx, cy = np.clip(mx, gx[0], gx[-1]), np.clip(my, gy[0], gy[-1]); Zc = Z0[((cy - gy[0]) / 2).round().astype(int), ((cx - gx[0]) / 2).round().astype(int)]; dist = np.hypot(mx - cx, my - cy); s1 = ndi.gaussian_filter(Zc, 30); s2 = ndi.gaussian_filter(s1, 70)
k1 = np.clip(dist / 90, 0, 1); k1 = k1 * k1 * (3 - 2 * k1); k2 = np.clip(dist / 420, 0, 1); k2 = k2 * k2 * (3 - 2 * k2); Zg = Zc * (1 - k1) + k1 * (s1 * (1 - k2) + s2 * k2) + k2 * (3.2 * np.sin(mx / 210 + 1) * np.cos(my / 260))
def raster(polys, x0, y0, cell, nx, ny, val=1, a=None):
    I = Image.fromarray(a) if a is not None else Image.new('L', (nx, ny)); d = ImageDraw.Draw(I)
    for p in polys:
        for q in parts(p):
            f = lambda r: [((x - x0) / cell, (y - y0) / cell) for x, y in r.coords]
            if not q.interiors: d.polygon(f(q.exterior), fill=val)
            else:
                m = Image.new('L', (nx, ny)); e = ImageDraw.Draw(m); e.polygon(f(q.exterior), fill=255); [e.polygon(f(r), fill=0) for r in q.interiors]; I.paste(val, (0, 0), m)
    return np.array(I)
lakez = []
for p in parts(WATER):
    m = raster([p.buffer(3)], X0 - 1, Y0 - 1, 2, NX, NY) > 0
    if not m.any(): continue
    lv = float(np.percentile(Zg[m], 12)) - .3; d = ndi.distance_transform_edt(~m) * 2; f = np.clip(1 - d / 45, 0, 1); f = f * f * (3 - 2 * f); inK = (abs(mx) < 336) & (my > -274) & (my < 373); f = np.where(inK, f * (d < .5), f); Zg = Zg * (1 - f) + (lv + .45) * f; core = raster([p.buffer(-1.5)], X0 - 1, Y0 - 1, 2, NX, NY) > 0; Zg = np.where(core, lv - 1.2, Zg); lakez.append((p, lv))
Zg = np.where(k1 > 0, ndi.gaussian_filter(Zg, 1.2), Zg)
def H(x, y):
    u = np.clip((np.asarray(x) - X0) / 2, 0, NX - 1.001); v = np.clip((np.asarray(y) - Y0) / 2, 0, NY - 1.001); i = u.astype(int); j = v.astype(int); a = u - i; b = v - j
    return (Zg[j, i] * (1 - a) + Zg[j, i + 1] * a) * (1 - b) + (Zg[j + 1, i] * (1 - a) + Zg[j + 1, i + 1] * a) * b
print('height done')
# ---- materials
mats = json.load(open(OLD + 'data/mats.json')); TEX = ['white', 'd_asphalt', 'd_brick', 'd_conc', 'd_paver', 'd_pave', 'd_grass', 'water', 'yl', 'wl', 'mh', 'grate', 'wall', 'wallold', 'wallgrey', 'yellow', 'wallpink', 'concrete', 'roof', 'shutter', 'tile', 'windows', 'louvtex', 'acu', 'barrier', 'kiosk_a', 'kiosk_b', 'c_red', 'c_green', 'c_blue', 'c_orange', 'c_lime', 'c_pink', 'c_plum', 'F_flat', 'F_condo', 'F_corr', 'F_office', 'F_school', 'F_house', 'F_shop', 'F_shopup', 'F_arch', 'F_tile']; LX = {t: i for i, t in enumerate(TEX)}
SIGNS = [m[2:] for m in np.load(OLD + 'data/city.npz').files if m.startswith('q:s_') and m.endswith('/P')]; SIGNS = sorted({s.rsplit('/', 1)[0] for s in SIGNS} | {'busst', 'st1', 'st2'}); SHOPSIGN = [s for s in SIGNS if s.startswith('s_x') and int(s[3:]) < 166]
CUSTOM = {}
def signid(name):   # generated text plates
    if name not in CUSTOM: CUSTOM[name] = len(SIGNS) + len(CUSTOM)
    return CUSTOM[name]
# ---- mesh buffers
class Buf:
    def __init__(s): s.v = []; s.f = []; s.n = 0
    def add(s, P, Nn, U, F, layer, kind, col=(255, 255, 255, 0), base=None):
        P = np.asarray(P, 'f8'); n = len(P); s.v.append((P, np.broadcast_to(np.asarray(Nn, 'f4'), (n, 3)), np.asarray(U, 'f4').reshape(n, 2), np.full(n, layer), np.full(n, kind), np.broadcast_to(np.asarray(col), (n, 4)), H(P[:, 0], P[:, 1]) if base is None else np.broadcast_to(base, n))); s.f.append(np.asarray(F, 'i4').reshape(-1, 3) + s.n); s.n += n
    def quad(s, a, b, c, d, layer, kind=0, col=(255, 255, 255, 0), uv=((0, 0), (1, 0), (1, 1), (0, 1)), base=None):
        a, b, c, d = map(np.asarray, (a, b, c, d)); m = np.cross(b - a, d - a); l = np.linalg.norm(m)
        if l < 1e-9: m = np.cross(c - b, d - b); l = np.linalg.norm(m) or 1
        s.add([a, b, c, d], m / l, uv, [0, 1, 2, 0, 2, 3], layer, kind, col, base)
    def box(s, x, y, z, hl, hw, hh, an, layer=0, kind=0, col=(255, 255, 255, 0), bottom=False):
        c_, s_ = math.cos(an), math.sin(an); p = lambda a, b, c: (x + c_ * a * hl - s_ * b * hw, y + s_ * a * hl + c_ * b * hw, z + c * hh); b0 = float(H(x, y))
        for q in [((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), ((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))] + ([((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1))] if bottom else []): s.quad(*[p(*k) for k in q], layer, kind, col, base=b0)
G, C = Buf(), Buf()
def tri(poly, name, dz, cell=12, kind=0, buf=G, zfix=None):
    x0, y0, x1, y1 = poly.bounds; LP, LF, k = [], [], 0; shapely.prepare(poly)
    for i in range(math.floor(x0 / cell), math.ceil(x1 / cell)):
        for j in range(math.floor(y0 / cell), math.ceil(y1 / cell)):
            c = box(i * cell, j * cell, (i + 1) * cell, (j + 1) * cell)
            if not poly.intersects(c): continue
            for q in parts(c if poly.contains(c) else poly.intersection(c)):
                for t in shapely.get_parts(shapely.constrained_delaunay_triangles(q)): c3 = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]; LP.append(c3); LF.append([k, k + 1, k + 2]); k += 3
    if not LP: return
    P = np.concatenate(LP); u, ix = np.unique(P.round(3), axis=0, return_inverse=True); z = H(u[:, 0], u[:, 1]) + dz if zfix is None else np.full(len(u), zfix); e = .8; nx = -(H(u[:, 0] + e, u[:, 1]) - H(u[:, 0] - e, u[:, 1])) / (2 * e); ny = -(H(u[:, 0], u[:, 1] + e) - H(u[:, 0], u[:, 1] - e)) / (2 * e)
    Nn = np.c_[nx, ny, np.ones(len(u))] if zfix is None else np.tile([0, 0, 1.], (len(u), 1)); Nn /= np.linalg.norm(Nn, axis=1)[:, None]; buf.add(np.c_[u, z], Nn, np.zeros((len(u), 2)), ix.reshape(-1, 3), LX[name], kind, base=z if zfix is not None else None)
KH = .15; tri(Ag, 'd_asphalt', 0); tri(WALK, 'd_paver', KH); tri(PAD, 'd_conc', KH); tri(PTH, 'd_pave', KH); tri(GRASS, 'd_grass', KH - .02)
for p, lv in lakez: tri(p.buffer(1.5), 'water', 0, 24, 3, G, lv); tri(p.difference(K).buffer(.1), 'd_conc', 0)
print('ground tris', sum(map(len, G.f)))
def strip(a, b, w, name='wl', dz=.012, buf=G):
    l = math.dist(a, b)
    if l < .1: return
    nx, ny = -(b[1] - a[1]) / l * w / 2, (b[0] - a[0]) / l * w / 2; k = max(1, math.ceil(l / 4)); t = np.linspace(0, 1, k + 1); X = a[0] + (b[0] - a[0]) * t; Y = a[1] + (b[1] - a[1]) * t; P = np.concatenate([np.c_[X + nx, Y + ny], np.c_[X - nx, Y - ny]]); z = H(P[:, 0], P[:, 1]) + dz
    F = [f for i in range(k) for f in ((k + 1 + i, k + 2 + i, i + 1), (k + 1 + i, i + 1, i))]; buf.add(np.c_[P, z], [0, 0, 1], (P * .5) % 1 * 0 + np.c_[(P[:, 0] % 32) * .5, (P[:, 1] % 32) * .5], F, LX[name], 2)
# kerbs round every new carriageway
Wi = W.buffer(-.2); shapely.prepare(Wi)
for q in parts(Ag.simplify(.04)):
    for r in [q.exterior, *q.interiors]:
        c = list(r.segmentize(8).coords); s0 = 0
        for a, b in zip(c, c[1:]):
            l = math.dist(a, b)
            if l < .02: continue
            mxy = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if (abs(abs(mxy[0]) - 333) < .1 and -271.2 < mxy[1] < 370.2) or ((abs(mxy[1] + 271) < .1 or abs(mxy[1] - 370) < .1) and abs(mxy[0]) < 333.2) or not Wi.contains(Point(mxy)): continue
            nx, ny = (b[1] - a[1]) / l, -(b[0] - a[0]) / l; A3 = lambda p, o, z: (p[0] + nx * o, p[1] + ny * o, float(H(*p)) + z); kc = (225, 225, 220, 0); al = int(s0 / 1.2) & 1; s0 += l
            C.quad(A3(b, 0, -.05), A3(a, 0, -.05), A3(a, .04, KH + .01), A3(b, .04, KH + .01), LX['d_conc'], 0, kc, ((0, 0), (l / 3, 0), (l / 3, .07), (0, .07))); C.quad(A3(b, .04, KH + .01), A3(a, .04, KH + .01), A3(a, .2, KH + .012), A3(b, .2, KH + .012), LX['d_conc'], 0, kc, ((0, .1), (l / 3, .1), (l / 3, .15), (0, .15)))
print('kerbs done')
# paint
jt = STRtree([Point(j) for j in J]); jfar = lambda p, r: len(jt.query(Point(p).buffer(r), 'intersects')) == 0; NW = N
sigs = [xy(e) for e in el if e['type'] == 'node' and e.get('tags', {}).get('highway') == 'traffic_signals']; sigs = [s for s in sigs if W.contains(Point(s))]
def along(g, s, o):
    p = g.interpolate(s); q = g.interpolate(min(g.length, s + .3)); p0 = g.interpolate(max(0, s - .3)); a = math.atan2(q.y - p0.y, q.x - p0.x); return (p.x - math.sin(a) * o, p.y + math.cos(a) * o), a
for a in ways:
    if a['c'] > 5 or not a['g'].intersects(N): continue
    L = a['g'].length; lines = []
    if a['ow']: lines = [(o, .11, 3, 6) for o in [(-a['w'] / 2 + .45) + (a['w'] - .9) * i / a['ln'] for i in range(1, a['ln'])]] if a['ln'] > 1 and a['w'] > 5.4 else []
    elif a['w'] > 6: lines = [(0, .11, 3, 5)] if a['ln'] < 4 else [(-.12, .1, 9, 0), (.12, .1, 9, 0)]
    if a['c'] < 4 and L > 25: lines += [(a['w'] / 2 - .32, .11, 4, 0), (-a['w'] / 2 + .32, .11, 4, 0)]
    for o, w, on, offl in lines:
        s = 1.
        while s < L - 1:
            e = min(L - .2, s + on); p, _ = along(a['g'], s, o); q, _ = along(a['g'], e, o)
            if N.contains(Point(p)) and N.contains(Point(q)) and jfar(p, 11) and jfar(q, 11): strip(p, q, w)
            s = e + offl if offl else e
    for s in sigs:   # stop line and crossing just before each signal
        if a['g'].distance(Point(s)) < 1 and N.contains(Point(s)):
            u = a['g'].project(Point(s)); p, an = along(a['g'], max(0, u - 1.5), 0); q0, _ = along(a['g'], max(0, u - 1.5), a['w'] / 2 - .4); q1, _ = along(a['g'], max(0, u - 1.5), -a['w'] / 2 + .4 if a['ow'] else .1); strip(q0, q1, .35)
# parking bays on lots
bays = [(x, y, a, w, 0) for x, y, a, w in lay['bays']]; lotN = LOT.intersection(N).difference(ROAD.buffer(-.2)) if not LOT.is_empty else LOT; shapely.prepare(lotN)
for a in ways:
    if a['c'] != 6: continue
    for sd in (-1, 1):
        s = 3.
        while s < a['g'].length - 3:
            p, an = along(a['g'], s, sd * (a['w'] / 2 + 2.5)); bay = shapely.affinity.rotate(box(p[0] - 1.25, p[1] - 2.4, p[0] + 1.25, p[1] + 2.4), an, origin=p, use_radians=True)
            if lotN.contains(bay.buffer(-.25)) and N.contains(bay):
                d = (math.cos(an), math.sin(an)); nn = (-d[1], d[0])
                for u in (-1.25, 1.25): strip((p[0] + d[0] * u + nn[0] * 2.4, p[1] + d[1] * u + nn[1] * 2.4), (p[0] + d[0] * u - nn[0] * 2.4, p[1] + d[1] * u - nn[1] * 2.4), .1, 'yl')
                bays.append((p[0], p[1], an + math.pi / 2 * sd, 2.5, 1)); s += 2.5
            else: s += 1.
print('bays', len(bays), 'ground tris', sum(map(len, G.f)))
# ---- new buildings
glows = []   # x, y, radius, r, g, b
SEG, CIR = [], []; roadT = STRtree([a['g'] for a in ways if a['c'] < 8]); rw = [a for a in ways if a['c'] < 8]; PAL = [(236, 232, 222), (214, 206, 188), (226, 214, 190), (200, 208, 212), (232, 222, 210), (206, 196, 180), (240, 238, 232)]
def roofpoly(p, z, layer='concrete', col=(190, 190, 188, 0)):
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)): c = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]; C.add(np.c_[c, np.full(3, z)], [0, 0, 1], (c / 4) % 30, [0, 1, 2], LX[layer], 0, col)
def roaddist(pt): i = roadT.nearest(Point(pt)); return rw[i]['g'].distance(Point(pt))
def facade(a, b, z0, z1, layer, mw, fl, col, seed, base):
    l = math.dist(a, b); k = max(1, round(l / mw)); v = round((z1 - z0) / fl); u0 = seed % 17; C.quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), LX[layer], 2, (*col, seed % 256), ((u0, 0), (u0 + k, 0), (u0 + k, v), (u0, v)), base)
def lite(p, o, r, c): glows.append((p[0], p[1], r, *c))
nshop = 0
for b in bl:
    p = b['p']; seed = rnd.randrange(1, 9999); r = random.Random(seed); E = list(p.exterior.coords); E = [(E[i][:2], E[i + 1][:2]) for i in range(len(E) - 1) if math.dist(E[i], E[i + 1]) > .25]; gz = float(min(H(*a) for a, _ in E)); gz1 = float(max(H(*a) for a, _ in E)); base = gz; k = b['k']; col = r.choice(PAL)
    if b['near']:
        for a, c in E: SEG.append((*a, *c))
    small = p.area < 420; z0 = gz1 + KH; mr = p.minimum_rotated_rectangle; mc = list(mr.exterior.coords)[:4] if mr.geom_type == 'Polygon' else None
    skirt = lambda: [C.quad((*a, gz - .6), (*c, gz - .6), (*c, z0), (*a, z0), LX['concrete'], 0, (150, 150, 148, 0), ((0, 0), (math.dist(a, c) / 4, 0), (math.dist(a, c) / 4, .3), (0, .3)), base) for a, c in E] if z0 - gz > .05 else None
    if k in ('house', 'semidetached_house', 'residential') and small and mc:
        skirt(); s = [math.dist(mc[i], mc[(i + 1) % 4]) for i in range(4)]; sh = 0 if s[0] < s[1] else 1; m = lambda i: ((mc[i][0] + mc[(i + 1) % 4][0]) / 2, (mc[i][1] + mc[(i + 1) % 4][1]) / 2); f1, f2 = sh, sh + 2; fr = f1 if roaddist(m(f1)) < roaddist(m(f2)) else f2; cen = p.centroid; fm = m(fr); fd = math.dist(fm, (cen.x, cen.y)) or 1; out = ((fm[0] - cen.x) / fd, (fm[1] - cen.y) / fd); sd = (-out[1], out[0]); wd, dp = s[sh] / 2, s[sh + 1] / 2; ht = 6.2 if k != 'residential' else 7; col = r.choice(PAL + [(232, 200, 170), (190, 206, 190), (220, 190, 180)])
        for a, c in E:
            l = math.dist(a, c); en = ((c[1] - a[1]) / l, -(c[0] - a[0]) / l); q = en[0] * out[0] + en[1] * out[1]
            if abs(q) > .7 and l > 2.5: C.quad((*a, z0), (*c, z0), (*c, z0 + ht), (*a, z0 + ht), LX['F_house'], 2, (*col, seed % 256), ((seed % 9, 0), (seed % 9 + 1, 0), (seed % 9 + 1, 1), (seed % 9, 1)), base)
            else: C.quad((*a, z0), (*c, z0), (*c, z0 + ht), (*a, z0 + ht), LX['wall'], 0, (*col, 0), ((0, 0), (l / 13, 0), (l / 13, ht / 16), (0, ht / 16)), base)
        P2 = lambda u, v, z: (cen.x + sd[0] * u + out[0] * v, cen.y + sd[1] * u + out[1] * v, z0 + z); rc = r.choice([(150, 84, 62, 0), (128, 70, 58, 0), (96, 92, 92, 0), (160, 100, 76, 0)]); rh = ht + dp * .34
        for sg in (1, -1): C.quad(P2(-wd * sg, (dp + .7) * sg, ht - .15), P2(wd * sg, (dp + .7) * sg, ht - .15), P2(wd * sg, 0, rh), P2(-wd * sg, 0, rh), LX['roof'], 0, rc, ((0, 0), (wd / 2, 0), (wd / 2, dp / 4), (0, dp / 4)), base)
        for sg in (1, -1): C.quad(P2(wd * sg, -dp * sg, ht), P2(wd * sg, dp * sg, ht), P2(wd * sg, 0, rh - .05), P2(wd * sg, 0, rh - .05), LX['wall'], 0, (*col, 0), ((0, 0), (.8, 0), (.4, .2), (.4, .2)), base)
        if b['near'] and p.distance(R) < 60:   # car porch, gate wall
            an = math.atan2(sd[1], sd[0]); x, y, _ = P2(0, dp + 2.4, 0)
            if not A.contains(Point(P2(0, dp + 4.6, 0)[:2])): C.box(x, y, z0 + 2.85, wd * .94, 2.3, .09, an, LX['roof'], 0, rc, True); [C.box(*P2(u * wd * .86, dp + 4.3, 0)[:2], z0 + 1.4, .1, .1, 1.4, an, 0, 0, (*col, 0)) for u in (-1, 1)]; C.box(*P2(wd * .62, dp + 5.0, 0)[:2], z0 + .55, wd * .34, .08, .7, an, LX['wall'], 0, (*col, 0)); C.box(*P2(-wd * .35, dp + 5.0, 0)[:2], z0 + .6, wd * .55, .03, .55, an, LX['louvtex'], 0, (90, 88, 86, 0))
            if r.random() < .5: lite(P2(0, dp + 2, 0), 0, 6, (.55, .42, .24))
        continue
    lv = b['lv']; 
    if k == 'mosque':
        skirt(); ht = 9; [facade(a, c, z0, z0 + ht, 'F_arch', 4, 9, (244, 244, 238), seed, base) for a, c in E]; roofpoly(p, z0 + ht); c0 = p.centroid; rr = max(3, min(9, math.sqrt(p.area) * .2)); n = 20
        def dome(x, y, z, rr, col):
            V, Nn, F = [], [], []
            for i in range(9):
                t = i / 8 * math.pi / 2; rad = math.cos(t) * (1 + .12 * math.sin(2 * t)); 
                for j in range(n + 1): f = j / n * 6.28319; V.append((x + rr * rad * math.cos(f), y + rr * rad * math.sin(f), z + rr * 1.15 * math.sin(t))); Nn.append((math.cos(f) * math.cos(t), math.sin(f) * math.cos(t), math.sin(t)))
            for i in range(8):
                for j in range(n): q = i * (n + 1) + j; F += [(q, q + 1, q + n + 2), (q, q + n + 2, q + n + 1)]
            C.add(V, Nn, np.zeros((len(V), 2)), F, 0, 0, col, base)
        C.box(c0.x, c0.y, z0 + ht + 1, rr, rr, 1, 0, LX['wall'], 0, (244, 244, 238, 0)); dome(c0.x, c0.y, z0 + ht + 2, rr, (212, 160, 52, 0)); q = E[0][0]; C.box(*q, z0 + 13, 1.3, 1.3, 13, .3, LX['wall'], 0, (244, 244, 238, 0)); dome(*q, z0 + 26, 1.7, (212, 160, 52, 0)); lite((c0.x, c0.y), 0, 30, (.5, .7, .45)); continue
    shop = k in ('retail', 'commercial') and small and mc
    if shop:
        skirt(); up = (lv or r.choice([3, 3, 4])) - 1; gf = 4.2; ht = gf + up * 3.3; s = [math.dist(mc[i], mc[(i + 1) % 4]) for i in range(4)]; cen = p.centroid; ax = 0 if s[0] < s[1] else 1; d = ((mc[(ax + 1) % 4][0] - mc[ax][0]) / s[ax], (mc[(ax + 1) % 4][1] - mc[ax][1]) / s[ax])
        for a, c in E:
            l = math.dist(a, c); td = (c[0] - a[0]) / l * d[0] + (c[1] - a[1]) / l * d[1]; n0 = ((c[1] - a[1]) / l, -(c[0] - a[0]) / l); mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            if abs(td) > .7 and l > 3:
                n = max(1, round(l / 6.2)); facade(a, c, z0 + gf, z0 + ht, 'F_shopup', 6.2, 3.3, col, seed, base); front = roaddist((mid[0] + n0[0] * 6, mid[1] + n0[1] * 6)) < 14
                for i in range(n):
                    pa = tuple(np.add(a, np.subtract(c, a) * i / n)); pb = tuple(np.add(a, np.subtract(c, a) * (i + 1) / n)); C.quad((*pa, z0), (*pb, z0), (*pb, z0 + 3.2), (*pa, z0 + 3.2), LX['F_shop'], 2, (*col, (seed + i * 37) % 256), ((seed % 9 + i, 0), (seed % 9 + i + 1, 0), (seed % 9 + i + 1, 1), (seed % 9 + i, 1)), base)
                    if front: o = .35; f = lambda q, z, o=o: (q[0] + n0[0] * o, q[1] + n0[1] * o, z); sg = r.choice(SHOPSIGN); C.quad(f(pa, z0 + 3.15), f(pb, z0 + 3.15), f(pb, z0 + 4.25), f(pa, z0 + 4.25), SIGNS.index(sg), 1, (255, 255, 255, 0), base=base); C.quad((*pa, z0 + 4.25), f(pa, z0 + 4.25), f(pb, z0 + 4.25), (*pb, z0 + 4.25), 0, 0, (70, 70, 72, 0), base=base); C.quad(f(pa, z0 + 3.15), (*pa, z0 + 3.15), (*pb, z0 + 3.15), f(pb, z0 + 3.15), 0, 0, (70, 70, 72, 0), base=base); q = tuple(np.add(np.add(pa, pb) / 2, np.multiply(n0, 3))); lite(q, 0, 9, r.choice([(.8, .75, .62), (.8, .75, .62), (.6, .72, .9), (.9, .5, .35), (.45, .8, .55)])); nshop += 1
                    else: C.quad((*pa, z0 + 3.2), (*pb, z0 + 3.2), (*pb, z0 + gf), (*pa, z0 + gf), LX['wall'], 0, (*col, 0), ((0, 0), (.4, 0), (.4, .1), (0, .1)), base)
            else: C.quad((*a, z0), (*c, z0), (*c, z0 + ht), (*a, z0 + ht), LX['wall'], 0, (*col, 0), ((0, 0), (l / 13, 0), (l / 13, ht / 16), (0, ht / 16)), base)
        roofpoly(p, z0 + ht); continue
    style, mw, fl = {'apartments': (r.choice(['F_condo', 'F_flat', 'F_corr'] if not lv or lv > 6 else ['F_flat', 'F_corr']), 3.6, 3.1), 'school': ('F_school', 4, 3.5), 'college': ('F_school', 4, 3.6), 'hospital': ('F_office', 3.6, 3.8), 'industrial': ('F_tile', 5, 4)}.get(k, ('F_office' if p.area > 700 else 'F_flat', 3.6, 3.4)); lv = lv or {'apartments': 14 if p.area > 500 else 5, 'school': 4, 'college': 4, 'hospital': 10, 'industrial': 2}.get(k, 4 if p.area > 300 else 2); ht = lv * fl; skirt()
    for a, c in E: facade(a, c, z0, z0 + ht, style, mw, fl, col, seed, base)
    zr = z0 + ht; roofpoly(p, zr)
    if b['near']:
        close = p.distance(R) < 90; ledge = close and k == 'apartments'
        for a, c in E:
            l = math.dist(a, c); n0 = ((c[1] - a[1]) / l, -(c[0] - a[0]) / l); f = lambda q, o, z: (q[0] + n0[0] * o, q[1] + n0[1] * o, z); C.quad((*a, zr), (*c, zr), (*c, zr + 1.0), (*a, zr + 1.0), LX['wall'], 0, (*col, 0), ((0, 0), (l / 13, 0), (l / 13, .06), (0, .06)), base); C.quad((*c, zr), (*a, zr), (*a, zr + 1.0), (*c, zr + 1.0), 0, 0, (150, 150, 148, 0), base=base)
            if ledge and l > 5:
                o = .55 if style == 'F_condo' else .35
                for i in range(1, lv + 1): z = z0 + i * fl; q = tuple(int(v * .82) for v in col); C.quad(f(a, o, z - .22), f(c, o, z - .22), f(c, o, z), f(a, o, z), 0, 0, (*q, 0), base=base); C.quad(f(a, 0, z - .22), f(c, 0, z - .22), f(c, o, z - .22), f(a, o, z - .22), 0, 0, (*[v // 2 for v in q], 0), base=base); C.quad(f(a, o, z), f(c, o, z), f(c, 0, z), f(a, 0, z), 0, 0, (*q, 0), base=base)
        c0 = p.representative_point(); C.box(c0.x, c0.y, zr + 1.6, 2.6, 2, 1.6, r.random() * 3, LX['wall'], 0, (*col, 0)); 
        for a, c in E:
            if math.dist(a, c) > 12 and r.random() < .6: m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2); lite(m, 0, 11, (.62, .60, .5))
print('shops new', nshop, 'city tris', sum(map(len, C.f)))
# ---- the surveyed Dwitasik model
city = np.load(OLD + 'data/city.npz'); nonhero = unary_union([Polygon(l['pts']).buffer(.8) for l in lay['lots'] if not l['hero']]); shapely.prepare(nonhero); Kb = K.buffer(2); GN = {'g_asphalt': 'd_asphalt', 'g_brick': 'd_brick', 'g_conc': 'd_conc', 'g_paver': 'd_paver', 'g_pave': 'd_pave', 'g_grass': 'd_grass'}
bar = np.array([b[:2] for b in lay['barr']]); lampx = np.array([l[:2] for l in lay['lamps']]); oldA = unary_union([Polygon(t).buffer(.01) for t in g0['t_asphalt']] + [Polygon(t).buffer(.01) for t in g0['t_brick']] + [Polygon(t).buffer(.01) for t in g0['t_conc']])
def sub(P, Nn, U, F, keep):
    F = F[keep]; u, ix = np.unique(F, return_inverse=True); return P[u], Nn[u], U[u], ix.reshape(-1, 3)
for g in sorted({k.rsplit('/', 1)[0] for k in city.files}):
    m = g[2:].split('|')[0]; P, Nn, U, F = [city[g + '/' + q] for q in 'PNUT']; P = P.astype('f8')
    if m in ('leaves', 'bark', 'flats', 'office', 'barrier', 'soil'): continue
    ctr = P[F].mean(1)[:, :2]
    if m == 'col':
        q = P.reshape(-1, 4, 3); a, b = q[:, 0, :2], q[:, 1, :2]; lo = q[:, :, 2].min(1) - H(a[:, 0], a[:, 1]); l = np.linalg.norm(a - b, axis=1); mid = (a + b) / 2
        for i in range(len(q)):
            if l[i] < .02 or lo[i] < -1.9 or np.hypot(*(bar - mid[i]).T).min() < 9 and l[i] < 1.7: continue
            if l[i] < .32: continue   # posts and trees become circles
            if nonhero.contains(Point(mid[i])) or not Kb.contains(Point(mid[i])): continue
            SEG.append((*a[i], *b[i]))
        continue
    keep = (abs(ctr[:, 0]) < 334) & (ctr[:, 1] > -272) & (ctr[:, 1] < 371)
    if m in ('conc', 'rooftile', 'wall'): keep &= ~shapely.contains_xy(nonhero, ctr[:, 0], ctr[:, 1])
    if not keep.any(): continue
    P, Nn, U, F = sub(P, Nn, U, F, keep)
    if m in GN: G.add(P, Nn, U * 0, F, LX[GN[m]], 0, base=P[:, 2]); continue
    mt = mats.get(m, {}); t = mt.get('tex'); U = U.copy()
    if m in SIGNS: C.add(P, Nn, U, F, SIGNS.index(m), 1); 
    elif t:
        if mt.get('size'): U = U / np.array(mt['size'])
        fo = F[:, 0]; off = np.zeros((len(U), 2)); 
        for c in range(3): off[F[:, c]] = np.floor(U[F].min(1))
        U = U - off
        if m in ('yl', 'wl', 'mh', 'grate'): G.add(P + [0, 0, -.006], Nn, U, F, LX[t], 2, base=P[:, 2])
        elif m in ('glass', 'shop'): sd = (np.arange(len(P)) // 4 * 73 + 11) % 256; cl = np.c_[np.full((len(P), 3), 255), sd]; C.add(P, Nn, U, F, LX['windows'], 3 if m == 'glass' else 4, cl)
        else: C.add(P, Nn, U, F, LX[t], 0)
    else: c = [int(v * 255) for v in mt.get('col', (.6, .6, .6))]; kind = {'pgreen': 0, 'red': 0}.get(m, 0); C.add(P, Nn, U * 0, F, 0, kind, (*c, 0))
# glow in front of the old shops comes from the sign boxes
savg = {}
for s in SIGNS:
    f = OLD + 'tex/' + s + '.png'; savg[s] = np.array(Image.open(f).convert('RGB').resize((8, 2))).reshape(-1, 3).mean(0) / 255
    k = 'q:' + s
    if k + '/P' in city.files:
        q = city[k + '/P'].reshape(-1, 4, 3); n = city[k + '/N'].reshape(-1, 4, 3)[:, 0]
        for a, b in zip(q, n):
            if np.linalg.norm(a[0] - a[1]) > 1.6: c = a.mean(0); e = savg[s] * .55 + .3; glows.append((c[0] + b[0] * 3, c[1] + b[1] * 3, 8.5, e[0], e[1] * .95, e[2] * .85))
# ---- roads the survey left out inside the middle: laid as raised lanes
miss = unary_union([buf(a) for a in ways if a['c'] < 7]).intersection(K).difference(oldA.buffer(.6)).difference(BALL.buffer(.5)).buffer(-.9).buffer(.9); miss = unary_union([q for q in parts(miss) if q.area > 14]) if not miss.is_empty else miss; print('missing lanes added inside survey m2', round(miss.area)); 
if miss.area: tri(miss, 'd_asphalt', KH + .015)
pk = PATH.intersection(K).difference(oldA).difference(BALL)
# ---- lamps, trees, signals, names
AALL = A.union(oldA); shapely.prepare(AALL); BB = BALL.buffer(1.5); shapely.prepare(BB); shapely.prepare(N); shapely.prepare(W); shapely.prepare(WATER); lamps = [(x, y, a, 9.5, 2.3) for x, y, a in lay['lamps']]; sl = collections.defaultdict(list)
def free(x, y, r=0): q = Point(x, y); return not AALL.intersects(q.buffer(.3) if not r else q.buffer(r)) and not BB.contains(q) and not WATER.contains(q)
for a in ways:
    if a['c'] in (0, 8) or a['c'] == 6 and a['sv'] in ('parking_aisle', 'driveway'): continue
    step = {1: 30, 2: 30, 3: 34, 4: 30, 5: 32, 6: 42}[a['c']]; s = step * .4
    while s < a['g'].length:
        for sd in ((1,) if a['ow'] or a['c'] > 3 else (1, -1)):
            p, an = along(a['g'], s, sd * (a['w'] / 2 + .75))
            if N.contains(Point(p)) and free(*p) and all(math.hypot(p[0] - q[0], p[1] - q[1]) > step * .62 for c in ((i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)) for q in sl[(int(p[0] // 40) + c[0], int(p[1] // 40) + c[1])]):
                sl[(int(p[0] // 40), int(p[1] // 40))].append(p); big = a['c'] < 5; h = 9.2 if big else 6.4; arm = 2.1 if big else 1.3; lamps.append((*p, an - sd * math.pi / 2, h, arm))
        s += step
def tube(pts, rad, col, k=6):
    P, Nn, F = [], [], []; pts = np.array(pts, float)
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; d /= np.linalg.norm(d); u = np.cross(d, [.31, .95, .05]); u /= np.linalg.norm(u); w = np.cross(d, u)
        for j in range(k + 1): t = 2 * math.pi * j / k; n = u * math.cos(t) + w * math.sin(t); P.append(p + n * rad[i]); Nn.append(n)
    for i in range(len(pts) - 1):
        for j in range(k): a = i * (k + 1) + j; F += [(a, a + 1, a + k + 2), (a, a + k + 2, a + k + 1)]
    C.add(P, Nn, np.zeros((len(P), 2)), F, 0, 0, col, base=float(H(pts[0][0], pts[0][1])))
LAMP = []
for i, (x, y, a, h, arm) in enumerate(lamps):
    z = float(H(x, y)); c, s = math.cos(a), math.sin(a); LAMP.append((x + c * arm, y + s * arm, z + h - .1, h)); CIR.append((x, y, .16))
    if i >= len(lay['lamps']): tube([(x, y, z), (x, y, z + h * .85), (x + c * .3, y + s * .3, z + h * .96), (x + c * arm, y + s * arm, z + h)], [.1, .07, .055, .045], (143, 146, 148, 0)); C.box(x + c * (arm + .2), y + s * (arm + .2), z + h, .4, .13, .06, a, 0, 0, (214, 214, 210, 0))
    C.box(x + c * (arm + .2), y + s * (arm + .2), z + h - .08, .32, .1, .02, a, 0, 5, (255, 214, 150, 200), True); wc = (1.15, .82, .46) if h > 7 else (1.0, .86, .62); glows.append((x + c * arm, y + s * arm, h * 1.75, *wc))
print('lamps', len(lamps))
R3 = R.buffer(3); shapely.prepare(R3); trees = []; tg = collections.defaultdict(list)
def tree(x, y, s, k, gap=2.5, solid=True):
    c = (int(x // 8), int(y // 8))
    if any(math.hypot(x - q[0], y - q[1]) < gap for i in (-1, 0, 1) for j in (-1, 0, 1) for q in tg[(c[0] + i, c[1] + j)]): return
    tg[c].append((x, y)); trees.append((x, y, float(H(x, y)) - .1, s, k, rnd.uniform(.75, 1.15))); 
    if solid and R3.contains(Point(x, y)): CIR.append((x, y, .28))
for x, y, s in lay['trees']: tree(x, y, s * rnd.uniform(6.2, 7.6), rnd.choice([0, 1, 2, 3]), .5)
KP = PATH.buffer(1); shapely.prepare(KP); shapely.prepare(K)
def ok(x, y, r=1.1): return not K.contains(Point(x, y)) and free(x, y, r) and not KP.contains(Point(x, y))
for a in ways:
    if a['c'] in (0, 8): continue
    s = 5.
    while s < a['g'].length:
        for sd in (1, -1):
            if rnd.random() < (.75 if a['c'] < 4 else .4): p, _ = along(a['g'], s, sd * (a['w'] / 2 + rnd.uniform(1.6, 2.6))); ok(*p) and tree(*p, rnd.uniform(6, 10.5), rnd.choice([0, 1, 2, 3, 0, 1, 4]), 6)
        s += rnd.uniform(8, 12)
def scatter(poly, per, lo, hi, kinds, gap):
    for q in parts(poly):
        x0, y0, x1, y1 = q.bounds; shapely.prepare(q)
        for _ in range(int((x1 - x0) * (y1 - y0) / per)):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            if q.contains(Point(x, y)) and ok(x, y, 1.6): k = rnd.choice(kinds); tree(x, y, rnd.uniform(lo, hi) * (.28 if k in (5, 7) else .55 if k == 6 else 1), k, gap, k not in (5, 7))
gp = GRASS.difference(PITCH); scatter(gp.intersection(WOOD), 26, 10, 17, [0, 1, 2, 3, 3], 3.2); scatter(gp.intersection(PARK).difference(WOOD), 100, 8, 15, [0, 1, 2, 3, 0, 1, 4, 5], 5); scatter(gp.difference(PARK).difference(WOOD), 130, 6, 13, [0, 1, 2, 3, 4, 5, 6, 5], 5); scatter(WATER.buffer(5).difference(WATER.buffer(1.5)).intersection(N), 24, 6, 9, [4, 7, 7, 5, 0], 2)
far = W.buffer(260).difference(W); 
for _ in range(2600):
    x, y = rnd.uniform(-1000, 1500), rnd.uniform(-1700, 900)
    if far.contains(Point(x, y)): trees.append((x, y, float(H(x, y)) - .3, rnd.uniform(9, 19), rnd.choice([0, 1, 2, 3]), rnd.uniform(.7, 1)))
print('trees', len(trees))
SIG = [(x, y, b, 0) for x, y, b, k in lay['sig']]
for x, y, b, k in lay['sig']: CIR.append((x, y, .12))
SG = []   # signal heads for the runtime: x,y,z,dirx,diry (facing), new only get poles
for a in ways:
    if a['c'] > 5 or not a['ow']: continue
    for s in sigs:
        if a['g'].distance(Point(s)) < .5:
            u = a['g'].project(Point(s)); p, an = along(a['g'], u, 0); h = (p[0], p[1], an, a['w'])
            if any(math.hypot(h[0] - q[0], h[1] - q[1]) < 1 for q in SG): continue
            SG.append(h)
sigout = []
for x, y, an, w in SG:
    q = (x - math.sin(an) * (w / 2 + .6), y + math.cos(an) * (w / 2 + .6)); z = float(H(*q)); d = (math.sin(an), -math.cos(an)); arm = min(5, w * .62); newp = N.contains(Point(q)); sigout.append((x, y, an, w, *[q[0] + d[0] * arm, q[1] + d[1] * arm, z + 5.5], q[0], q[1], z + 2.7))
    tube([(*q, z), (*q, z + 4.6), (q[0] + d[0] * .5, q[1] + d[1] * .5, z + 5.7), (q[0] + d[0] * 1.4, q[1] + d[1] * 1.4, z + 6.2), (q[0] + d[0] * arm, q[1] + d[1] * arm, z + 6.3)], [.11, .1, .09, .08, .07], (143, 146, 148, 0)); CIR.append((*q, .15))
    for hx, hy, hz in ((q[0] + d[0] * arm, q[1] + d[1] * arm, z + 5.5), (*q, z + 2.7)): C.box(hx, hy, hz, .1, .19, .55, an, 0, 0, (22, 24, 24, 0), True)
# street name plates
used = []
for a in ways:
    if not a['name'] or a['c'] > 5: continue
    for s in (8, a['g'].length - 8):
        if a['g'].length < 30: continue
        p, an = along(a['g'], s, a['w'] / 2 + 1.3)
        if not W.contains(Point(p)) or not free(*p) or any(math.hypot(p[0] - q[0], p[1] - q[1]) < (70 if q[2] == a['name'] else 14) for q in used): continue
        used.append((*p, a['name'])); z = float(H(*p)) + KH; i = signid(a['name']); f = (math.sin(an), -math.cos(an)); C.box(*p, z + 1.3, .035, .035, 1.3, 0, 0, 0, (150, 152, 154, 0)); 
        c_, s_ = math.cos(an), math.sin(an); hw = .95; q = lambda u, v, o: (p[0] - s_ * u + c_ * o, p[1] + c_ * u + s_ * o, z + v)
        for sg in (1, -1): C.quad(q(hw * sg, 2.15, -.03 * sg), q(-hw * sg, 2.15, -.03 * sg), q(-hw * sg, 2.6, -.03 * sg), q(hw * sg, 2.6, -.03 * sg), i, 6)
print('name plates', len(used))
# ---- edge of the playable area: guard rail, water barriers across each closed road
ring = list(R.exterior.segmentize(3).coords); closed = signid('JALAN DITUTUP'); cl = 0; BL = BLD.buffer(.3); shapely.prepare(BL)
for i, (a, b) in enumerate(zip(ring, ring[1:])):
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); SEG.append((*a, *b)); an = math.atan2(b[1] - a[1], b[0] - a[0]); l = math.dist(a, b) / 2; z = float(H(*m))
    if BL.contains(Point(m)) or HERO.contains(Point(m)): continue
    if AALL.contains(Point(m)):
        for s in (-.5, .5): q = (m[0] + math.cos(an) * l * s, m[1] + math.sin(an) * l * s); cl += 1; cc = (214, 62, 32, 90) if cl & 1 else (232, 232, 226, 90); C.box(*q, z + .16, l * .49, .26, .16, an, 0, 0, cc); C.box(*q, z + .58, l * .48, .13, .3, an, 0, 0, cc)
        if cl % 8 == 2: 
            inn = (-math.sin(an), math.cos(an)) if R.contains(Point(m[0] - math.sin(an) * 2, m[1] + math.cos(an) * 2)) else (math.sin(an), -math.cos(an)); r_ = (-inn[1], inn[0]); f = lambda u, v: (m[0] + r_[0] * -u + inn[0] * .3, m[1] + r_[1] * -u + inn[1] * .3, z + v); C.quad(f(1.4, .95), f(-1.4, .95), f(-1.4, 1.65), f(1.4, 1.65), closed, 6)
    else:
        z += KH; C.box(*m, z + .62, l + .02, .035, .15, an, 0, 0, (150, 154, 156, 0), True); C.box(*a, z + .35, .06, .06, .42, an, 0, 0, (120, 122, 124, 0))
        if i % 3 == 0: C.box(*m, z + .82, .03, .05, .05, an, 0, 7, (255, 120, 20, 0))
# ---- surface raster (0.5 m), glow map (1 m), graph
SNX, SNY = NX * 4 - 4, NY * 4 - 4; surf = np.full((SNY, SNX), 3, 'u1'); f = lambda P, v, a: raster(P, X0, Y0, .5, SNX, SNY, v, a); surf = f([WALK, PAD, PTH], 2, surf); surf = f([Ag], 0, surf)
for k, v in (('t_grass', 3), ('t_walk', 2), ('t_pave', 2), ('t_brick', 1), ('t_conc', 1), ('t_asphalt', 0)): surf = f([Polygon(t).buffer(.02) for t in g0[k]], v, surf)
if miss.area: surf = f([miss], 5, surf)
surf = f([p for p, _ in lakez], 4, surf); 
GS = 1; gnx, gny = (NX - 1) * 2, (NY - 1) * 2; glow = np.zeros((gny, gnx, 3), 'f4')
for x, y, r, *c in glows:
    i, j, q = int(x - X0), int(y - Y0), int(r * 3.2); x0, x1, y0, y1 = max(0, i - q), min(gnx, i + q), max(0, j - q), min(gny, j + q)
    if x1 <= x0 or y1 <= y0: continue
    yy, xx = np.mgrid[y0:y1, x0:x1]; d2 = ((xx + .5 + X0 - x) ** 2 + (yy + .5 + Y0 - y) ** 2) / (r * r); k = np.clip(1 - d2 / 9.5, 0, 1) ** 2 / (1 + d2 * 2.2) ** 1.5; glow[y0:y1, x0:x1] += k[..., None] * np.array(c)
ao = 1 - .55 * ndi.gaussian_filter((raster([BALL], X0, Y0, 1, gnx, gny) > 0).astype('f4'), 2.2); print('glow max', glow.max(), np.percentile(glow, 99)); enc = np.clip(np.sqrt(glow / 3), 0, 1); Image.fromarray((np.dstack([enc, ao]) * 255).astype('u1'), 'RGBA').save(OUT + '../tex/glow.png', optimize=False)
nodes, nid, edges = [], {}, []
def nd(p):
    k = key(p)
    if k not in nid: nid[k] = len(nodes); nodes.append(p)
    return nid[k]
Rg = R.buffer(-3); shapely.prepare(Rg); names = ['']
use = collections.Counter(); 
for a in ways:
    for i, p in enumerate(a['P']): use[key(p)] += 1 + (i in (0, len(a['P']) - 1))
for a in ways:
    if a['name'] not in names: names.append(a['name'])
    cur = []
    def flush():
        global cur
        if len(cur) > 1: edges.append([nd(cur[0]), nd(cur[-1]), int(a['ow']), a['ln'], round(a['w'], 2), a['c'], names.index(a['name']), [round(v, 2) for p in cur for v in (p[0], -p[1])]])
        cur = []
    for i, p in enumerate(a['P']):
        if not Rg.contains(Point(p)):
            if cur:   # run up to the fence
                q = LineString([cur[-1], p]).intersection(Rg.boundary); q = q.geoms[0] if hasattr(q, 'geoms') and len(q.geoms) else q
                if q.geom_type == 'Point' and q.distance(Point(cur[-1])) > 1: cur.append((q.x, q.y))
            flush(); continue
        if not cur and i: 
            q = LineString([a['P'][i - 1], p]).intersection(Rg.boundary); q = q.geoms[-1] if hasattr(q, 'geoms') and len(q.geoms) else q
            if q.geom_type == 'Point' and q.distance(Point(p)) > 1: cur = [(q.x, q.y)]
        cur.append(p)
        if use[key(p)] > 1 and len(cur) > 1: flush(); cur = [p]
    flush()
print('graph', len(nodes), len(edges), 'road km inside', round(sum(LineString(np.array(e[7]).reshape(-1, 2)).length for e in edges if e[5] < 8) / 1000, 2))
tot = ROAD.intersection(R).area; insideways = [a for a in ways if a['c'] < 8 and a['g'].intersects(R)]; cov = AALL.union(miss).buffer(1.5); shapely.prepare(cov); lens = [(a['g'].intersection(R).length, a['g'].intersection(R).intersection(cov).length, a['name'], a['c']) for a in insideways]; print('ways touching the play area', len(insideways), 'road length', round(sum(l[0] for l in lens)), 'surfaced', round(sum(l[1] for l in lens)), 'missing', [(round(l[0]-l[1]), l[2], l[3]) for l in lens if l[0]-l[1] > 8])
# ---- write chunks
CH = 96
def write(buf, name):
    P = np.concatenate([v[0] for v in buf.v]); Nn = np.concatenate([v[1] for v in buf.v]); U = np.concatenate([v[2] for v in buf.v]); L = np.concatenate([v[3] for v in buf.v]); Kd = np.concatenate([v[4] for v in buf.v]); Cc = np.concatenate([v[5] for v in buf.v]); Bs = np.concatenate([v[6] for v in buf.v]); F = np.concatenate(buf.f)
    print(name, 'verts', len(P), 'tris', len(F), 'uv', U.min(0), U.max(0)); ctr = P[F].mean(1); cid = np.floor(ctr[:, 0] / CH).astype(int) * 1000 + np.floor(ctr[:, 1] / CH).astype(int); order = np.argsort(cid, kind='stable'); F = F[order]; cid = cid[order]; st = np.r_[0, np.where(np.diff(cid))[0] + 1, len(cid)]; vb, ib, meta, vo, io = [], [], [], 0, 0
    for a, b in zip(st, st[1:]):
        f = F[a:b]; u, ix = np.unique(f, return_inverse=True); p = P[u]; c = np.array([(p[:, 0].min() + p[:, 0].max()) / 2, (p[:, 1].min() + p[:, 1].max()) / 2]).round(1); rec = np.zeros(len(u), dtype=[('p', 'i2', 4), ('n', 'i1', 4), ('uv', 'i2', 2), ('c', 'u1', 4), ('m', 'u1', 4)])
        q = np.clip(np.c_[(p[:, 0] - c[0]) * 200, p[:, 2] * 150, -(p[:, 1] - c[1]) * 200, Bs[u] * 150], -32767, 32767); rec['p'] = q.round(); nn = Nn[u]; rec['n'][:, :3] = np.clip(np.c_[nn[:, 0], nn[:, 2], -nn[:, 1]] * 127, -127, 127).round(); rec['uv'] = np.clip(U[u] * 512, -32767, 32767).round(); rec['c'] = Cc[u]; rec['m'][:, 0] = L[u]; rec['m'][:, 1] = Kd[u]
        vb.append(b''.join(rec[k].tobytes() for k in ('p', 'n', 'uv', 'c', 'm'))); ib.append(ix.astype('u4').tobytes()); meta.append([float(c[0]), float(-c[1]), len(u), len(f) * 3, round(float(p[:, 2].min()), 1), round(float(p[:, 2].max()), 1), round(float(np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]).max()), 1)])
    open(OUT + name + '.bin', 'wb').write(gzip.compress(b''.join(vb) + b''.join(ib), 6)); return meta
meta = dict(ground=write(G, 'ground'), city=write(C, 'city'))
gz = lambda n, a: open(OUT + n + '.bin', 'wb').write(gzip.compress(a.tobytes(), 6))
gz('height', (Zg * 200).round().astype('i2')); gz('surf', surf); gz('seg', np.array([(a, -b, c, -d) for a, b, c, d in SEG], 'f4')); gz('cir', np.array([(x, -y, r) for x, y, r in CIR], 'f4')); gz('trees', np.array([(x, z, -y, s, k, c) for x, y, z, s, k, c in trees], 'f4'))
meta.update(x0=X0, y0=Y0, nx=NX, ny=NY, tex=TEX, nsign=len(SIGNS) + len(CUSTOM), lamps=[[round(x, 2), round(z, 2), round(-y, 2), round(h, 1)] for x, y, z, h in LAMP], bays=[[round(x, 2), round(-y, 2), round(-a, 3), n] for x, y, a, w, n in bays if Rg.contains(Point(x, y))], sig=[[round(v, 2) for v in (x, -y, -an, w, ax, az, -ay, qx, qz, -qy)] for x, y, an, w, ax, ay, az, qx, qy, qz in sigout], nodes=[[round(p[0], 2), round(-p[1], 2)] for p in nodes], edges=edges, names=names, border=[[round(x, 1), round(-y, 1)] for x, y in R.exterior.simplify(1).coords], lakes=[[[round(x, 1), round(-y, 1)] for x, y in p.exterior.simplify(1.5).coords] for p, _ in lakez])
json.dump(meta, open(OUT + 'meta.json', 'w'), separators=(',', ':')); json.dump(dict(signs=SIGNS, custom=list(CUSTOM)), open(HERE + '/src/signs.json', 'w')); print('segments', len(SEG), 'circles', len(CIR))
s = 0; [print(f, os.path.getsize(OUT + f) // 1024, 'KB') for f in os.listdir(OUT)]
# proof picture
V = Image.fromarray(np.array([[70, 70, 74], [150, 90, 80], [185, 185, 180], [120, 160, 90], [80, 170, 210], [90, 90, 120]], 'u1')[surf][::-1]).resize((SNX // 3, SNY // 3), 1); d = ImageDraw.Draw(V); w = lambda x, y: ((x - X0) * 2 / 3, (SNY / 2 + Y0 - y) * 2 / 3)
for b in bl: d.polygon([w(*p) for p in b['p'].exterior.coords], fill=(214, 190, 150))
for l in lay['lots']:
    if l['hero']: d.polygon([w(*p) for p in l['pts']], fill=(230, 150, 90))
for a in ways: d.line([w(*p) for p in a['P']], fill=(255, 255, 0) if a['c'] < 8 else (255, 255, 255))
d.line([w(*p) for p in B.exterior.coords], fill=(255, 0, 0), width=4); d.line([w(*p) for p in R.exterior.coords], fill=(255, 0, 255), width=2); V.save(HERE + '/src/proof.png')
