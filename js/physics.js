// Car simulation: two axles with spinning wheels, combined-slip tyres, load transfer, engine + gearbox.
// World plane is x,z. yaw 0 faces +x and grows to the right. Positive lateral = right.
const G = 9.81, clamp = (x, a, b) => x < a ? a : x > b ? b : x, lerp = (a, b, t) => a + (b - a) * t;
// normalised tyre curve: rises to 1 at slip 1, eases down to about .80 when fully sliding
const curve = s => s < 1 ? s * (1.5 - .5 * s * s) : .80 + .20 / (1 + (s - 1) * (s - 1) * .55);
const torqueAt = (c, rpm) => { const r = rpm / c.red; return c.torque * clamp(.55 + 1.35 * r - 1.0 * r * r, 0, 1) * (rpm > c.red ? 0 : 1); };

export class Car {
  constructor(spec) { this.c = spec; this.rs = spec.red / 7000; this.mk = spec.m / 1050; this.bike = spec.type === 'motor'; this.reset(0, 0, 0); }
  reset(x, z, yaw, v = 0) {
    Object.assign(this, { x, z, yaw, vx: v, vy: 0, w: 0, wf: v / this.c.R, wr: v / this.c.R, steer: 0, gear: 1, rpm: 900 * this.rs, shift: 0, ax: 0, ay: 0, boost: .5, boosting: false, sf: 0, sr: 0, thr: 0, brk: 0, hb: 0, kr: 0, cool: 0 });
    if (v > 0) while (this.gear < this.c.gears.length && this.engRpm() > this.c.red * .74) this.gear++;
  }
  engRpm(g = this.gear) { const c = this.c, w = c.drive === 'FWD' ? this.wf : this.wr; return Math.abs(w) * c.gears[Math.max(g, 1) - 1] * c.final * 9.549; }
  get speed() { return Math.hypot(this.vx, this.vy); }
  get beta() { return this.speed < 2 ? 0 : Math.atan2(this.vy, Math.abs(this.vx)); }
  // i: {steer -1..1, thr 0..1, brk 0..1, hb 0/1, boost 0/1, up, down, manual}  env: {mu, gx, gz} (gx,gz = downhill pull, m/s2)
  step(dt, i, env) {
    const c = this.c, v = this.speed, L = c.a + c.b, mu = env.mu;
    // pedals and steering move at human speed
    const go = (k, t, up, dn) => this[k] += clamp(t - this[k], -dn * dt, up * dt); go('thr', i.thr, 5, 9); go('brk', i.brk, 6, 12); go('hb', i.hb, 12, 9);
    const slide = Math.atan2(this.vy + c.a * this.w, Math.max(Math.abs(this.vx), 4)), auto = clamp((Math.abs(slide) - .07) / .16, 0, 1) * .86 * (this.vx > 0 ? 1 : 0);
    const lim = Math.min(.60, lerp(.135, .112, clamp((v - 18) / 24, 0, 1)) + L * mu * G * .85 / Math.max(v * v, 12)), want = clamp(i.steer * lim + slide * auto, -.66, .66), rate = (i.analog ? 7 : (Math.abs(want) < Math.abs(this.steer) || want * this.steer < 0 ? 3.4 : 1.9)) * lerp(1, .62, clamp(v / 50, 0, 1)) + auto * 3;
    this.steer += clamp(want - this.steer, -rate * dt, rate * dt);
    // gearbox
    const rev = this.gear < 0, top = c.gears.length; if (this.shift > 0) this.shift -= dt; this.cool -= dt;
    if (!i.manual) {
      if (!rev && i.brk > .5 && this.vx < .6 && i.thr < .1) this.gear = -1; else if (rev && i.thr > .1 && this.vx > -.8) this.gear = 1;
      if (!rev && this.shift <= 0 && this.cool <= 0) { const r = Math.max(this.vx, 0) / c.R * c.gears[this.gear - 1] * c.final * 9.549; if (r > c.red * lerp(.62, .965, this.thr) && this.gear < top) this.change(1); else if (this.gear > 1) { const lo = Math.max(this.vx, 0) / c.R * c.gears[this.gear - 2] * c.final * 9.549; if (lo < c.red * lerp(.42, .74, Math.max(this.thr, this.brk))) this.change(-1); } }
    } else { if (i.up) this.change(1); if (i.down) this.change(-1); i.up = i.down = 0; }
    const R2 = this.gear < 0, ped = R2 ? this.brk : this.thr, bped = R2 ? this.thr : this.brk, ratio = (R2 ? -3.4 : c.gears[this.gear - 1]) * c.final;
    this.boosting = !!(i.boost && this.boost > 0 && this.thr > .3 && this.vx > 5); this.boost = clamp(this.boost + (this.boosting ? -.24 : .012) * dt, 0, 1);
    const fwd = c.drive === 'FWD', wd = fwd ? this.wf : this.wr, er = Math.abs(wd * ratio) * 9.549, launch = clamp(1 - er / (2600 * this.rs), 0, 1); this.rpm += (Math.max((900 + ped * 2300 * launch) * this.rs, er + (this.shift > 0 ? -300 : 0)) - this.rpm) * Math.min(1, dt * 22);
    let Te = this.shift > 0 ? 0 : ped * torqueAt(c, Math.max(er, 2600 * this.rs * ped)) * (this.boosting ? 1.5 : 1) - (1 - ped) * clamp(er / c.red, 0, 1) * 38 * c.torque / 190 * Math.sign(wd * ratio || 1); let Td = Te * ratio * .9;
    // loads
    const W = c.m * G, dn = c.m * this.ax * c.h / L, Nf = Math.max(W * c.b / L - dn, W * .08), Nr = Math.max(W * c.a / L + dn, W * .08);
    const den = Math.max(Math.abs(this.vx), 3.2), kp = .115;
    const tyre = (N, om, vlong, vlat, g, ap) => { const k = (om * c.R - vlong) / den, al = Math.atan2(vlat, den), sx = k / kp, sy = al / ap, s = Math.hypot(sx, sy) + 1e-6, F = mu * g * N * (1.04 - .04 * N / (W * .5)) * curve(s); return [F * sx / s, -F * sy / s, s]; };
    const cs = Math.cos(this.steer), sn = Math.sin(this.steer), vyf = this.vy + c.a * this.w, vyr = this.vy - c.b * this.w;
    const fl = this.vx * cs + vyf * sn, ft = -this.vx * sn + vyf * cs, F = tyre(Nf, this.wf, fl, ft, c.grip[0], .125), Rr = tyre(Nr, this.wr, this.vx, vyr, c.grip[1] * (1 - .30 * this.hb) * (1 + .09 * clamp(v / 45, 0, 1)), .108);
    // wheel spin. Brakes carry simple ABS, drive carries mild traction control
    const Iw = 1.5 * this.mk * (c.R / .305) ** 2, Ie = Iw + .11 * (c.torque / 190) * Math.min(1, 7000 / c.red) * ratio * ratio * (this.bike ? .5 : 1) * (this.shift > 0 ? 0 : 1), Bmax = c.m * G * mu * 1.12 * c.R * c.brake;
    const kd = (wd * c.R - (fwd ? fl : this.vx)) / den, tc = R2 ? 1 : clamp(1.75 - Math.max(kd, 0) / (fwd ? .15 : .26), .12, 1); Td *= tc; this.spin = Math.max(kd, 0);
    const spinW = (om, T, Fx, brake, I, vl) => { const slip = (vl - om * c.R) / den, abs = clamp(2.1 - slip / .11, .12, 1); om += (T - Fx * c.R) / I * dt; const b = brake * (this._lock ? 1 : abs) / I * dt; return Math.abs(om) <= b ? 0 : om - Math.sign(om) * b; };
    this._lock = false; const Bf = bped * Bmax * .66, Br = bped * Bmax * .30;
    this.wf = spinW(this.wf, fwd ? Td : 0, F[0], Bf, fwd ? Ie : Iw, fl); this._lock = this.hb > .3; this.wr = spinW(this.wr, fwd ? 0 : Td * (1 - this.hb), Rr[0], Br + this.hb * 2600 * this.mk * c.R / .305, fwd ? Iw : this.hb > .3 ? Iw : Ie, this.vx); this._lock = false;
    // body
    const drag = .5 * 1.2 * c.Cd * 2.1 * this.vx * v + (env.roll || 1) * 13 * c.m * .0105 * Math.sign(this.vx) * Math.min(1, Math.abs(this.vx)), cy = Math.cos(this.yaw), sy = Math.sin(this.yaw);
    const Fx = F[0] * cs - F[1] * sn + Rr[0] - drag, Fy = F[0] * sn + F[1] * cs + Rr[1] - .5 * 1.2 * Math.min(1.6, c.m / 600) * this.vy * v, gxl = env.gx * cy + env.gz * sy, gyl = -env.gx * sy + env.gz * cy;
    const Ax = Fx / c.m + gxl, Ay = Fy / c.m + gyl; this.vx += (Ax + this.vy * this.w) * dt; this.vy += (Ay - this.vx * this.w) * dt;
    this.w += ((F[0] * sn + F[1] * cs) * c.a - Rr[1] * c.b) / c.Iz * dt; this.w *= 1 - (.35 + 1.1 * auto) * dt;
    const wm = mu * G * 1.12 / Math.max(v, 6); if (Math.abs(this.w) > wm && this.hb < .2 && v > 14) this.w += (Math.sign(this.w) * wm - this.w) * Math.min(1, clamp((v - 14) / 16, 0, 1) * 9 * (1 - .75 * i.thr * (fwd ? 0 : 1)) * dt); // stability help at speed
    this.ax += (Fx / c.m - this.ax) * Math.min(1, dt * 14); this.ay += (Fy / c.m - this.ay) * Math.min(1, dt * 14); this.sf = F[2]; this.sr = Rr[2]; this.kr = (this.wr * c.R - this.vx) / den;
    if (v < .7 && ped < .05 && (bped > .1 || this.hb > .1 || v < .05)) { this.vx = this.vy = this.w = 0; this.wf = this.wr = 0; }
    this.yaw += this.w * dt; const c2 = Math.cos(this.yaw), s2 = Math.sin(this.yaw); this.x += (c2 * this.vx - s2 * this.vy) * dt; this.z += (s2 * this.vx + c2 * this.vy) * dt;
  }
  kick(px, pz, jx, jz) { const c = this.c, cy = Math.cos(this.yaw), sy = Math.sin(this.yaw), rx = px - this.x, rz = pz - this.z; this.vx += (cy * jx + sy * jz) / c.m; this.vy += (-sy * jx + cy * jz) / c.m; this.w += (rx * jz - rz * jx) / c.Iz; }
  get wx() { return Math.cos(this.yaw) * this.vx - Math.sin(this.yaw) * this.vy; } get wz() { return Math.sin(this.yaw) * this.vx + Math.cos(this.yaw) * this.vy; }
  change(d) { const n = this.gear + d; if (n === 0 || n < -1 || n > this.c.gears.length) { if (n === 0) this.gear = d > 0 ? 1 : -1; return; } if (d < 0 && n > 0 && Math.max(this.vx, 0) / this.c.R * this.c.gears[n - 1] * this.c.final * 9.549 > this.c.red * 1.04) return; this.gear = n; this.shift = d > 0 ? .13 : .10; this.cool = .35; this.shifted = d; }
  // half width of the car measured across the road, for heading `rel` away from the road direction
  across(rel) { return Math.abs(Math.cos(rel)) * this.c.hw + Math.abs(Math.sin(rel)) * this.c.hl; }
}


