// Draws the star map with the phone's graphics chip: the dome with the Milky Way, the figures, the stars, the planets, the moon with its true face. The stars never move in the table; only three
// arrows (where east, north and up are) change with the time, so a frame costs almost nothing. The same soft lens as onGlass() in stars.ts, so that names stand where the stars are.
import type { Hold, Star } from './starsRules';

const RAD = Math.PI / 180; type V3 = [number, number, number];
/** East, north and up as seen from the stars: a direction in the table (a unit arrow) times these three gives the direction here and now. */
export function arrows(starTime: number, lat: number): { e: V3; n: V3; u: V3 } { const st = Math.sin(starTime * RAD), ct = Math.cos(starTime * RAD), sp = Math.sin(lat * RAD), cp = Math.cos(lat * RAD); return { e: [-st, ct, 0], n: [-sp * ct, -sp * st, cp], u: [cp * ct, cp * st, sp] }; }
export const arrowOf = (ra: number, de: number): V3 => { const c = Math.cos(de * RAD); return [c * Math.cos(ra * RAD), c * Math.sin(ra * RAD), Math.sin(de * RAD)]; };
/** Back from a direction here (up and compass, in degrees) to the table: for the moon, which stands nearer than the stars. */
export const backOf = (up: number, dir: number, a: ReturnType<typeof arrows>): V3 => { const c = Math.cos(up * RAD), w: V3 = [c * Math.sin(dir * RAD), c * Math.cos(dir * RAD), Math.sin(up * RAD)]; return [0, 1, 2].map(i => a.e[i] * w[0] + a.n[i] * w[1] + a.u[i] * w[2]) as V3; };
const INK: V3[] = [[0.75, 0.83, 1], [0.92, 0.95, 1], [1, 0.97, 0.91], [1, 0.89, 0.72], [1, 0.78, 0.6]];

