// The page of the live engines without a browser: its own files, as they are, on a canvas that only knows brightness (liveCanvas.ts). Used by live27.lights.test.ts and live27.alone.test.ts.
import { readdirSync, readFileSync } from 'node:fs'; import vm from 'node:vm';
import { A, B, canvas } from './liveCanvas'; import { FACTS, WITH_PHOTOS } from './liveFacts';
export const dir = new URL('../../backend/app/assets/live/', import.meta.url);
export const read = (n: string) => readFileSync(new URL(n, dir), 'utf8');
export const BX = 6, BY = 8, FPS = 30;
const fit = () => { const s = readFileSync(new URL('../eye/body_fit.mjs', dir), 'utf8'); return `const P3=(()=>{${s.replace(/^export (?=const|function)/gm, '')}\nreturn{${[...s.matchAll(/^export (?:const|function) (\w+)/gm)].map(m => m[1])}};})();`; };
/** One part of the page with its engines. A shader is a grey that follows the numbers it is given (lights, strength); a picture is there at once. */
export function part(file: string, change: (s: string) => string = s => s) {
  const box: any = vm.createContext({ document: { createElement: () => canvas(300, 150), addEventListener() {} }, addEventListener() {}, Image: class {}, setTimeout: () => 0, navigator: {}, console, performance, atob, FACTS: structuredClone(FACTS), WITH_PHOTOS, canvas, GA: A, GB: B, BX, BY, FPS });
  vm.runInContext(`${change(['core', 'shaders', 'mine', 'photo', 'album', 'real'].map(n => read(n + '.js').replace("'use strict';", '')).join('\n'))}\nconst BASE_=ENG.length;${file === 'g_move.js' ? fit() : ''}\n${change(read(file).replace("'use strict';", ''))}
    {const PIC={width:360,height:480};img=n=>PIC;load=()=>{};
    const lum=u=>{let s=.35;const L=u.w,b=u.bm;if(Array.isArray(L))s=L.reduce((a,v)=>a+v,0)/5;if(Array.isArray(b))s=b.reduce((a,q)=>a+q[3],0)/b.length*.6;for(const k of['e','gl2','fl'])if(typeof u[k]==='number')s=k==='e'?u[k]*.7:s+u[k]*.3;if(u.S&&u.S.lum!==undefined)s=u.S.lum;return clamp(s*(typeof u.ex==='number'?u.ex:1));};
    GLX.init=()=>null;GLX.run=(n,u,w,h)=>{const l=lum(u);return{c:{width:w,height:h,px:[l],full:1},w,h,t:1,lum:l};};}`, box);
  return box;
}
export const parts = readdirSync(dir).filter(n => /^g_\w+\.js$/.test(n)).sort();
