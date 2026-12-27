// Nothing in the live engines may flash more than three times a second, at any speed and however fast somebody taps. Every engine of the page runs here as it is, on a canvas that knows only
// brightness (liveCanvas.ts): taps on all its touch areas and on one place, by itself, and with less motion. A new engine is in it by itself.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import vm from 'node:vm';
import { part as page, parts, read } from './liveRun';
function part(file: string) {
  const box = page(file);
  return { box, run: (id: string, mode: 'taps' | 'spot' | 'alone', still: boolean): number => vm.runInContext(`(()=>{const e=ENG.find(q=>q.id===${JSON.stringify(id)}),D=FACTS[e.id];LV.run=${still}?'still':'full';LV.act=()=>{};LV.quiet=false;PULSE.length=0;NOW=1;
    LV.album=WITH_PHOTOS.includes(e.id)?LL(8).map(i=>{const c=CV(270,360);fill(c.x,i%2?'#a06a50':'#3a5a80',0,0,270,360);return c;}):null;if(e.id==='move')D.moves=Object.keys(P3.MOVES).slice(0,2);LV.data=null;if(REAL.includes(e.id)){LV.data=D?REALLY[e.id](D):null;if(!LV.data)throw Error(e.id+' needs a line in liveFacts.ts');}
    const o=fresh(e);for(const s of e.set)if(s.t==='r'&&/beat|speed/i.test(s.l))o[s.k]=s.b;if(e.id==='foley')o.help=false;const cv=canvas(W,H,true),v=new View(e,o,cv).start(),dt=1/FPS;v.idle=${mode === 'alone'}?9:0;const go=()=>{v.step(dt);NOW+=dt;v.draw();};for(let i=0;i<12;i++)go();
    const n=BX*BY,see=()=>{const L=new Float32Array(n);for(let i=0;i<GA*GB;i++)L[((i/GA|0)/(GB/BY)|0)*BX+((i%GA)/(GA/BX)|0)]+=cv.px[i]/(GA*GB/n);return L;};const ref=see(),up=new Uint8Array(n),at=LL(n).map(()=>[]);let k=0,x=180,y=240;
    for(let f=0;f<FPS*1.6;f++){if(${mode !== 'alone'}){if(f%4===0){const h=v.old;if(${mode === 'taps'}?1:!f){const q=h.length?h[${mode === 'taps'}?k++%h.length:0]:[0,60+k*53%240,90+k++*71%300,0,0];x=q[1]+q[3]/2;y=q[2]+q[4]/2;}v.user(x,y,0);v.user(x,y,1);}if(f%4===2)v.user(x,y,0);}
      go();see().forEach((l,j)=>{if(up[j]?l>ref[j]:l<ref[j])ref[j]=l;else if(abs(l-ref[j])>=.1){if(!up[j])at[j].push(f);up[j]^=1;ref[j]=l;}});}
    return at.filter(t=>t.some((q,i)=>t[i+3]-q<FPS)).length/n;})()`, box) };
}
const MOST = 0.05;      // a twentieth of the picture; smaller places may move and shine
let n = 0;
parts.forEach((f, i) => test(`no engine flashes more than three times a second: ${f}`, () => {
  const p = part(f), bad: string[] = [], least = +(process.env.SHOW ?? MOST); for (const id of vm.runInContext(`ENG.slice(${i ? 'BASE_' : 0}).map(e=>e.id)`, p.box) as string[]) { n++; for (const [mode, still] of [['taps', false], ['spot', false], ['alone', false], ['taps', true]] as const) { const q = p.run(id, mode, still); if (q > least) bad.push(`${id} ${mode}${still ? ' still' : ''} ${(q * 100).toFixed(0)}%`); } }
  assert.deepEqual(bad, []);
}));
test('and that was all of them', () => { assert.equal(n, new Set(parts.concat('core.js', 'photo.js', 'album.js', 'real.js').flatMap(f => [...read(f).matchAll(/^E\('(\w+)','/gm)].map(m => m[1]))).size); assert.ok(n >= 139); });
