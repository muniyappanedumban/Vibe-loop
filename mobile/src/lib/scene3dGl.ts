// The light, the sky, the floor pattern and the person's photos for the 3D story (lib/scene3d), on the engine of the 3D city (lib/city3dGl).
import { Platform } from 'react-native';
import { type Cam, type V3, eyeOf } from './city3d';
import type { Art } from './city3dGl';
import { type Hour, type Place3d, S, SORT } from './scene3d';
import { patternMask } from './scenePatterns';

const unit = (v: V3): V3 => { const l = Math.hypot(...v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const lin = (c: number): V3 => [c >> 16 & 255, c >> 8 & 255, c & 255].map(x => Math.pow(x / 255, 2.2)) as V3;
type Light3 = { sun: V3; warm: V3; low: V3; high: V3; top: V3; edge: V3; stars: number };
export const LIGHT3: Record<Hour, Light3> = {
  day: { sun: unit([14, -16, 24]), warm: [1.95, 1.8, 1.52], low: [0.36, 0.3, 0.25], high: [0.62, 0.7, 0.84], top: lin(0x3f86d8), edge: lin(0xcfe6fb), stars: 0 },
  evening: { sun: unit([-18, -10, 9]), warm: [2.7, 1.55, 0.9], low: [0.34, 0.2, 0.2], high: [0.56, 0.46, 0.7], top: lin(0x4b3a86), edge: lin(0xff9d6e), stars: 0.15 },
  night: { sun: unit([-10, -12, 20]), warm: [0.36, 0.44, 0.8], low: [0.1, 0.07, 0.1], high: [0.15, 0.18, 0.36], top: lin(0x050a24), edge: lin(0x1c2c63), stars: 1 } };
const LAMPS = 6;
const F = `in vec3 N,C,X;in vec2 U;in float Z;in vec4 Q;uniform vec3 E,D,A,B,L,TOP,EDGE;uniform float Y,W,STAR,RL;uniform vec2 VP;uniform vec4 J[${LAMPS}];uniform vec3 K[${LAMPS}];uniform vec3 SZ;uniform highp sampler2DShadow T;uniform sampler2D H,P0,P1,P2;out vec4 o;
float hs(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1,0)),f.x),mix(hs(i+vec2(0,1)),hs(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){return ns(p)*.5+ns(p*2.1)*.27+ns(p*4.3)*.15+ns(p*8.7)*.08;}
vec3 tone(vec3 c){c*=.78;c=mix(c/(c+.9)*1.66,(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14)*1.14,RL);c=pow(max(c,0.),vec3(1./2.2));float g=dot(c,vec3(.3,.59,.11));c=mix(vec3(g),c,1.14);c*=1.-RL*.2*pow(length(gl_FragCoord.xy/max(VP,vec2(1.))-.5)*1.35,2.);return c+(hs(gl_FragCoord.xy)-.5)*.016*RL;}
vec3 air(vec3 d){float h=max(d.z,0.);vec3 c=mix(EDGE,TOP,smoothstep(0.,.55,h));vec2 q=d.xy/(h+.22);float m=smoothstep(.48,.78,fb(q*1.25+W*.012))*smoothstep(.02,.22,h);c=mix(c,mix(EDGE,vec3(1.),.65),m*(STAR>.9?.12:.75));
if(STAR>0.){vec2 g=vec2(atan(d.y,d.x)*60.,asin(clamp(d.z,-1.,1.))*60.);float s=hs(floor(g));float r=length(fract(g)-.5);c+=vec3(.9,.95,1.)*step(.985,s)*smoothstep(.3,.05,r)*STAR*(.6+.4*sin(W*2.+s*900.))*(1.-m);}
if(STAR>.9){float k=dot(d,normalize(vec3(.28,.84,.46)));c+=vec3(1.,.95,.8)*smoothstep(.9988,.9991,k)*1.6+vec3(.5,.55,.8)*pow(max(k,0.),260.)*.5;}return c;}
vec4 pic(int i,vec2 u){float has=i==0?SZ.x:i==1?SZ.y:SZ.z;vec2 q=has>.8?vec2((u.x-.5)*.8/has+.5,u.y):vec2(u.x,(u.y-.5)*has/.8+.5);return i==0?texture(P0,q):i==1?texture(P1,q):texture(P2,q);}
void main(){int k=int(Z+.5);if(k==16){float r=length(U-.5)*2.;float g=pow(max(0.,1.-r),2.2);o=vec4(C*g,0.);return;}
vec3 V=normalize(E-X);if(k==12){o=vec4(tone(air(-V)),1.);return;}
vec3 n=normalize(N),c=C,glow=vec3(0.);float gloss=0.;if(dot(n,V)<0.)n=-n;
if(k==11){float a=texture(H,U).r;if(a<.35)discard;}
if(k==10){c=pow(pic(int(floor(U.x*.5+.001)),vec2(fract(U.x),U.y)).rgb,vec3(2.2));glow=c*.35;}
if(k==9)glow=c*1.5;
if(k==15){vec2 q=U/1.7;q.x+=step(1.,mod(q.y,2.))*.5;vec2 f=fract(q);float e=min(min(f.x,1.-f.x),min(f.y,1.-f.y));c*=.82+.3*hs(floor(q))+.1*ns(U*9.);c*=.62+.38*smoothstep(.0,.035+length(X-E)*.00004,e);gloss=.12;}
if(k==13){vec2 q=X.xy/${S}.;float a=sin(q.x*1.7+W*1.2+fb(q*.6)*5.),b=sin(q.y*2.3+W*1.5+fb(q*.5+7.)*6.);n=normalize(vec3(a*.09+ns(q*6.+W)*.06-.03,b*.11,1.));gloss=1.;}
if(k==14)gloss=.8;
if(k==17){n=normalize(n+vec3(sin(U.x*18.+W*1.4)*.45,0.,0.));}
if(k==18){float s=step(.5,fract(U.x*3.+abs(U.y)*1.2));c*=.86+.2*s;glow=c*.06;}
if(k==0||k==11)c*=.95+.1*ns(X.xy*.5+X.z*.4);
vec3 q=Q.xyz/Q.w*.5+.5;float s=0.;int rr=RL>.5?2:1;for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){if(abs(i)<=rr&&abs(j)<=rr)s+=texture(T,vec3(q.xy+vec2(i,j)*Y*1.3,q.z-.0009));}s/=float((2*rr+1)*(2*rr+1));if(q.x<0.||q.x>1.||q.y<0.||q.y>1.)s=1.;
float l=max(dot(n,D),0.)*s;vec3 h=mix(B,L,n.z*.5+.5)*(1.-RL*.3*exp(-max(X.z,0.)/6.));vec3 sum=h+l*A;
for(int i=0;i<${LAMPS};i++){if(J[i].w<=0.)continue;vec3 d=J[i].xyz-X;float r=length(d),f=max(0.,1.-r/J[i].w);sum+=K[i]*f*f*(.35+.65*max(dot(n,d/r),0.))*2.2;}
vec3 R=reflect(-V,n);float fr=pow(1.-max(dot(n,V),0.),4.);vec3 spec=vec3(0.);if(gloss>0.){spec=air(vec3(R.xy,abs(R.z)))*gloss*(.1+.6*fr)+A*pow(max(dot(R,D),0.),60.)*s*gloss*.7;}
c=c*sum+glow+spec;float f=length(X-E);c=mix(c,EDGE,(1.-exp(-pow(f/2300.,2.6)))*(k==13?.6:1.));o=vec4(tone(c),1.);}`;

/** A picture of the person's own, ready to put on a wall. */
export type Shot = { uri: string; w: number; h: number };
const load = (uri: string) => new Promise<any>((ok, no) => { const i = new (globalThis as any).Image(); i.crossOrigin = 'anonymous'; i.onload = () => ok(i); i.onerror = () => no(new Error('That photo could not be opened')); i.src = uri; });

/** Everything the engine needs for one place. The textures live with `gl`, so a new picture surface makes them again. */
export const artOf = (p: Place3d, hour: Hour, pattern: string, shots: Shot[]) => async (gl: any): Promise<Art> => { const k = LIGHT3[hour];
  const tex = (unitNo: number, fill: () => void, soft = true) => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unitNo); gl.bindTexture(gl.TEXTURE_2D, t); fill(); for (const [a, b] of [[gl.TEXTURE_MIN_FILTER, soft ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, a, b); if (soft) gl.generateMipmap(gl.TEXTURE_2D); return t; };
  const mask = patternMask(pattern, 512), rgba = new Uint8Array(mask.length * 4); for (let i = 0; i < mask.length; i++) { rgba[i * 4] = rgba[i * 4 + 1] = rgba[i * 4 + 2] = mask[i]; rgba[i * 4 + 3] = 255; }
  const hold = [tex(1, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 512, 512, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgba))]; const wide = [0.8, 0.8, 0.8];
  for (let i = 0; i < 3; i++) { const s = shots[i]; let img: any = null; if (s) { try { img = Platform.OS === 'web' ? await load(s.uri) : { localUri: s.uri }; wide[i] = s.w / Math.max(1, s.h); } catch { img = null; } }
    hold.push(tex(2 + i, () => (img ? gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img) : gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([190, 150, 110, 255]))), false)); }
  return { frag: F, sun: k.sun, moving: p.moving,
    set: (g, u, _cam, sec) => { const v3 = (n: string, v: readonly number[]) => g.uniform3f(u(n), v[0], v[1], v[2]); v3('D', k.sun); v3('A', k.warm); v3('B', k.low); v3('L', k.high); v3('TOP', k.top); v3('EDGE', k.edge); v3('SZ', wide); g.uniform1f(u('W'), sec); g.uniform1f(u('STAR'), k.stars);
      const J = new Float32Array(LAMPS * 4), K = new Float32Array(LAMPS * 3); p.lamps.forEach((l, i) => { J.set([l.x * S, -l.z * S, l.y * S, l.far * S], i * 4); const c = lin(l.col), w = l.k * (1 + Math.sin(sec * 7 + i * 2) * 0.04); K.set([c[0] * w, c[1] * w, c[2] * w], i * 3); }); g.uniform4fv(u('J[0]'), J); g.uniform3fv(u('K[0]'), K);
      hold.forEach((t, i) => { g.activeTexture(g.TEXTURE1 + i); g.bindTexture(g.TEXTURE_2D, t); }); g.uniform1i(u('H'), 1); for (let i = 0; i < 3; i++) g.uniform1i(u(`P${i}`), 2 + i); },
    sparks: (sec, V, cam: Cam) => { const e = eyeOf(cam), f = unit([cam.x - e[0], cam.y - e[1], cam.z - e[2]]), r = unit([f[1], -f[0], 0]), up: V3 = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]; return p.sparks(sec, V, r, up); } }; };
export const KINDS_OK = Object.values(SORT).every(x => x === 0 || x > 8);      // the city's own kinds are 1 to 8