const VIEW = 'uniform vec3 e,n,u,hx,hy,hz; uniform float lens,tall; vec4 glass(vec3 q){ vec3 w=vec3(dot(q,e),dot(q,n),dot(q,u)); float z=-dot(w,hz); if(z<0.12) return vec4(9.,9.,0.,1.); float k=1./(lens*(1.+z)); return vec4(dot(w,hx)*k,dot(w,hy)*k*tall,0.,1.); }';
const DOME_V = 'attribute vec2 p; varying vec2 v; void main(){ v=p; gl_Position=vec4(p,0.,1.); }';
const dome = (milk: boolean) => `precision highp float; varying vec2 v; uniform vec3 e,n,u,hx,hy,hz; uniform float lens,tall,day,red;
float h(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float s(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f); return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z); }
void main(){ vec2 g=vec2(v.x,v.y/tall)*lens; float r=dot(g,g); vec3 d=vec3(2.*g,1.-r)/(1.+r); vec3 w=hx*d.x+hy*d.y-hz*d.z; float a=w.z;
vec3 c=mix(vec3(.075,.1,.24),vec3(.012,.02,.065),smoothstep(0.,.75,a)); c+=vec3(.16,.1,.13)*exp(-max(a,0.)*9.); c=mix(c,mix(vec3(.36,.55,.82),vec3(.05,.2,.5),smoothstep(0.,.8,a)),day);
${milk ? 'vec3 q=e*w.x+n*w.y+u*w.z; float b=dot(q,vec3(-.8677,-.1981,.456)); float m=exp(-b*b*26.); if(m>.02){ float o=s(q*5.)*.55+s(q*13.)*.3+s(q*31.)*.15; m*=(.35+.65*max(0.,dot(q,vec3(-.0549,-.8734,-.4839))))*smoothstep(.22,.8,o); c+=vec3(.42,.44,.6)*m*(1.-day)*smoothstep(0.,.25,a); }' : ''}
if(a<0.){ float f=smoothstep(0.,-.03,a); c=mix(c,vec3(.018,.026,.05)+vec3(.02,.03,.05)*exp(a*7.),f); }
if(red>.5) c=vec3(dot(c,vec3(.5,.5,.35)),0.,0.); gl_FragColor=vec4(c,1.); }`;
const LINE_V = `attribute vec3 q; ${VIEW} void main(){ gl_Position=glass(q); }`, LINE_F = 'precision mediump float; uniform vec4 ink; void main(){ gl_FragColor=ink; }';
// a: how large and how bright, b: its colour, k: 0 a star, 1 a planet, 2 the sun, 3 the moon
const DOT_V = `attribute vec3 q; attribute vec2 a; attribute vec3 b; attribute float k; uniform float px,t,day; varying vec3 c; varying float o,kind; ${VIEW}
void main(){ gl_Position=glass(q); kind=k; c=b; float hi=dot(q,u); float tw=k<.5&&t>0.?1.+(.1+.22*(1.-clamp(hi*1.6,0.,1.)))*sin(t*(3.+fract(q.x*91.)*4.)+q.y*70.):1.; o=(k<.5?a.y*tw*(1.-day*.85):1.)*smoothstep(-.05,.02,hi); gl_PointSize=a.x*px*(k<.5?mix(1.,tw,.35):1.); }`;
const DOT_F = `precision mediump float; varying vec3 c; varying float o,kind; uniform float lit,lean,red; void main(){ vec2 g=gl_PointCoord*2.-1.; float r=length(g); if(r>1.||o<=0.) discard; vec4 z;
if(kind<.5){ float core=smoothstep(.5,.12,r); z=vec4(mix(c,vec3(1.),core*.6),(core+.5*pow(1.-r,2.4))*o); }
else if(kind<1.5){ float core=smoothstep(.42,.3,r); z=vec4(mix(c,vec3(1.),core*.35),(core+.4*pow(1.-r,2.))*o); }
else if(kind<2.5){ float core=smoothstep(.34,.3,r); z=vec4(mix(c,vec3(1.,.98,.9),core),(core+.75*pow(1.-r,2.2))*o); }
else { float R=.62,d=r/R; float halo=.22*pow(1.-r,1.6); vec2 y=vec2(g.x,-g.y)/R; float x=y.x*cos(lean)+y.y*sin(lean),yy=-y.x*sin(lean)+y.y*cos(lean); float edge=-(2.*lit-1.)*sqrt(max(0.,1.-yy*yy)); float on=smoothstep(-.05,.05,x-edge);
 float sea=smoothstep(.34,.2,length(y-vec2(-.3,.32)))+smoothstep(.26,.14,length(y-vec2(.28,.18)))+smoothstep(.3,.16,length(y-vec2(.12,-.36))); vec3 face=mix(vec3(.13,.17,.3),vec3(1.,.97,.88)-sea*.13,on); float disc=smoothstep(1.,.95,d); z=vec4(mix(c,face,disc),max(disc,halo*(.3+lit))*o); }
if(red>.5) z.rgb=vec3(dot(z.rgb,vec3(.4,.4,.3)),0.,0.); gl_FragColor=vec4(z.rgb,z.a); }`;

/** How large and how bright a star of this magnitude is drawn. */
export const lookOf = (m: number): [number, number] => [Math.max(2.6, Math.min(15, 11.500 - m * 2.1)), Math.max(0.28, Math.min(1, 1.12 - m * 0.17))];
export type Body = { q: V3; size: number; ink: V3; kind: 1 | 2 | 3 };
export type Frame = { hold: Hold; starTime: number; lat: number; wide: number; px: number; day: number; red: boolean; t: number; bodies: Body[]; lit: number; lean: number; lines: boolean; figure: string | null };
export type Stage = { draw: (f: Frame, w: number, h: number) => void; count: number };

