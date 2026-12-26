// Nothing in the live engines may flash more than three times a second, at any speed and however fast somebody taps. Every engine of the page runs here as it is, on a canvas that knows only
// brightness (liveCanvas.ts): taps on all its touch areas and on one place, by itself, and with less motion. A new engine is in it by itself.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import vm from 'node:vm';
import { A, B, canvas } from './liveCanvas'; import { FACTS, WITH_PHOTOS } from './liveFacts';
const dir = new URL('../../backend/app/assets/live/', import.meta.url), read = (n: string) => readFileSync(new URL(n, dir), 'utf8'), BX = 6, BY = 8, FPS = 30;
const fit = () => { const s = readFileSync(new URL('../eye/body_fit.mjs', dir), 'utf8'); return `const P3=(()=>{${s.replace(/^export (?=const|function)/gm, '')}\nreturn{${[...s.matchAll(/^export (?:const|function) (\w+)/gm)].map(m => m[1])}};})();`; };
/** One part of the page with its engines. A shader is a grey that follows the numbers it is given (lights, strength); a picture is there at once. */
function part(file: string, change: (s: string) => string = s => s) {
  const box: any = vm.createContext({ document: { createElement: () => canvas(300, 150), addEventListener() {} }, addEventListener() {}, Image: class {}, setTimeout: () => 0, navigator: {}, console, performance, atob, FACTS: structuredClone(FACTS), WITH_PHOTOS, canvas, GA: A, GB: B, BX, BY, FPS });
  vm.runInContext(`${change(['core', 'shaders', 'mine', 'photo', 'album', 'real'].map(n => read(n + '.js').replace("'use strict';", '')).join('\n'))}\nconst BASE_=ENG.length;${file === 'g_move.js' ? fit() : ''}\n${change(read(file).replace("'use strict';", ''))}
    {const PIC={width:360,height:480};img=n=>PIC;load=()=>{};
    const lum=u=>{let s=.35;const L=u.w,b=u.bm;if(Array.isArray(L))s=L.reduce((a,v)=>a+v,0)/5;if(Array.isArray(b))s=b.reduce((a,q)=>a+q[3],0)/b.length*.6;for(const k of['e','gl2','fl'])if(typeof u[k]==='number')s=k==='e'?u[k]*.7:s+u[k]*.3;if(u.S&&u.S.lum!==undefined)s=u.S.lum;return clamp(s*(typeof u.ex==='number'?u.ex:1));};
    GLX.init=()=>null;GLX.run=(n,u,w,h)=>{const l=lum(u);return{c:{width:w,height:h,px:[l],full:1},w,h,t:1,lum:l};};}`, box);
  return { box, run: (id: string, mode: 'taps' | 'spot' | 'alone', still: boolean): number => vm.runInContext(`(()=>{const e=ENG.find(q=>q.id===${JSON.stringify(id)}),D=FACTS[e.id];LV.run=${still}?'still':'full';LV.act=()=>{};LV.quiet=false;PULSE.length=0;NOW=1;
    LV.album=WITH_PHOTOS.includes(e.id)?LL(8).map(i=>{const c=CV(270,360);fill(c.x,i%2?'#a06a50':'#3a5a80',0,0,270,360);return c;}):null;if(e.id==='move')D.moves=Object.keys(P3.MOVES).slice(0,2);LV.data=null;if(REAL.includes(e.id)){LV.data=D?REALLY[e.id](D):null;if(!LV.data)throw Error(e.id+' needs a line in liveFacts.ts');}
    const o=fresh(e);for(const s of e.set)if(s.t==='r'&&/beat|speed/i.test(s.l))o[s.k]=s.b;if(e.id==='foley')o.help=false;const cv=canvas(W,H,true),v=new View(e,o,cv).start(),dt=1/FPS;v.idle=${mode === 'alone'}?9:0;const go=()=>{v.step(dt);NOW+=dt;v.draw();};for(let i=0;i<12;i++)go();
    const n=BX*BY,see=()=>{const L=new Float32Array(n);for(let i=0;i<GA*GB;i++)L[((i/GA|0)/(GB/BY)|0)*BX+((i%GA)/(GA/BX)|0)]+=cv.px[i]/(GA*GB/n);return L;};const ref=see(),up=new Uint8Array(n),at=LL(n).map(()=>[]);let k=0,x=180,y=240;
    for(let f=0;f<FPS*1.6;f++){if(${mode !== 'alone'}){if(f%4===0){const h=v.old;if(${mode === 'taps'}?1:!f){const q=h.length?h[${mode === 'taps'}?k++%h.length:0]:[0,60+k*53%240,90+k++*71%300,0,0];x=q[1]+q[3]/2;y=q[2]+q[4]/2;}v.user(x,y,0);v.user(x,y,1);}if(f%4===2)v.user(x,y,0);}
      go();see().forEach((l,j)=>{if(up[j]?l>ref[j]:l<ref[j])ref[j]=l;else if(abs(l-ref[j])>=.1){if(!up[j])at[j].push(f);up[j]^=1;ref[j]=l;}});}
    return at.filter(t=>t.some((q,i)=>t[i+3]-q<FPS)).length/n;})()`, box) };
}
const parts = readdirSync(dir).filter(n => /^g_\w+\.js$/.test(n)).sort(), MOST = 0.05;      // a twentieth of the picture; smaller places may move and shine
let n = 0;
parts.forEach((f, i) => test(`no engine flashes more than three times a second: ${f}`, () => {
  const p = part(f), bad: string[] = [], least = +(process.env.SHOW ?? MOST); for (const id of vm.runInContext(`ENG.slice(${i ? 'BASE_' : 0}).map(e=>e.id)`, p.box) as string[]) { n++; for (const [mode, still] of [['taps', false], ['spot', false], ['alone', false], ['taps', true]] as const) { const q = p.run(id, mode, still); if (q > least) bad.push(`${id} ${mode}${still ? ' still' : ''} ${(q * 100).toFixed(0)}%`); } }
  assert.deepEqual(bad, []);
}));
test('and that was all of them', () => { assert.equal(n, new Set(parts.concat('core.js', 'photo.js', 'album.js', 'real.js').flatMap(f => [...read(f).matchAll(/^E\('(\w+)','/gm)].map(m => m[1]))).size); assert.ok(n >= 139); });
