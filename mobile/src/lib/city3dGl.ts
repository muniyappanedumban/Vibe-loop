// Draws the 3D city of lib/city3d with WebGL 2: expo-gl (already in the app) on a phone, a canvas in a browser. No map package and no outside call.
// The shadows are drawn once for each light, not for every picture. A phone that can't do it throws, and the caller goes back to the flat map.
import { Platform } from 'react-native';
import { Cam, City, Corners, Light, Mover, SKY, STRIDE, drawMovers, eyeOf, flatLens, lookAt, movers, mul, viewOf } from './city3d';

const CANT = 'This phone can’t draw the 3D map';
const HEAD = '#version 300 es\nprecision highp float;precision highp int;';
const SHADE_V = `layout(location=0) in vec3 p;uniform mat4 S;void main(){gl_Position=S*vec4(p,1.);}`, SHADE_F = `out vec4 o;void main(){o=vec4(1.);}`;
const DRAW_V = `layout(location=0) in vec3 p;layout(location=1) in vec3 n;layout(location=2) in vec4 c;layout(location=3) in vec2 u;layout(location=4) in float k;uniform mat4 M,S;out vec3 N,C,X;out vec2 U;out float Z;out vec4 Q;
void main(){gl_Position=M*vec4(p,1.);N=n;C=pow(c.rgb,vec3(2.2));U=u;Z=k;X=p;Q=S*vec4(p+n*.35,1.);}`;
const DRAW_F = `in vec3 N,C,X;in vec2 U;in float Z;in vec4 Q;uniform vec3 E,D,A,B,L,F;uniform float G,P,Y,RL;uniform vec2 VP;uniform highp sampler2DShadow T;out vec4 o;
float hs(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1,0)),f.x),mix(hs(i+vec2(0,1)),hs(i+vec2(1,1)),f.x),f.y);}
void main(){vec3 c=C,glow=vec3(0.);int k=int(Z+.5);vec3 n=normalize(N);
if(k==1){vec2 q=vec2(U.x/3.1,U.y/3.1),w=fract(q);float id=hs(floor(q)+floor(X.xy/40.));float a=step(.28,w.x)*step(w.x,.72)*step(.34,w.y)*step(w.y,.78);c=mix(c,mix(vec3(.07,.1,.13),vec3(.2,.28,.33),id),a*.85);c*=1.-.25*step(w.y,.05);glow=vec3(1.,.72,.34)*a*step(id,G*.45)*G*.9;}
if(k==2){float d=step(.5,fract(U.x/9.));c=mix(c,vec3(.8),smoothstep(.16,.06,abs(abs(U.y)-1.9))*d*.7);c*=.9+.2*ns(X.xy*.7);glow=vec3(1.,.6,.25)*G*.05;}
if(k==3){c*=.78+.25*ns(X.xy*.03)+.2*ns(X.xy*.4);}
if(k==4){float r=smoothstep(.14,.06,abs(abs(U.y)-.75));float s=step(.6,fract(U.x/1.2))*step(abs(U.y),1.4);c=mix(c,vec3(.33,.31,.29),s*.6);c=mix(c,vec3(.16,.17,.19),r);}
if(k==6||k==7){float w=step(.42,U.y/3.2)*step(U.y/3.2,.78)*step(.15,fract(U.x/1.7));c=mix(c,vec3(.06,.09,.12),w);glow=vec3(1.,.85,.6)*w*G;if(k==7)c=mix(c,vec3(.02,.22,.42),step(U.y/3.4,.28));}
bool on=P<.5||(P<1.5?(k==4||k==7||k==8):(k==2||k==5||k==6));if(!on){c=mix(c,vec3(.40,.42,.47),.8);glow*=.2;}else if(P>.5&&(k==8||k==5||k==2))c=mix(c,P<1.5?vec3(.03,.12,.95):vec3(.98,.36,.02),.85);
vec3 q=Q.xyz/Q.w*.5+.5;float s=0.;int rr=RL>.5?2:1;for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){if(abs(i)<=rr&&abs(j)<=rr)s+=texture(T,vec3(q.xy+vec2(i,j)*Y,q.z-.0012));}s/=float((2*rr+1)*(2*rr+1));if(q.x<0.||q.x>1.||q.y<0.||q.y>1.)s=1.;
float l=max(dot(n,D),0.)*s;vec3 h=mix(B,L,n.z*.5+.5);vec3 Vv=normalize(E-X);float ao=1.-RL*.35*exp(-max(X.z,0.)/5.);float sp=RL*pow(max(dot(n,normalize(D+Vv)),0.),48.)*.35*s;c=c*(h*.95*ao+l*A)+A*sp*.25+glow;
float f=length(X-E);c=mix(c,F,1.-exp(-pow(f/mix(2900.,2300.,RL),2.2)));c*=.72;c=mix(c/(c+.9)*1.62,(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14)*1.12,RL);c=pow(max(c,0.),vec3(1./2.2));float g=dot(c,vec3(.3,.59,.11));c=mix(vec3(g),c,1.18);c*=1.-RL*.22*pow(length(gl_FragCoord.xy/max(VP,vec2(1.))-.5)*1.35,2.);c+=(hs(gl_FragCoord.xy)-.5)*.018*RL;o=vec4(c,1.);}`;
// RL (owner 29 Dec, features.photorealStyle): the photoreal look on the same engine: softer shadows (25 taps), a sun highlight, darkness where walls meet the ground, more air with distance, a film tone curve, a vignette and a little grain. Off = the picture as before.