const O = {};
// Bounce a vehicle (row of circles along its length) off walls and posts. Returns impact speed.
export function walls(car, city) {
  const c = car.c, r = c.hw, n = Math.max(2, Math.ceil((c.hl - r) / r) + 1); let hit = 0;
  for (let k = 0; k < n; k++) {
    const cy = Math.cos(car.yaw), sy = Math.sin(car.yaw), o = (c.hl - r) * (1 - 2 * k / (n - 1)); if (!city.hit(car.x + cy * o, car.z + sy * o, r, O)) continue;
    car.x += O.nx * O.d; car.z += O.nz * O.d; hit = Math.max(hit, bounce(car, null, O.px, O.pz, O.nx, O.nz, .18, .32), .01); car.hx = O.px; car.hz = O.pz;
  } return hit;
}
// impulse at a contact point; n points away from b (or the wall) towards a
export function bounce(a, b, px, pz, nx, nz, e, mu) {
  const vel = (q) => q ? [q.wx - q.w * (pz - q.z), q.wz + q.w * (px - q.x)] : [0, 0], A = vel(a), B = vel(b), rx = A[0] - B[0], rz = A[1] - B[1], vn = rx * nx + rz * nz; if (vn >= 0) return 0;
  const im = (q, x, z) => { if (!q) return 0; const r = (px - q.x) * z - (pz - q.z) * x; return 1 / q.c.m + r * r / q.c.Iz; }, J = -(1 + e) * vn / (im(a, nx, nz) + im(b, nx, nz)); let tx = rx - vn * nx, tz = rz - vn * nz; const vt = Math.hypot(tx, tz); if (vt > .01) { tx /= vt; tz /= vt; } const Jt = Math.min(mu * J, vt / (im(a, tx, tz) + im(b, tx, tz))); const jx = nx * J - tx * Jt, jz = nz * J - tz * Jt; a.kick(px, pz, jx, jz); b && b.kick(px, pz, -jx, -jz); return -vn;
}
// vehicle against vehicle
export function clash(a, b) {
  const A = a.c, B = b.c, dx = b.x - a.x, dz = b.z - a.z, R = A.hl + B.hl; if (dx * dx + dz * dz > R * R) return 0; const row = q => { const r = q.c.hw, n = Math.max(2, Math.ceil((q.c.hl - r) / r) + 1), c = Math.cos(q.yaw), s = Math.sin(q.yaw), O = []; for (let k = 0; k < n; k++) { const o = (q.c.hl - r) * (1 - 2 * k / (n - 1)); O.push([q.x + c * o, q.z + s * o]); } return O; };
  let best = 0, px, pz, nx, nz; for (const p of row(a)) for (const q of row(b)) { const x = p[0] - q[0], z = p[1] - q[1], d = Math.hypot(x, z), o = A.hw + B.hw - d; if (o > best) { best = o; nx = d > 1e-3 ? x / d : 1; nz = d > 1e-3 ? z / d : 0; px = q[0] + nx * B.hw; pz = q[1] + nz * B.hw; } }
  if (!best) return 0; const k = B.m / (A.m + B.m); a.x += nx * best * k; a.z += nz * best * k; b.x -= nx * best * (1 - k); b.z -= nz * best * (1 - k); a.hx = b.hx = px; a.hz = b.hz = pz; return Math.max(bounce(a, b, px, pz, nx, nz, .15, .25), .01);
}