export function makeSky(gl: any, stars: Star[], figures: Record<string, number[]>, milk: boolean): Stage {
  const part = (type: number, src: string) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`star map: ${gl.getShaderInfoLog(s)}`); return s; };
  const program = (v: string, f: string) => { const p = gl.createProgram(); gl.attachShader(p, part(gl.VERTEX_SHADER, v)); gl.attachShader(p, part(gl.FRAGMENT_SHADER, f)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`star map: ${gl.getProgramInfoLog(p)}`); const seen: Record<string, any> = {}; return { p, at: (n: string) => gl.getAttribLocation(p, n), of: (n: string) => (seen[n] ??= gl.getUniformLocation(p, n)) }; };
  const sky = program(DOME_V, dome(milk)), line = program(LINE_V, LINE_F), dots = program(DOT_V, DOT_F); const put = (d: Float32Array, how = gl.STATIC_DRAW) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, d, how); return b; };
  const quad = put(new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1])), runs: Record<string, [number, number]> = {}, ends: number[] = []; for (const [k, l] of Object.entries(figures)) { runs[k] = [ends.length / 3, l.length]; for (const i of l) ends.push(...arrowOf(stars[i].ra, stars[i].de)); }
  const lines = put(new Float32Array(ends)), many = ends.length / 3, ROW = 9, all = new Float32Array(stars.length * ROW); stars.forEach((s, i) => all.set([...arrowOf(s.ra, s.de), ...lookOf(s.m), ...INK[s.c], 0], i * ROW)); const table = put(all), few = put(new Float32Array(ROW * 8), gl.DYNAMIC_DRAW);
  const take = (x: ReturnType<typeof program>, f: Frame, tall: number, a: ReturnType<typeof arrows>) => { gl.useProgram(x.p); for (const [k, v] of Object.entries({ e: a.e, n: a.n, u: a.u, hx: f.hold.x, hy: f.hold.y, hz: f.hold.z })) { const at = x.of(k); if (at) gl.uniform3f(at, v[0], v[1], v[2]); } for (const [k, v] of Object.entries({ lens: Math.tan((f.wide / 4) * RAD), tall, day: f.day, red: f.red ? 1 : 0, px: f.px, t: f.t, lit: f.lit, lean: f.lean })) { const at = x.of(k); if (at) gl.uniform1f(at, v); } };
  const feed = (x: ReturnType<typeof program>, b: any, row: number, ...parts: [string, number, number][]) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); const on = parts.map(([n, size, from]) => { const at = x.at(n); if (at >= 0) { gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, size, gl.FLOAT, false, row * 4, from * 4); } return at; }); return () => on.forEach(at => { if (at >= 0) gl.disableVertexAttribArray(at); }); };
  const PARTS: [string, number, number][] = [['q', 3, 0], ['a', 2, 3], ['b', 3, 5], ['k', 1, 8]];
  return { count: stars.length, draw(f, w, h) {
    const tall = w / h, a = arrows(f.starTime, f.lat); gl.viewport(0, 0, w, h); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); take(sky, f, tall, a); let off = feed(sky, quad, 2, ['p', 2, 0]); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); off();
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    if (f.lines || f.figure) { take(line, f, tall, a); off = feed(line, lines, 3, ['q', 3, 0]); const c = f.red ? [0.75, 0.1, 0.05] : [0.62, 0.72, 1]; if (f.lines) { gl.uniform4f(line.of('ink'), c[0], c[1], c[2], 0.3 * (1 - f.day * 0.6)); gl.drawArrays(gl.LINES, 0, many); } const r = f.figure ? runs[f.figure] : null; if (r) { gl.lineWidth(3); gl.uniform4f(line.of('ink'), f.red ? 1 : 1, f.red ? 0.2 : 0.82, f.red ? 0.1 : 0.45, 0.95); gl.drawArrays(gl.LINES, r[0], r[1]); gl.lineWidth(1); } off(); }
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE); take(dots, f, tall, a); off = feed(dots, table, ROW, ...PARTS); gl.drawArrays(gl.POINTS, 0, stars.length); off();
    if (f.bodies.length) { gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); const row = new Float32Array(f.bodies.length * ROW); f.bodies.forEach((b, i) => row.set([...b.q, b.size, 1, ...b.ink, b.kind], i * ROW)); gl.bindBuffer(gl.ARRAY_BUFFER, few); gl.bufferData(gl.ARRAY_BUFFER, row, gl.DYNAMIC_DRAW); take(dots, f, tall, a); off = feed(dots, few, ROW, ...PARTS); gl.drawArrays(gl.POINTS, 0, f.bodies.length); off(); }
    gl.flush(); gl.endFrameEXP?.(); } };
}
