import { Car } from '../js/physics.js'; import { SPECS } from '../js/specs.js';
const dt = 1 / 240, inp = o => ({ steer: 0, thr: 0, brk: 0, hb: 0, boost: 0, ...o }); let bad = 0;
for (const [id, s] of Object.entries(SPECS)) {
  const run = mu => { const c = new Car(s), env = { mu, gx: 0, gz: 0 }; let t60 = 0, t100 = 0, t = 0; while (t < 70) { c.step(dt, inp({ thr: 1 }), env); t += dt; if (!t60 && c.vx > 60 / 3.6) t60 = t; if (!t100 && c.vx > 100 / 3.6) t100 = t; } const top = c.vx * 3.6;
    c.reset(0, 0, 0, 60 / 3.6); t = 0; while (c.speed > .1 && t < 12) { c.step(dt, inp({ brk: 1 }), env); t += dt; if (c.gear < 0) break; } const br = c.x, yb = Math.abs(c.yaw);
    c.reset(0, 0, 0, 14); let mxb = 0, g = 0, n = 0; for (t = 0; t < 5; t += dt) { c.step(dt, inp({ steer: 1, thr: .35 }), env); mxb = Math.max(mxb, Math.abs(c.beta)); if (t > 2) { g += Math.abs(c.vx * c.w) / 9.81; n++; } } const lat = g / n;
    c.reset(0, 0, 0, 16); let sb = 0; for (t = 0; t < 1; t += dt) c.step(dt, inp({ steer: 1, hb: 1 }), env); sb = Math.abs(c.beta); for (t = 0; t < 4; t += dt) { c.step(dt, inp({ thr: .3 }), env); } return { t60, t100, top, br, mxb: mxb * 57.3, lat, sb: sb * 57.3, rec: Math.abs(c.beta) * 57.3, ok: Number.isFinite(c.x + c.yaw) && yb < .2 }; };
  const d = run(1), w = run(.8), k = d.ok && w.ok && d.t60 > 0 && Math.abs(d.top / s.top - 1) < .16 && d.rec < 6 && w.rec < 8 && d.mxb < 30; bad += !k;
  console.log((k ? 'ok  ' : 'BAD ') + id.padEnd(9), `0-60 ${d.t60.toFixed(1)}  0-100 ${d.t100.toFixed(1)}  top ${d.top.toFixed(0)}/${s.top}  60-0 ${d.br.toFixed(0)}m wet ${w.br.toFixed(0)}m  turn ${d.lat.toFixed(2)}g slip ${d.mxb.toFixed(0)}  handbrake ${d.sb.toFixed(0)}/${w.sb.toFixed(0)}deg recover ${d.rec.toFixed(1)}/${w.rec.toFixed(1)}`);
} console.log(bad ? bad + ' failed' : 'ALL PASS'); process.exit(bad ? 1 : 0);
