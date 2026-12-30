import { open } from './pw.mjs'; const out = process.argv[2]; const { b, p, errs } = await open('http://localhost:8231/tools/view.html');
try { await p.waitForFunction('window.ready', null, { timeout: 40000 }); console.log('load', await p.evaluate('loadMs'), await p.evaluate(`(()=>{const g=R.r.getContext(),e=g.getExtension('WEBGL_debug_renderer_info');return g.getParameter(e.UNMASKED_RENDERER_WEBGL)})()`));
  const n = await p.evaluate(`(()=>{ const e=city.edges.filter(e=>e.name==='Jalan Dwitasik'||e.name==='Jalan Dwitasik 1').sort((a,b)=>b.len-a.len)[0]; const a=city.at(e,e.len*.3,city.lane(e,0)); return [e.name,a.x,a.z,a.yaw,e.w,e.len]})()`); console.log(n); const [, x, z, y] = n;
  const S = [['a', 0, 'hujan'], ['b', 0, 'siang']]; for (const [k, , m] of S) { console.log(k, await p.evaluate(`shot(${x},1.6,${z},${x + Math.cos(y) * 30},1.2,${z + Math.sin(y) * 30},'${m}')`)); await p.screenshot({ path: out + '/' + k + '.png' }); }
  console.log('aerial', await p.evaluate(`shot(60,90,220,0,0,0,'siang')`)); await p.screenshot({ path: out + '/c.png' });
} catch (e) { console.log(String(e).slice(0, 400)); } console.log([...new Set(errs)].slice(0, 6).join('\n---\n')); await b.close();
