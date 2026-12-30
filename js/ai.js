// Everyone else on the road: traffic that follows lanes and lights, and drivers (racers, police, thieves) that use the same physics as the player.
import * as THREE from '../vendor/three.module.js';
import { Car, walls, clash } from './physics.js';
import { SPECS } from './specs.js';
import { makeVehicle } from './vehicles.js';
const clamp = (x, a, b) => x < a ? a : x > b ? b : x, wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), R = Math.random, pick = a => a[R() * a.length | 0];
const MIX = ['myvi', 'myvi', 'myvi', 'axia', 'axia', 'bezza', 'bezza', 'saga', 'saga', 'saga', 's70', 'x50', 'city', 'city', 'civic', 'vios', 'vios', 'hilux', 'hiace', 'dmax', 'y15', 'y15', 'lc135', 'lc135', 'nvx', 'h180', 'z350e', 'z368g', 'jetx', 'karisma', 'elegan', 'elf', 'elf', 'fvr', 'citybus', 'coach'];
const COL = ['#e8e8e4', '#c8ccd0', '#8a8f94', '#14161a', '#7d0f14', '#1b3f78', '#4a5a4a', '#b9b2a2'];

// signal groups: signs near each other form a junction; opposite approaches share a phase
export class Signals {
  constructor(city, scene) {
    this.g = []; for (const s of city.meta.sig) { const q = { x: s[0], z: s[1], yaw: s[2], s }; let g = this.g.find(g => Math.hypot(g.x - q.x, g.z - q.z) < 55); if (!g) this.g.push(g = { x: q.x, z: q.z, a: [], t: R() * 20 }); g.a.push(q); g.x = g.a.reduce((n, p) => n + p.x, 0) / g.a.length; g.z = g.a.reduce((n, p) => n + p.z, 0) / g.a.length; }
    // attach each incoming road edge that ends inside the junction to a phase by its heading
    for (const g of this.g) { g.in = []; for (const e of city.edges) if (e.core && e.c < 6) { const n = city.nodes[e.b], a = city.nodes[e.a]; if (Math.hypot(n.x - g.x, n.z - g.z) < 34 && Math.hypot(a.x - g.x, a.z - g.z) > 34) { const y = city.at(e, e.len - 1).yaw; g.in.push(e); e.sig = g; g.y0 ??= y; e.ph = Math.abs(Math.cos(y - g.y0)) > .7 ? 0 : 1; } } g.two = g.in.some(e => e.ph === 1) && g.in.some(e => e.ph === 0); }
    this.g.forEach(g => g.a.forEach(q => { let b = null, bd = 1e9; for (const e of g.in) { const p = city.at(e, e.len - 1), d = Math.hypot(p.x - q.x, p.z - q.z); if (d < bd) { bd = d; b = e; } } q.e = b; q.yaw = b ? city.at(b, b.len - 1).yaw : 0; }));
  }
  step(dt) { for (const g of this.g) g.t = (g.t + dt) % 34; }
  // 0 green 1 amber 2 red
  state(e) { const g = e.sig; if (!g || !g.two) return 0; const t = (g.t + e.ph * 17) % 34; return t < 13 ? 0 : t < 15.5 ? 1 : 2; }
  draw(ren, cam) { for (const g of this.g) { if (Math.hypot(g.x - cam.x, g.z - cam.z) > 260) continue; for (const q of g.a) { const st = q.e ? this.state(q.e) : 0, s = q.s, y = s[5], c = st === 0 ? [.1, 3.2, 1.2] : st === 1 ? [3.6, 1.9, .1] : [4, .14, .08], dy = st === 0 ? -.32 : st === 1 ? 0 : .32, b = -Math.cos(q.yaw) * .26, d = -Math.sin(q.yaw) * .26; ren.light(s[4] + b, y + dy, s[6] + d, .34, ...c, y - 5.6); ren.light(s[7] + b, s[8] + dy, s[9] + d, .34, ...c, y - 5.6); } } }
}

