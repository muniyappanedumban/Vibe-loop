// Light and colour for one's own photo (features.photoLight), and one picture across slides (features.swipeSplit); both OFF until the admin opens them.
// Pure: the shader and the sums. The drawing is lib/glBake, on this phone; the photo is not sent anywhere until the person uses it.
export type LightKey = 'ex' | 'co' | 'hi' | 'sh' | 'wa';
export type Light = Record<LightKey, number>;      // each -100 … 100, 0 = as it is
export const LIGHT_KEYS: LightKey[] = ['ex', 'co', 'hi', 'sh', 'wa'];
export const PLAIN_LIGHT: Light = { ex: 0, co: 0, hi: 0, sh: 0, wa: 0 };
export const isPlain = (l: Light) => LIGHT_KEYS.every(k => !l[k]);
export const clampLight = (v: number) => Math.max(-100, Math.min(100, Math.round(v)));
/** What the shader gets: -1 … 1. */
export const uniforms = (l: Light): Record<string, number> => Object.fromEntries(LIGHT_KEYS.map(k => [k, clampLight(l[k]) / 100]));
export const signed = (v: number) => (v > 0 ? `+${v}` : v < 0 ? `−${-v}` : '0');

// Light first (as a camera would), then contrast around the middle, then the bright and the dark parts by how bright each point is, then warm and cold.
export const LIGHT_FRAG = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform float ex; uniform float co; uniform float hi; uniform float sh; uniform float wa;
void main(){ vec3 c=texture2D(t,uv).rgb*pow(2.0,ex*1.2); c=(c-0.5)*(1.0+co*(co>0.0?0.9:0.6))+0.5; float g=clamp(dot(c,vec3(0.3,0.59,0.11)),0.0,1.0);
 c+=hi*0.35*smoothstep(0.45,1.0,g)+sh*0.35*(1.0-smoothstep(0.0,0.55,g))*smoothstep(0.0,0.06,g+0.03); c*=vec3(1.0+wa*0.18,1.0+wa*0.02,1.0-wa*0.18); gl_FragColor=vec4(clamp(c,0.0,1.0),1.0); }`;
/** The same sums on one point (0 … 1), so a test can check them. */
export function lit([r, g, b]: [number, number, number], l: Light): [number, number, number] {
  const u = uniforms(l), k = Math.pow(2, u.ex * 1.2), st = (a: number, z: number, x: number) => { const q = Math.max(0, Math.min(1, (x - a) / (z - a))); return q * q * (3 - 2 * q); };
  let c = [r, g, b].map(x => (x * k - 0.5) * (1 + u.co * (u.co > 0 ? 0.9 : 0.6)) + 0.5); const y = Math.max(0, Math.min(1, c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11));
  const add = u.hi * 0.35 * st(0.45, 1, y) + u.sh * 0.35 * (1 - st(0, 0.55, y)) * st(0, 0.06, y + 0.03); const w = [1 + u.wa * 0.18, 1 + u.wa * 0.02, 1 - u.wa * 0.18];
  return c.map((x, i) => Math.max(0, Math.min(1, (x + add) * w[i]))) as [number, number, number];
}

// ---------------- one picture across slides ----------------
export const SHAPES = { '4:5': 4 / 5, '1:1': 1, '3:4': 3 / 4 } as const;
export type Shape = keyof typeof SHAPES;
export const SLIDES = [2, 3, 4, 5, 6, 8, 10] as const;
/** The wide middle piece of the photo that n slides show, as shares of the photo: x, y, w, h from 0 to 1. */
export function strip(w: number, h: number, n: number, r: number): { x: number; y: number; w: number; h: number } {
  const want = n * r, have = w / h; return want >= have ? { x: 0, w: 1, h: have / want, y: (1 - have / want) / 2 } : { y: 0, h: 1, w: want / have, x: (1 - want / have) / 2 };
}
/** How many slides fit this photo best without losing much of it. */
export const bestSlides = (w: number, h: number, r: number) => [...SLIDES].sort((a, b) => { const lost = (n: number) => { const s = strip(w, h, n, r); return 1 - s.w * s.h; }; return lost(a) - lost(b) || a - b; })[0];
/** Pixels of one slide: never bigger than the photo gives, at most 1350 high. */
export function slideSize(w: number, h: number, n: number, r: number): { w: number; h: number } { const s = strip(w, h, n, r), high = Math.max(2, Math.min(1350, Math.round(s.h * h))); return { w: Math.max(2, Math.round(high * r)), h: high }; }
export const tooSmall = (w: number, h: number, n: number, r: number) => slideSize(w, h, n, r).h < 320;
/** uv goes from the bottom up in the shader; fl = 1 turns the picture the right way round where the drawing needs it. */
export const SLIDE_FRAG = 'precision highp float; varying vec2 uv; uniform sampler2D t; uniform float sx; uniform float sy; uniform float sw; uniform float sh; void main(){ gl_FragColor=vec4(texture2D(t,vec2(sx+uv.x*sw,sy+uv.y*sh)).rgb,1.0); }';
export const slideAt = (w: number, h: number, n: number, r: number, i: number): Record<string, number> => { const s = strip(w, h, n, r); return { sx: s.x + (s.w * i) / n, sy: s.y, sw: s.w / n, sh: s.h }; };      // the strip is centred up and down, so top-first or bottom-first is the same
