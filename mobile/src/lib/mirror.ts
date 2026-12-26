// Mirror lens (features.mirrorLens, OFF): the photo folded into a turning pattern. One shader for the live picture and the finished photo.
// n: mirrors, z: how large the photo is in it, a: how far it is turned, X Y: the part of the photo in the middle.
export const MIRROR = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform vec2 px; uniform float n; uniform float z; uniform float a; uniform float X; uniform float Y;
vec2 back(vec2 q){ return 1.-abs(mod(q,2.)-1.); }
void main(){ vec2 s=1./px; vec2 p=(uv-.5)*s/min(s.x,s.y); float r=length(p),w=3.14159265/n,g=mod(atan(p.y,p.x)-a,2.*w); g=abs(g-w); float k=a*.5; vec2 d=r*vec2(cos(g+k),sin(g+k))/z; d*=vec2(min(s.x,s.y))/s; gl_FragColor=vec4(texture2D(t,back(vec2(X,Y)+d)).rgb,1.); }`;
export type Mirror = { n: number; zoom: number; turn: number; x: number; y: number };
export const mirrorNumbers = (m: Mirror): Record<string, number> => ({ n: Math.max(2, Math.min(14, Math.round(m.n))), z: Math.max(0.6, Math.min(3, m.zoom / 100)), a: m.turn % (Math.PI * 4), X: m.x, Y: m.y });