// visuals + physical body for any moving vehicle
export class Mover {
  constructor(game, id, col, o = {}) { this.g = game; this.id = id; this.c = new Car(SPECS[id]); this.v = makeVehicle(id, col, o); this.o = o; this.lean = 0; this.pit = 0; this.rol = 0; this.y = 0; this.spin = 0; this.ind = 0; this.brakeL = 0; this.tyaw = 0; this.lit = 1; game.ren.scene.add(this.v.root); if (this.v.trailer) game.ren.scene.add(this.v.trailer); this.hp = 1; }
  place(x, z, yaw, v = 0) { this.c.reset(x, z, yaw, v); this.y = this.g.city.G(x, z); this.vy = 0; this.tyaw = yaw; this.sync(0, 1); }
  free() { this.g.ren.scene.remove(this.v.root); if (this.v.trailer) this.g.ren.scene.remove(this.v.trailer); this.v.mats.forEach(m => m.dispose()); this.dead = true; }
  env() { const C = this.g.city, c = this.c, e = 1.6, s = C.S(c.x, c.z), gx = (C.H(c.x - e, c.z) - C.H(c.x + e, c.z)) / (2 * e) * 9.81, gz = (C.H(c.x, c.z - e) - C.H(c.x, c.z + e)) / (2 * e) * 9.81; this.surf = s; const soft = c.c.shape === 'adv' || c.c.shape === 'husky' || c.c.type === 'kereta' && c.c.drive === 'RWD' ? .8 : .62; return { mu: this.g.ren.m.mu * (s === 3 ? soft : s === 4 ? .35 : 1), gx, gz, roll: s === 3 ? 3.5 : s === 4 ? 16 : 1 }; }
  sync(dt, snap) {
    const C = this.g.city, c = this.c, V = this.v, L = c.c.a + c.c.b, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), hf = C.G(c.x + cy * L / 2, c.z + sy * L / 2), hr = C.G(c.x - cy * L / 2, c.z - sy * L / 2), w = c.c.hw * .85, hl = C.G(c.x + sy * w, c.z - cy * w), hrr = C.G(c.x - sy * w, c.z + cy * w), ty = (hf + hr) / 2, k = snap ? 1 : 1 - Math.exp(-dt * 16);
    const py = this.y; this.y += (ty - this.y) * k; this.bump = dt ? Math.abs(this.y - py) / dt : 0; const gp = Math.atan2(hf - hr, L), gr = V.bike ? 0 : Math.atan2(hl - hrr, w * 2); this.gp = (this.gp || 0) + (gp - (this.gp || 0)) * k; this.gr = (this.gr || 0) + (gr - (this.gr || 0)) * k;
    const h = c.c.h, soft = V.heavy ? .010 : .0075; this.pit += (clamp(-c.ax * soft, -.06, .06) - this.pit) * (snap ? 1 : Math.min(1, dt * 7)); this.rol += (clamp(c.ay * soft * (h > .6 ? 1.4 : 1), -.09, .09) - this.rol) * (snap ? 1 : Math.min(1, dt * 6));
    const r = V.root; r.position.set(c.x, this.y, c.z); r.rotation.set(0, 0, 0); r.rotation.order = 'YXZ'; r.rotation.y = -c.yaw - Math.PI / 2; r.rotation.x = this.gp; r.rotation.z = -this.gr;
    if (V.bike) { const want = clamp(Math.atan(c.vx * c.w / 9.81), -.85, .85); this.lean += (want - this.lean) * (snap ? 1 : Math.min(1, dt * 9)); V.body.rotation.z = -this.lean; V.body.rotation.x = this.pit * .7; V.fork.rotation.y = -c.steer * .8; } else { V.body.rotation.x = -this.pit; V.body.rotation.z = this.rol; }
    this.spin += c.vx / c.c.R * dt; const blur = clamp((Math.abs(c.vx) - 9) / 14, 0, 1); for (const q of V.wheels) { q.w.rotation.x = -this.spin * (q.s < 0 && !V.bike ? 1 : 1); if (q.front) q.st.rotation.y = -c.steer; if (q.w.material.uniforms.uSpin) q.w.material.uniforms.uSpin.value = blur; }
    if (V.trailer) { const hx = c.x - cy * V.hitch, hz = c.z - sy * V.hitch, vh = c.vx; this.tyaw += Math.sin(wrap(c.yaw - this.tyaw)) * vh / V.trL * dt; const dj = clamp(wrap(this.tyaw - c.yaw), -1.35, 1.35); this.tyaw = c.yaw + dj; const tx = hx - Math.cos(this.tyaw) * V.trL, tz = hz - Math.sin(this.tyaw) * V.trL, yh = this.y; const T = V.trailer; T.position.set(hx, yh, hz); T.rotation.order = 'YXZ'; T.rotation.set(Math.atan2(yh - C.G(tx, tz), V.trL), -this.tyaw - Math.PI / 2, 0); this.tx = tx; this.tz = tz; }
    const br = c.gear < 0 ? 0 : clamp(c.brk * 1.4, 0, 1); this.brakeL += (br - this.brakeL) * Math.min(1, dt * 20 + (snap ? 1 : 0)); const U = V; U.set('uBrake', this.brakeL); U.set('uGy', this.y); U.set('uLit', this.lit * this.g.ren.m.lights); U.set('uInd', this.ind && (this.g.time * 1.5 % 1 < .55) ? this.ind : 0); U.set('uSiren', this.siren ? 1 : 0);
  }
  // lamp halos plus the list of candidates for real point lights
  lamps(cand, cam) {
    const m = this.g.ren.m.lights * this.lit, c = this.c, d = Math.hypot(c.x - cam.x, c.z - cam.z); this.v.far?.(d > 38); if (d > 260) return; const V = this.v, r = this.g.ren, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), o = V.root.position, W = ([x, y, z]) => [o.x - cy * z - sy * x, this.y + y, o.z - sy * z + cy * x], cx = (cam.x - c.x) / d, cz = (cam.z - c.z) / d, f = cx * cy + cz * sy, me = this.o.player; const bk = this.brakeL;
    if (m > .05 && f > .05 && !me) for (const h of V.lamp.h) { const p = W(h), k = f * f * f * 8 * m + .5; r.light(p[0] + cy * .1, p[1], p[2] + sy * .1, (V.bike ? .4 : .5) * Math.min(1, .35 + d * .035), k * .8, k * .74, k * .62, this.y); }
    if (f < .3) for (const h of V.trailer ? [] : V.lamp.t) { const p = W(h), k = .35 * m + bk * 2.6; if (k > .1) r.light(p[0] - cy * .08, p[1], p[2] - sy * .08, .3 + bk * .22, k * 1.5, k * .05, k * .03, this.y); }
    if (m > .05) { if (!me) cand.push([d * .8 + (f < 0 ? 12 : 0), c.x + cy * (c.c.hl + 5.5), this.y + 1.4, c.z + sy * (c.c.hl + 5.5), 15, 5.2, 4.7, 3.8]); if (bk > .15 || d < 40) cand.push([d + (bk > .15 ? 0 : 25), c.x - cy * (c.c.hl + .9), this.y + .8, c.z - sy * (c.c.hl + .9), 8, (.5 + bk * 3.2) * m, .03, .02]); }
    if (this.siren) { const t = this.g.time * 2.6 % 1 > .5, p = [c.x, this.y + V.top + .3, c.z]; cand.push([d * .3, ...p, 26, ...(t ? [.5, 1.6, 15] : [14, .3, .25])]); r.light(p[0] + (t ? 1 : -1) * sy * .3, p[1] - .15, p[2] - (t ? 1 : -1) * cy * .3, .9, ...(t ? [.3, 1, 9] : [9, .25, .2]), this.y); }
  }
}

