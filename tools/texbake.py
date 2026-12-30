# Packs every surface, facade and shop sign into numbered webp layers.
import json, os, random, math, sys
import numpy as np, scipy.ndimage as ndi
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); OLD = 'C:/Users/User/AI APP/ac_dwitasik_v2/tex/'; O = H + '/../tex/'; os.makedirs(O + 'a', exist_ok=True); os.makedirs(O + 's', exist_ok=True)
meta = json.load(open(H + '/../data/meta.json')); N = 1024; rs = np.random.default_rng(3)
def noise(sc, amp, seed): r = np.random.default_rng(seed); n = ndi.zoom(r.normal(0, 1, (N // sc + 3,) * 2), sc, order=1)[:N, :N]; return n[..., None] * amp
def facade(name):
    S = Image.new('RGB', (N, N)); d = ImageDraw.Draw(S); M = Image.new('L', (N, N), 255); m = ImageDraw.Draw(M); R = lambda x0, y0, x1, y1, c, w=0: (d.rectangle([x0 * N, (1 - y1) * N, x1 * N, (1 - y0) * N], fill=c), w and m.rectangle([x0 * N, (1 - y1) * N, x1 * N, (1 - y0) * N], fill=140), None)[2]
    wall, dk, fr, gl = (222, 220, 214), (120, 120, 118), (196, 200, 200), (46, 58, 66)
    def win(x0, y0, x1, y1, n=2, bars=True):
        R(x0 - .015, y0 - .02, x1 + .015, y1 + .02, fr); w = (x1 - x0) / n
        for i in range(n): R(x0 + i * w + .006, y0, x0 + (i + 1) * w - .006, y1, gl, 1)
        if bars: [R(x0, y, x1, y + .006, (150, 154, 154)) for y in np.linspace(y0, y1, 7)[1:-1]]
        R(x0 - .03, y0 - .05, x1 + .03, y0 - .02, (170, 168, 162))
    R(0, 0, 1, 1, wall)
    if name == 'F_flat': win(.10, .34, .52, .80, 3); win(.68, .52, .84, .80, 1); R(.64, .16, .90, .36, (150, 152, 152)); [R(.65, y, .89, y + .012, (100, 102, 102)) for y in np.linspace(.18, .33, 7)]; R(0, 0, 1, .03, dk); R(.96, 0, .975, 1, (176, 174, 168))
    elif name == 'F_condo':
        R(.05, .05, .66, .86, (110, 108, 104)); R(.08, .05, .63, .80, (74, 80, 84)); 
        for i in range(3): R(.09 + i * .18, .06, .26 + i * .18, .79, gl, 1)
        [R(x, .03, x + .008, .36, (190, 192, 194)) for x in np.linspace(.03, .67, 22)]; R(.02, .35, .69, .385, (206, 208, 210)); win(.76, .40, .94, .78, 1, False); R(0, 0, 1, .035, (186, 184, 178))
    elif name == 'F_corr': R(0, .33, 1, .90, (96, 94, 90)); R(.10, .33, .30, .80, (112, 76, 52)); win(.42, .46, .82, .78, 3); R(0, 0, 1, .36, wall); R(0, .34, 1, .37, (170, 170, 166)); R(0, .0, 1, .02, dk); R(.95, .33, 1, 1, (206, 204, 198)); R(.60, .90, .72, .915, (250, 246, 230), 1)
    elif name == 'F_office': R(0, .28, 1, .84, (54, 62, 68)); [R(i / 3 + .012, .30, (i + 1) / 3 - .012, .82, gl, 1) for i in range(3)]; R(0, .84, 1, .87, (164, 166, 166)); R(0, .25, 1, .28, (150, 152, 152)); R(0, 0, 1, .02, (190, 190, 186))
    elif name == 'F_school': R(0, .30, 1, .86, (128, 124, 114)); win(.08, .46, .62, .80, 5, False); R(.72, .30, .90, .78, (52, 88, 120)); R(0, 0, 1, .30, (214, 196, 128)); [R(x, .04, x + .02, .26, (168, 150, 92)) for x in np.linspace(.03, .95, 14)]; R(0, .29, 1, .325, (238, 236, 228)); R(.955, 0, 1, 1, (238, 236, 228))
    elif name == 'F_house':
        win(.10, .62, .44, .86, 3); win(.58, .62, .88, .86, 3); R(0, .50, 1, .525, (184, 180, 172)); R(.08, .02, .58, .37, (70, 60, 52)); [R(.09 + i * .122, .03, .20 + i * .122, .36, gl, 1) for i in range(4)]; [R(x, .02, x + .005, .37, (30, 30, 30)) for x in np.linspace(.08, .58, 20)]; win(.68, .16, .90, .34, 2); R(0, 0, 1, .02, dk)
    elif name == 'F_shopup': 
        R(.03, .26, .66, .80, (180, 184, 184)); [R(.04 + i * .124, .28, .152 + i * .124, .62, gl, 1) for i in range(5)]; [R(.04 + i * .124, .645, .152 + i * .124, .78, gl, 1) for i in range(5)]; R(.72, .08, .95, .90, (128, 132, 132)); [R(.73, y, .94, y + .012, (84, 88, 88)) for y in np.linspace(.10, .87, 26)]; R(0, 0, 1, .05, (178, 176, 170)); R(.985, 0, 1, 1, (190, 188, 182))
    elif name == 'F_shop':
        R(0, 0, 1, 1, (184, 182, 176)); R(.05, .02, .95, .92, (40, 40, 42)); [R(.06 + i * .22, .03, .272 + i * .22, .80, (92, 100, 102), 1) for i in range(4)]; R(.06, .82, .94, .90, (150, 152, 150), 1); r = random.Random(4)
        for i in range(60): x, y = r.uniform(.07, .90), r.choice([.12, .26, .40, .54]); R(x, y, x + .022, y + r.uniform(.05, .11), tuple(r.randrange(60, 235) for _ in range(3)), 1)
        R(.49, .03, .51, .80, (150, 154, 156))
    elif name == 'F_arch':
        d.pieslice([.18 * N, .12 * N, .82 * N, .76 * N], 180, 360, fill=(54, 84, 78)); m.pieslice([.18 * N, .12 * N, .82 * N, .76 * N], 180, 360, fill=140); R(.18, .06, .82, .57, (54, 84, 78), 1); [R(x, .06, x + .02, .84, (206, 206, 196)) for x in (.34, .49, .64)]; R(0, .93, 1, .97, (190, 160, 70)); R(0, 0, 1, .05, (150, 148, 142))
    elif name == 'F_tile': [R(x, 0, x + .02, 1, (176, 180, 184)) for x in np.linspace(0, .98, 26)]; win(.2, .62, .8, .80, 4, False)
    S = S.filter(ImageFilter.GaussianBlur(.8)); a = np.array(S).astype('f4'); a *= 1 + noise(8, .02, 5) + noise(90, .035, 6); st = ndi.gaussian_filter1d(rs.normal(0, 1, (N, N)), 90, axis=0); a *= 1 + st[..., None] * .35 * .1; return np.dstack([np.clip(a, 0, 255), np.array(M)]).astype('u1')
def layer(i):
    t = meta['tex'][i]
    if t == 'white': a = np.clip(245 + noise(16, 4, 1) + noise(128, 4, 2), 0, 255).repeat(3, 2); a = np.dstack([a, np.full((N, N), 255)]).astype('u1')
    elif t == 'water': a = np.zeros((N, N, 4), 'u1'); a[:] = (22, 34, 32, 255)
    elif t.startswith('F_'): a = facade(t)
    else:
        f = Image.open(OLD + t + '.png').convert('RGBA'); a = np.array(f.resize((N, N), Image.LANCZOS)); 
        if t in ('yl', 'wl'): r = a[..., :3].astype(float); k = np.clip((r[..., 0] - r[..., 2] - 40) / 60, 0, 1) if t == 'yl' else np.clip((r.mean(-1) - 140) / 45, 0, 1); a[..., 3] = (55 + 200 * k); a[..., :3] = (214, 158, 34) if t == 'yl' else (222, 222, 214)
        elif t not in ('mh', 'grate'): a[..., 3] = 255
    Image.fromarray(a, 'RGBA').save(f'{O}a/{i}.webp', quality=88, method=3)
def sign(j):
    i, n = j; W, Hh = 512, 128
    if i < ns: f = Image.open(OLD + n + '.png').convert('RGB').resize((W, Hh), Image.LANCZOS)
    else:
        red = n == 'JALAN DITUTUP'; f = Image.new('RGB', (W, Hh), (196, 30, 24) if red else (10, 62, 140)); d = ImageDraw.Draw(f); d.rounded_rectangle([5, 5, W - 6, Hh - 6], 12, outline=(244, 244, 240), width=4); s = 70
        while True:
            ft = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', s); b = d.textbbox((0, 0), n, font=ft)
            if b[2] - b[0] < W - 40: break
            s -= 3
        d.text((W / 2, Hh / 2), n, font=ft, fill=(248, 248, 244), anchor='mm')
    f.save(f'{O}s/{i}.webp', quality=88, method=3)
sg = json.load(open(H + '/src/signs.json')); ns = len(sg['signs'])
with ThreadPoolExecutor(6) as ex: list(ex.map(layer, range(len(meta['tex'])))); list(ex.map(sign, enumerate(sg['signs'] + sg['custom'])))
I = Image.new('RGB', (1500, 600)); [I.paste(Image.open(f"{O}a/{meta['tex'].index(t)}.webp").convert('RGB').resize((296, 296)), (300 * (k % 5), 300 * (k // 5))) for k, t in enumerate([t for t in meta['tex'] if t[:2] == 'F_'][:10])]; I.save(H + '/src/facades.png')
for d_ in 'as': print(d_, len(os.listdir(O + d_)), sum(os.path.getsize(O + d_ + '/' + f) for f in os.listdir(O + d_)) // 1024, 'KB')
