// Race circuits: a loop of places, joined along the real roads.
import { relax, profile } from './ai.js';
export const CIRCUITS = [
  { id: 'dwitasik', name: 'LITAR DWITASIK', note: 'Kelilingi deretan kedai dan Jalan Dwitasik', way: [[-130, 120], [-60, -200], [60, -290], [150, -110], [60, 0], [50, 160]], laps: 3 },
  { id: 'tasik', name: 'LITAR TASIK', note: 'Kelilingi seluruh Taman Tasik Permaisuri', way: [[560, 440], [530, 100], [600, -250], [1090, -170], [1035, 200], [1110, 650], [935, 1200], [640, 1235], [460, 965], [410, 810], [380, 690]], laps: 1 },
  { id: 'sempadan', name: 'LITAR SEMPADAN', note: 'Satu pusingan penuh ikut garisan merah', way: [[-300, 200], [-500, 60], [-500, -190], [-250, -450], [60, -300], [310, -50], [600, -250], [1090, -170], [1035, 200], [1110, 650], [935, 1200], [640, 1235], [460, 965], [380, 690], [250, 450], [170, 200]], laps: 1 },
];
export function circuit(city, k) {
  const cand = k.way.map(([x, z]) => city.nodes.filter(n => city.core.has(n.i) && n.out.some(e => e.c < 5 && !e.ut)).map(n => [Math.hypot(n.x - x, n.z - z), n.i]).sort((a, b) => a[0] - b[0]).filter((q, i) => i < 5 && q[0] < 70 || !i)), cost = r => r.reduce((a, q) => a + q.e.len * (q.back ? 3 : 1), 0);
  let R = null, best = 1e9; for (const [, s] of cand[0]) { let at = s, T = 0, Q = []; for (let i = 1; i <= cand.length; i++) { let bc = 1e9, br = null, bn = 0; for (const [d, n] of i < cand.length ? cand[i] : [[0, s]]) { const r = city.route(at, n, { wrong: 3, maxc: 6 }); if (!r) continue; const c = cost(r) + d * .5; if (c < bc) { bc = c; br = r; bn = n; } } if (!br) { T = 1e9; break; } T += bc; Q.push(...br); at = bn; } if (T < best) { best = T; R = Q; } }
  // drop out-and-back spurs and little detours that return to the same junction
  const st = r => r.back ? r.e.b : r.e.a; for (let ch = true; ch;) { ch = false; const n = R.length; for (let i = 0; i < n && !ch; i++) { let L = 0; for (let j = i + 1; j < i + n; j++) { L += R[(j - 1) % n].e.len; if (L > 900) break; if (st(R[j % n]) === st(R[i])) { const kill = new Set(); for (let q = i; q < j; q++) kill.add(q % n); R = R.filter((_, q) => !kill.has(q)); ch = true; break; } } } }
  const P = city.line(R, .35); while (P.length > 4 && Math.hypot(P[0].x - P.at(-1).x, P[0].z - P.at(-1).z) < 3) P.pop(); relax(P, true, 40, 1.5); profile(P, true); return P;
}
