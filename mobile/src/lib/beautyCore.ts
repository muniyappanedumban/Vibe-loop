// Beauty / portrait / face-light looks (owner decision 11, L576; features.beautyFilters, OFF; expo-gl). Pure part: the looks,
// their shaders and the output size, so node tests can check them. The GL bake is lib/beautyBake.ts.
export type BeautyLook = 'smooth' | 'portrait' | 'facelight';
export const BEAUTY_LOOKS: { key: BeautyLook; name: string }[] = [
  { key: 'smooth', name: 'Smooth skin' }, { key: 'portrait', name: 'Portrait blur' }, { key: 'facelight', name: 'Face light' },
];
export const MAX_SIDE = 2048;      // phones' GL textures; bigger photos are scaled down to this for the bake
export function bakeSize(w: number, h: number): { w: number; h: number } {
  if (!(w > 0 && h > 0)) return { w: 0, h: 0 };
  const k = Math.min(1, MAX_SIDE / Math.max(w, h)); return { w: Math.round(w * k), h: Math.round(h * k) };
}
export const VERT = `attribute vec2 p; varying vec2 uv; void main(){ uv = vec2((p.x+1.0)/2.0, 1.0-(p.y+1.0)/2.0); gl_Position = vec4(p,0.0,1.0); }`;
const HEAD = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform vec2 px;
vec3 blur(float r){ vec3 s=vec3(0.0); float n=0.0; for(int i=-3;i<=3;i++){ for(int j=-3;j<=3;j++){ vec2 o=vec2(float(i),float(j))*px*r; s+=texture2D(t,uv+o).rgb; n+=1.0; } } return s/n; }`;
export const FRAG: Record<BeautyLook, string> = {
  // a light edge-keeping smooth: blur only where the colour is close to the pixel (skin), keep edges (eyes, hair)
  smooth: `${HEAD} void main(){ vec3 c=texture2D(t,uv).rgb; vec3 b=blur(1.5); float d=distance(c,b); float k=0.65*(1.0-smoothstep(0.04,0.16,d)); gl_FragColor=vec4(mix(c,b,k),1.0); }`,
  // a soft background: sharp in the middle oval, blurred toward the edges
  portrait: `${HEAD} void main(){ vec3 c=texture2D(t,uv).rgb; vec3 b=blur(4.0); vec2 q=(uv-vec2(0.5,0.45))/vec2(0.32,0.38); float m=smoothstep(0.85,1.35,length(q)); gl_FragColor=vec4(mix(c,b,m),1.0); }`,
  // a warm light on the middle of the frame, where a face usually is
  facelight: `${HEAD} void main(){ vec3 c=texture2D(t,uv).rgb; vec2 q=(uv-vec2(0.5,0.42))/vec2(0.38,0.42); float m=1.0-smoothstep(0.2,1.1,length(q)); vec3 l=c*1.16+vec3(0.035,0.02,0.0); gl_FragColor=vec4(mix(c,clamp(l,0.0,1.0),m*0.8),1.0); }`,
};