// ---- traffic
export class Traffic {
  constructor(game) { this.g = game; this.L = []; this.n = 0; this.tick = 0; }
  clear() { this.L.forEach(t => t.free()); this.L = []; }
  spawn(near, dmin, dmax) {
    const C = this.g.city; for (let k = 0; k < 14; k++) { const a = R() * 6.283, d = dmin + R() * (dmax - dmin), x = near.x + Math.cos(a) * d, z = near.z + Math.sin(a) * d, q = C.near(x, z, undefined, e => e.core && e.len > 14 && (e.c < 5 || R() < .35)); if (!q || q.d > 40) continue; let e = q.e; if (e.rev && R() < .5) e = e.rev; const s = 4 + R() * (e.len - 8), ln = R() * e.ln | 0, p = C.at(e, s, C.lane(e, ln)); const dd = Math.hypot(p.x - near.x, p.z - near.z); if (dd < dmin || dd > dmax * 1.15) continue; if (this.g.all().some(m => Math.hypot(m.c.x - p.x, m.c.z - p.z) < 16)) continue;
      let id = pick(MIX); if (e.c > 4 && SPECS[id].hl > 3) id = 'myvi'; const m = new Mover(this.g, id, SPECS[id].type === 'bas' ? pick(SPECS[id].cols) : pick(COL), { lo: 1 }); Object.assign(m, { traffic: true, e, s, ln, off: 0, sp: .82 + R() * .3, next: null, wait: 0, stun: 0 }); m.place(p.x, p.z, p.yaw, e.v * .6); this.choose(m); this.L.push(m); return m; } }
  choose(m) { const C = this.g.city, o = C.nodes[m.e.b].out.filter(e => e.core && e !== m.e.rev), big = m.c.c.hl > 3, w = o.map(e => { const t = Math.abs(wrap(C.at(e, 1).yaw - C.at(m.e, m.e.len - .5).yaw)); return (t < .6 ? 3 : t > 2.5 ? .05 : 1) * [3, 3, 2.5, 1.5, 1.4, big ? .05 : 1, big ? .01 : .3][e.c]; }); let q = R() * w.reduce((a, b) => a + b, 0), i = 0; while (i < o.length - 1 && (q -= w[i]) > 0) i++; m.next = o[i] || m.e.rev || C.nodes[m.e.b].out[0]; const t = m.next ? wrap(C.at(m.next, 2).yaw - C.at(m.e, m.e.len - .5).yaw) : 0; m.turn = t; }
  step(dt, count) {
    const G = this.g, P = G.focus, C = G.city; if (this.L.length < count && (this.tick = (this.tick + 1) % 3) === 0) this.spawn(P, G.time < 1 ? 28 : 95, 230);
    for (const t of this.L) { const d = Math.hypot(t.c.x - P.x, t.c.z - P.z); if (d > 290 || (t.stuck > 14 && d > 60) || this.L.length > count + 3 && d > 120) { t.free(); } } this.L = this.L.filter(t => !t.dead);
    const all = G.all();
    for (const m of this.L) {
      const c = m.c; if (m.stun > 0) { m.stun -= dt; const en = m.env(); for (let i = 0; i < 2; i++) c.step(dt / 2, { steer: 0, thr: 0, brk: .8, hb: .3 }, en); walls(c, C); m.ind = 0; if (m.stun <= 0) { const q = C.near(c.x, c.z, c.yaw, e => e.core); if (q) { m.e = q.e; m.s = q.s; m.ln = 0; const p = C.at(q.e, q.s, C.lane(q.e, 0)); m.off = -(c.x - p.x) * Math.sin(p.yaw) + (c.z - p.z) * Math.cos(p.yaw); m.ey = wrap(c.yaw - p.yaw); this.choose(m); m.v0 = 0; } } m.sync(dt); continue; }
      // look ahead along the lane for something in the way
      const v = c.vx, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), bike = c.bike; let gap = 90, lead = 0; for (const q of all) { if (q === m) continue; const dx = q.c.x - c.x, dz = q.c.z - c.z, f = dx * cy + dz * sy; if (f < 0 || f > 46) continue; const l = Math.abs(-dx * sy + dz * cy), rel = Math.cos(q.c.yaw - c.yaw); const hq = q.c.c.hw * Math.abs(rel) + q.c.c.hl * Math.sqrt(1 - rel * rel); if (l < c.c.hw + hq + .25 + (q.traffic ? 0 : .25)) { if (q.traffic && rel < -.5) continue; const g = f - c.c.hl - (q.c.c.hl * Math.abs(rel) + q.c.c.hw * Math.sqrt(1 - rel * rel)); if (g < gap) { gap = g; lead = Math.max(0, q.c.vx * rel); m.blk = q; } } }
      let goal = m.e.v * m.sp; const left = m.e.len - m.s, ta = Math.abs(m.turn || 0); if (ta > .35) goal = Math.min(goal, Math.sqrt(Math.max(0, left - 4) * 2 * 2.2 + (ta > 1 ? 16 : 40))); const b = C.at(m.e, Math.min(m.e.len, m.s + 9 + v * .7)), bend = Math.abs(wrap(b.yaw - c.yaw)); if (bend > .3) goal = Math.min(goal, 5.5 + 3 / bend);
      const st = m.e.sig ? G.sig.state(m.e) : 0, stop = left - c.c.hl - 6; if (st && stop > -1 && (st === 2 || stop > v * v / 7)) { if (stop < gap) { gap = Math.max(0, stop + 2.2); lead = 0; } }
      // give way when joining a bigger road
      if (!m.e.sig && m.next && m.next.c < m.e.c && left < 12 && left > 3) { const n = C.nodes[m.e.b]; if (all.some(q => q !== m && q.c.vx > 4 && Math.hypot(q.c.x + q.c.wx * 1.2 - n.x, q.c.z + q.c.wz * 1.2 - n.z) < 9 && Math.abs(Math.sin(q.c.yaw - c.yaw)) > .5) && m.wait < 5) { goal = 0; m.wait += dt; } } else m.wait = 0;
      const safe = 2.4 + v * 1.05; let a = clamp((goal - v) * .9, -4, bike ? 3 : c.c.hl > 3 ? 1.1 : 2.1); if (gap < safe + 18) a = Math.min(a, clamp((gap - safe) * .9 + (lead - v) * 1.1, -8.5, 2)); c.brk += ((a < -.6 ? clamp(-a / 6, .2, 1) : v < .4 && goal < 1 || gap < 3.5 && v < 1 ? .4 : 0) - c.brk) * Math.min(1, dt * 9);
      const nv = Math.max(0, v + a * dt); m.stuck = nv < .5 ? (m.stuck || 0) + dt : 0; if (m.stuck > 3 && m.blk && !m.blk.traffic && gap < 6 && (m.hornT = (m.hornT || 0) - dt) < 0) { m.hornT = 3 + R() * 4; G.snd?.horn(m, .4); }
      m.s += nv * dt; if (m.s >= m.e.len) { m.s -= m.e.len; const oy = C.at(m.e, m.e.len, C.lane(m.e, m.ln)), ne = m.next; m.e = ne; m.ln = Math.min(m.ln, ne.ln - 1); const np = C.at(ne, m.s, C.lane(ne, m.ln)); m.off = -(c.x - np.x) * Math.sin(np.yaw) + (c.z - np.z) * Math.cos(np.yaw); if (Math.abs(m.off) > 9) m.off = 0; this.choose(m); }
      m.off *= Math.exp(-dt * Math.max(.5, nv * .14)); if (bike) m.wob = Math.sin(G.time * .5 + m.sp * 60) * .35; const p = C.at(m.e, m.s, C.lane(m.e, m.ln) + m.off + (bike ? m.wob : 0)), lookS = Math.min(m.e.len, m.s + 2 + nv * .35), p2 = lookS >= m.e.len - .1 && m.next ? C.at(m.next, 2, C.lane(m.next, Math.min(m.ln, m.next.ln - 1))) : C.at(m.e, lookS, C.lane(m.e, m.ln) + m.off * .55);
      const wy = Math.hypot(p2.x - p.x, p2.z - p.z) > .5 ? Math.atan2(p2.z - p.z, p2.x - p.x) : p.yaw, dy = clamp(wrap(wy - c.yaw), -(.25 + nv * .28) * dt * 3, (.25 + nv * .28) * dt * 3); c.yaw += dy; c.w = dt ? dy / dt : 0; c.steer = clamp(c.w * (c.c.a + c.c.b) / Math.max(nv, 2), -.55, .55); c.ax = a; c.ay = nv * c.w; c.x = p.x; c.z = p.z; c.vx = nv; c.vy = 0; m.ind = left < 38 && ta > .45 ? Math.sign(m.turn) : 0; m.surf = 0; m.sync(dt);
    }
  }
}