export type Pick3d = 'metro' | 'road' | null;
/** Another look on the same engine (lib/scene3dGl: the places of the 3D story): its own light, its own moving parts and small lights. */
export type Art = { frag: string; sun: readonly [number, number, number]; set: (gl: any, at: (n: string) => any, cam: Cam, sec: number) => void; moving: (sec: number, V: Corners) => number; sparks: (sec: number, V: Corners, cam: Cam) => number };
export class Stage { art: Art | null; gl: any; city: City; moving: Mover[]; parts: Corners = new Corners(1 << 14); one: any; two: any; va: any; vb: any; bb: any; tex: any; fb: any; size: number; made: Light | null = null; S: Float32Array = new Float32Array(16);
  constructor(gl: any, city: City, moving: boolean, size: number, art: Art | null = null) { this.gl = gl; this.art = art; this.city = city; this.size = size; this.moving = moving ? movers(city.runs) : [];
    if (!gl?.createVertexArray || !gl.texStorage2D) throw new Error(CANT);
    const prog = (v: string, f: string) => { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const q = gl.createShader(t); gl.shaderSource(q, HEAD + s); gl.compileShader(q); if (!gl.getShaderParameter(q, gl.COMPILE_STATUS)) throw new Error(CANT); gl.attachShader(p, q); } gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(CANT); return p; };
    this.one = prog(SHADE_V, SHADE_F); this.two = prog(DRAW_V, art?.frag ?? DRAW_F);
    const list = () => { const v = gl.createVertexArray(), b = gl.createBuffer(); gl.bindVertexArray(v); gl.bindBuffer(gl.ARRAY_BUFFER, b); for (const [i, n, t, norm, o] of [[0, 3, gl.FLOAT, false, 0], [1, 3, gl.BYTE, true, 12], [4, 1, gl.UNSIGNED_BYTE, false, 15], [2, 4, gl.UNSIGNED_BYTE, true, 16], [3, 2, gl.FLOAT, false, 20]] as any[]) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, t, norm, STRIDE, o); } return [v, b]; };
    [this.va] = list(); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(city.buf), gl.STATIC_DRAW); [this.vb, this.bb] = list();
    this.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
    for (const [k, v] of [[gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.tex, 0); gl.drawBuffers?.([gl.NONE]); gl.readBuffer?.(gl.NONE);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error(CANT); gl.bindFramebuffer(gl.FRAMEBUFFER, null); }
  private shade(light: Light) { if (this.made === light) return; const gl = this.gl, sun = this.art?.sun ?? SKY[light].sun; this.S = mul(flatLens(1000, 10, 4000), lookAt([sun[0] * 2000, sun[1] * 2000, sun[2] * 2000], [0, 0, 0]));
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.viewport(0, 0, this.size, this.size); gl.clear(gl.DEPTH_BUFFER_BIT); gl.useProgram(this.one); gl.uniformMatrix4fv(gl.getUniformLocation(this.one, 'S'), false, this.S); gl.bindVertexArray(this.va); gl.drawArrays(gl.TRIANGLES, 0, this.city.count); this.made = light; }
  /** into: null = the screen. Gives back the view, so places can be put over the picture. */
  draw(cam: Cam, light: Light, sec: number, w: number, h: number, pick: Pick3d = null, into: any = null, real = false): Float32Array { const gl = this.gl, k = SKY[light]; gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); this.shade(light);
    const M = viewOf(cam, w / h), P = this.two, u = (n: string) => gl.getUniformLocation(P, n); gl.bindFramebuffer(gl.FRAMEBUFFER, into); gl.viewport(0, 0, w, h); const f = k.fog.map(x => Math.pow(x * 0.72 / (x * 0.72 + 0.9) * 1.62, 1 / 2.2)); gl.clearColor(f[0], f[1], f[2], 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.useProgram(P); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.uniform1i(u('T'), 0); gl.uniformMatrix4fv(u('M'), false, M); gl.uniformMatrix4fv(u('S'), false, this.S);
    const v3 = (n: string, v: readonly number[]) => gl.uniform3f(u(n), v[0], v[1], v[2]); v3('E', eyeOf(cam)); v3('D', k.sun); v3('A', k.warm); v3('B', k.low); v3('L', k.high); v3('F', k.fog); gl.uniform1f(u('G'), k.lit); gl.uniform1f(u('P'), pick === 'metro' ? 1 : pick === 'road' ? 2 : 0); gl.uniform1f(u('Y'), 1.3 / this.size); gl.uniform1f(u('RL'), real ? 1 : 0); gl.uniform2f(u('VP'), w, h);
    this.art?.set(gl, u, cam, sec); gl.bindVertexArray(this.va); gl.drawArrays(gl.TRIANGLES, 0, this.city.count);
    const more = (n: number) => { gl.bindVertexArray(this.vb); gl.bindBuffer(gl.ARRAY_BUFFER, this.bb); gl.bufferData(gl.ARRAY_BUFFER, this.parts.u8.subarray(0, n * STRIDE), gl.DYNAMIC_DRAW); gl.drawArrays(gl.TRIANGLES, 0, n); };
    if (this.art) { const n = this.art.moving(sec, this.parts); if (n) more(n); const m = this.art.sparks(sec, this.parts, cam); if (m) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); more(m); gl.depthMask(true); gl.disable(gl.BLEND); } }
    if (this.moving.length) { more(drawMovers(this.moving, sec, this.parts)); }
    gl.bindVertexArray(null); gl.flush(); gl.endFrameEXP?.(); return M; }
}
export const shadowSize = () => (Platform.OS === 'web' ? 4096 : 2048);

