"""Cut steady engine loops out of recorded rev sweeps: follow the pitch, straighten it, and crossfade the ends.
usage: mkloops.py <folder with source wavs> <output folder>"""
import sys, json, subprocess, os, numpy as np
from scipy.io import wavfile
from scipy.ndimage import median_filter, gaussian_filter1d
SRC, OUT = sys.argv[1:3]; R = 44100
# class: [(file, t0, t1, partial to follow in Hz (0 = leave alone), firing frequency this loop stands for)]
E = {
 'kereta': [('eng_kereta_2', .25, 1.7, 0, 40), ('krt3', .72, 1.85, 88, 44), ('eng_kereta_2', 2.4, 3.7, 77, 77), ('eng_kereta_2', 5.6, 7.1, 95, 95), ('eng_kereta_1', 3.9, 5.0, 149, 149), ('eng_kereta_1', 5.0, 6.3, 178, 178)],
 'turbo': [('eng_turbo_1', .3, 1.6, 0, 40), ('krt3', .72, 1.85, 88, 44), ('eng_kereta_2', 2.4, 3.7, 77, 77), ('tsw1', 1.1, 2.2, 105, 105), ('tsw2', 4.4, 5.8, 132, 132), ('eng_kereta_1', 5.0, 6.3, 178, 178)],
 'diesel': [('eng_diesel_2', .3, 2.7, 0, 25), ('dsl1', .02, .95, 86, 43), ('dsl2', 7.95, 9.9, 140, 70), ('dsl3', .1, 3.35, 97, 97), ('dsl4', .1, 5.9, 129, 129)],
 'besar': [('eng_besar_1', .3, 3.0, 0, 30), ('eng_besar_1', 5.6, 6.7, 95, 95), ('eng_besar_1', 4.1, 5.3, 111, 111)],
 'motor': [('msw2', .4, 2.2, 0, 16), ('mlow1', 1.7, 3.1, 0, 18.8), ('eng_motor_1', 5.3, 6.4, 124, 41.5), ('msw2', 4.9, 5.55, 148, 49.5), ('mhi1', .3, 4.6, 107, 53.5)],
 'skuter': [('eng_skuter_1', .3, 3.4, 0, 14), ('mlow2', 5.6, 7.1, 0, 21), ('eng_skuter_1', 6.15, 6.9, 94, 47.5), ('eng_skuter_2', 2.5, 4.7, 120, 60.2)],
}
FX = {'skid': [('sk2', .55, 2.35), ('sk3', 3.05, 4.25)], 'wetroll': [('wetroll', .1, 3.6)], 'rain': [('rain', .2, 11.8)], 'siren': [('siren', .22, 7.35)]}
ONE = {'crash1': .75, 'crash2': .8, 'crash3': .75, 'bump1': .7, 'bump2': .7, 'bump3': .7, 'horn_car': .6, 'horn_bike': .5, 'horn_big': .6, 'airbrake': .55, 'bov': .5, 'start': .5}
os.makedirs(OUT, exist_ok=True)
rd = lambda n: wavfile.read(f'{SRC}/{n}.wav')[1].astype(float) / 32768
def track(x, p):
    n, h, N = int(.12 * R), int(.01 * R), 1 << 16; w = np.hanning(n); y = np.pad(x, n // 2); o = []; c = None
    # start in the middle where the given pitch is right, then walk both ways
    F = [np.abs(np.fft.rfft(y[i:i + n] * w, N)) for i in range(0, len(x), h)]; df = R / N; m = len(F) // 2
    def pk(s, q, k): a, b = int(q * (1 - k) / df), int(q * (1 + k) / df) + 1; return (a + int(np.argmax(s[a:b]))) * df
    f = np.zeros(len(F)); f[m] = pk(F[m], p, .14)
    for r in (range(m + 1, len(F)), range(m - 1, -1, -1)):
        q = f[m]
        for i in r: q = f[i] = pk(F[i], q, .035)
    return gaussian_filter1d(median_filter(f, 7), 4), h
def flat(x):
    e = np.sqrt(gaussian_filter1d(x * x, .06 * R, mode='nearest')); return x / np.maximum(e, e.max() * .08)
def loop(x, fade):
    n = int(fade * R); best = (-2, 0)                       # line the tail up with the head so the join keeps its beat
    for s in range(0, min(int(.09 * R), len(x) // 4), 4):
        a, b = x[:n], x[len(x) - n - s:len(x) - s]; c = a @ b / np.sqrt((a @ a) * (b @ b) + 1e-9)
        if c > best[0]: best = (c, s)
    c, s = best; e = len(x) - s; t = np.linspace(0, 1, n); g = np.cos(t * np.pi / 2), np.sin(t * np.pi / 2)
    if c > .5: g = 1 - t, t
    y = x[:e - n].copy(); y[:n] = x[:n] * g[1] + x[e - n:e] * g[0]; return y, c
def save(n, y):
    p = f'{OUT}/{n}'; wavfile.write(p + '.wav', R, (np.clip(y, -1, 1) * 32767).astype('int16'))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p + '.wav', '-map_metadata', '-1', p + '.flac'], check=True); os.remove(p + '.wav')
M = {}
for k, L in E.items():
    M[k] = []
    for i, (n, a, b, p, f) in enumerate(L):
        x = rd(n)[int(a * R):int(b * R)]; dev = 0
        if p:
            q, h = track(x, p); q = np.interp(np.arange(len(x)), np.arange(len(q)) * h, q); ref = np.median(q); dev = q.max() / q.min(); f = f * ref / p
            ph = np.cumsum(q / ref); x = np.interp(np.arange(0, ph[-1]), ph, x)
        y, c = loop(flat(x), .16 if len(x) < 1.2 * R else .3); y *= .16 / y.std(); y = np.tanh(y * 1.1) / 1.1
        save(f'{k}{i}', y); M[k].append([f'{k}{i}', round(float(f), 1)]); print(f'{k}{i} {n} {len(y)/R:.2f}s label {f:.1f}Hz bend x{dev:.2f} join {c:.2f}')
for k, L in FX.items():
    x = None
    for n, a, b in L:
        s = rd(n)[int(a * R):int(b * R)]; s = flat(s) if k == 'skid' else s / s.std()
        if x is None: x = s
        else: m = int(.15 * R); t = np.linspace(0, np.pi / 2, m); x = np.concatenate([x[:-m], x[-m:] * np.cos(t) + s[:m] * np.sin(t), s[m:]])
    y, c = loop(x, .25); save(k, y * .12 / y.std()); print(k, round(len(y) / R, 2), 's join', round(c, 2))
for k, g in ONE.items():
    x = rd(k); e = np.abs(x); on = max(0, int(np.argmax(e > e.max() * .06)) - 200); last = len(e) - int(np.argmax(e[::-1] > e.max() * .01)); x = x[on:last]; m = min(len(x) // 4, 1500); x[-m:] *= np.linspace(1, 0, m); save(k, x * g / np.abs(x).max())
json.dump(M, open(f'{OUT}/loops.json', 'w'))