// ---- physics-driven driver that follows points or chases somebody
export class Driver extends Mover {
  constructor(g, id, col, o) { super(g, id, col, o); this.line = null; this.i = 0; this.skill = o.skill ?? 1; this.side = 0; this.stuckT = 0; this.rev = 0; this.inp = { steer: 0, thr: 0, brk: 0, hb: 0, boost: 0, analog: true }; }
  setLine(P, loop) { this.line = P; this.loop = loop; this.i = this.nearest(P, 0, P.length); if (!P.vmax) profile(P, loop); const p = P[this.i], q = P[Math.min(P.length - 1, this.i + 1)], h = this.i < P.length - 1 ? Math.atan2(q.z - p.z, q.x - p.x) : this.c.yaw; this.side = clamp(-(this.c.x - p.x) * Math.sin(h) + (this.c.z - p.z) * Math.cos(h), -4, 4); }
  nearest(P, a, n) { let b = a, d = 1e9; for (let k = 0; k < n; k++) { const j = this.loop ? (a + k + P.length) % P.length : a + k; if (j >= P.length || j < 0) continue; const q = (P[j].x - this.c.x) ** 2 + (P[j].z - this.c.z) ** 2; if (q < d) { d = q; b = j; } } this.dl = Math.sqrt(d); return b; }
  steerTo(x, z) { const c = this.c, a = wrap(Math.atan2(z - c.z, x - c.x) - c.yaw), d = Math.hypot(x - c.x, z - c.z), L = c.c.a + c.c.b, want = Math.atan2(2 * L * Math.sin(a), Math.max(d, 3)), v = c.speed, lim = Math.min(.6, .118 + L * this.g.ren.m.mu * 8.3 / Math.max(v * v, 12)); this.ang = a; return clamp(want / lim * 1.12 - c.beta * .4, -1, 1); }
  drive(dt, vcap = 99) {
    const c = this.c, I = this.inp, P = this.line, G = this.g, v = c.speed; I.hb = 0; I.boost = 0; if (!P || P.length < 2) { I.thr = 0; I.brk = .6; I.steer = 0; return; }
    this.i = this.nearest(P, this.i - (this.loop ? 2 : 2), 16); if (this.dl > 26) this.i = this.nearest(P, 0, P.length); const at = k => P[this.loop ? (this.i + k + P.length * 2) % P.length : Math.min(P.length - 1, this.i + k)], la = 1 + Math.round((3.2 + v * .42) / 4), p = at(la), q = at(la + 1), h = Math.atan2(q.z - p.z, q.x - p.x);
    // slip past slower vehicles
    let want = this.lane || 0, gapv = 99; const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw); for (const m of G.near) { if (m === this || m === this.target && this.ram) continue; const dx = m.c.x - c.x, dz = m.c.z - c.z, f = dx * cy + dz * sy, l = -dx * sy + dz * cy, rel = m.c.vx * Math.cos(m.c.yaw - c.yaw); if (f < 0 || f > 10 + Math.max(0, v - rel) * 2) continue; const need = c.c.hw + m.c.c.hw + .55; if (Math.abs(l) < need + .4) { const w = P[this.i].w / 2 - c.c.hw * .8; const sideR = l < 0 ? 1 : -1; let t = this.side + l + sideR * need; if (Math.abs(t) > w + .8) t = this.side + l - sideR * need; if (Math.abs(t) <= w + .8) want = t; else if (f < 6 + v * .55) gapv = Math.min(gapv, Math.max(2, rel)); if (f < c.c.hl + m.c.c.hl + v * .25 && Math.abs(l) < need - .5) gapv = Math.min(gapv, Math.max(3, rel)); } }
    const lw = Math.max(0, p.w / 2 - c.c.hw - .3); this.side += clamp(clamp(want, -lw - .6, lw + .6) - this.side, -dt * 4.5, dt * 4.5); I.steer = this.steerTo(p.x - Math.sin(h) * this.side, p.z + Math.cos(h) * this.side);
    let vt = 99; for (let k = 0; k < 24; k++) { const n = at(k), s = k * 4; vt = Math.min(vt, Math.sqrt(n.v * n.v * this.skill * this.skill * c.c.grip[0] ** 1.0 + 2 * 6.2 * this.skill * G.ren.m.mu * s)); } vt = Math.min(vt, vcap, gapv); const e = vt - c.vx; I.thr = clamp(e * .55 + .1, 0, 1); I.brk = e < -1.2 ? clamp(-e * .22, 0, 1) : 0; if (Math.abs(c.beta) > .35) I.thr *= .4; I.boost = this.useBoost && e > 5 && Math.abs(I.steer) < .25 ? 1 : 0;
    this.unstick(dt);
  }
  unstick(dt) { const c = this.c, I = this.inp; if (this.rev > 0) { this.rev -= dt; I.thr = 0; I.brk = 1; I.steer = -Math.sign(this.ang || 1); I.hb = 0; return; } if (I.thr > .3 && c.speed < 1.2) this.stuckT += dt; else this.stuckT = Math.max(0, this.stuckT - dt * 2); if (this.stuckT > 1.3) { this.stuckT = 0; this.rev = 1.3; this.nrev = (this.nrev || 0) + 1; } if (c.speed > 9) this.nrev = 0; }
  phys(dt, n) { const en = this.env(); for (let i = 0; i < n; i++) this.c.step(dt / n, this.inp, en); const h = walls(this.c, this.g.city); if (h > 2) this.g.impact(this, null, h); this.sync(dt); }
}
export function profile(P, loop) { const n = P.length; for (let i = 0; i < n; i++) { const g = k => P[loop ? (i + k + n) % n : clamp(i + k, 0, n - 1)], a = g(-2), b = g(0), c = g(2), A = Math.hypot(b.x - a.x, b.z - a.z), B = Math.hypot(c.x - b.x, c.z - b.z), D = Math.hypot(c.x - a.x, c.z - a.z), S = Math.abs((b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x)); const k = S * 2 / Math.max(A * B * D, .01); P[i].v = clamp(Math.sqrt(8.2 / Math.max(k, .0008)), 5.5, 60); } P.vmax = 1; }
// pull a line gently towards the inside of bends, staying on the road
export function relax(P, loop, n = 30, m = 1.35) { const O = P.map(p => ({ x: p.x, z: p.z })), N = P.length; for (let k = 0; k < n; k++) for (let i = 0; i < N; i++) { if (!loop && (i < 1 || i > N - 2)) continue; const a = P[(i - 1 + N) % N], b = P[(i + 1) % N], p = P[i], o = O[i], w = Math.max(.2, p.w / 2 - m); let x = p.x + ((a.x + b.x) / 2 - p.x) * .5, z = p.z + ((a.z + b.z) / 2 - p.z) * .5; const d = Math.hypot(x - o.x, z - o.z); if (d > w) { x = o.x + (x - o.x) * w / d; z = o.z + (z - o.z) * w / d; } p.x = x; p.z = z; } return P; }