/** A second, unseen picture for the map video: one JPEG (base64) for each moment of the flight. */
export type Film = { shot: (cam: Cam, light: Light, sec: number) => Promise<string>; close: () => void };
export async function openFilm(city: City, moving: boolean, w: number, h: number, art?: (gl: any) => Promise<Art>, real = false): Promise<Film> {
  if (Platform.OS === 'web') { const cv: any = (globalThis as any).document.createElement('canvas'); cv.width = w; cv.height = h; const gl = cv.getContext('webgl2', { antialias: true, preserveDrawingBuffer: true }); if (!gl) throw new Error(CANT); const st = new Stage(gl, city, moving, 4096, art ? await art(gl) : null);
    return { shot: async (c, l, s) => { st.draw(c, l, s, w, h, null, null, real); await new Promise(ok => setTimeout(ok, 0)); return cv.toDataURL('image/jpeg', 0.75).split(',')[1]; }, close: () => gl.getExtension('WEBGL_lose_context')?.loseContext() }; }
  const { GLView } = require('expo-gl'); const FS = require('expo-file-system/legacy'); const gl: any = await GLView.createContextAsync();
  try { const st = new Stage(gl, city, moving, 2048, art ? await art(gl) : null); const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); const out = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, out); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, out, 0);
    const rb = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb); if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error(CANT);
    return { shot: async (c, l, s) => { st.draw(c, l, s, w, h, null, fb, real); const p = await GLView.takeSnapshotAsync(gl, { framebuffer: fb, rect: { x: 0, y: 0, width: w, height: h }, format: 'jpeg', compress: 0.75 }); const b = await FS.readAsStringAsync(p.uri, { encoding: 'base64' }); FS.deleteAsync(p.uri, { idempotent: true }).catch(() => {}); return b; },
      close: () => { GLView.destroyContextAsync(gl).catch(() => {}); } };
  } catch (e) { try { await GLView.destroyContextAsync(gl); } catch {} throw e; }
}
