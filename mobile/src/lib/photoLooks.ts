// Photo Maker (owner yes 14 Dec 2026; server switch photoMaker, OFF): one's own photo as a comic, a sketch, a film still, a quote or a card.
// Pure: the shader of each theme and where every word goes. All of it is drawn on the phone; no model and no server makes the picture.
// The same draw steps and the same sheet as the Design maker (lib/designKinds, components/DesignSheet).
import { cardLines } from './cardLines';
import type { Op } from './designKinds';

export type Theme = 'comic' | 'sketchbook' | 'sketch' | 'coloursketch' | 'paint' | 'film' | 'quote' | 'poster' | 'festival' | 'birthday' | 'number' | 'photo';
export const SHEET = { w: 400, h: 500 }; export const SHEET_PX = { width: 1080, height: 1350 }; export const BAKE_MOST = 1400;

// px is one pixel of the new picture; u makes strokes and dots the same size on a small and a big photo (u = 1 at 600 pixels wide). k: strength 0 to 1.
const HEAD = `precision highp float; varying vec2 uv; uniform sampler2D t; uniform vec2 px; uniform float u; uniform float k;
float lum(vec3 c){ return dot(c,vec3(0.3,0.59,0.11)); }
vec3 at(vec2 o){ return texture2D(t,uv+o*px*u).rgb; }
vec3 blur(float r){ vec3 s=vec3(0.0); for(int i=-3;i<=3;i++){ for(int j=-3;j<=3;j++){ s+=at(vec2(float(i),float(j))*r); } } return s/49.0; }
vec2 spot(){ return uv/(px*u); }
float grain(){ return fract(sin(dot(floor(spot()),vec2(12.9898,78.233)))*43758.5453)-0.5; }`;
const PENCIL = `float a=lum(blur(0.34)); float b=lum(blur(2.0)); float g=lum(at(vec2(0.0))); float v=min(1.0,a/(b+0.004)); v=1.0-(1.0-v)*mix(1.1,3.6,k);
 if(g<0.37 && mod(spot().x+spot().y,6.0)<2.0) v-=0.09;`;
export const FRAG: Partial<Record<Theme, string>> = {
  comic: `${HEAD} void main(){ vec3 c=blur(0.67); float g=lum(c); float n=mix(6.0,3.0,k)-1.0; float l=floor(min(1.0,g*1.14+0.03)*n+0.5)/n; float m=l*0.75+g*0.25; vec2 q=mod(spot(),7.0)-3.5;
 float dots=(g<0.47 && dot(q,q)<(1.0-g)*9.0)?0.74:1.0; float e=lum(blur(1.0))-lum(blur(0.34)); gl_FragColor=vec4(e>mix(0.03,0.014,k)+0.02*g?vec3(0.06):clamp((vec3(m)+(c-vec3(g))*1.65)*dots,0.0,1.0),1.0); }`,
  sketch: `${HEAD} void main(){ ${PENCIL} v=clamp(min(0.97-(1.0-g)*0.2,v),0.07,1.0); gl_FragColor=vec4(v,v,v*0.98,1.0); }`,
  coloursketch: `${HEAD} void main(){ ${PENCIL} v=clamp(v,0.07,0.98); vec3 c=blur(0.67); gl_FragColor=vec4(v*min(vec3(0.99),vec3(0.36)+c*0.66+(c-vec3(lum(c)))*0.5),1.0); }`,
  paint: `${HEAD} void main(){ vec3 m0=vec3(0.0),m1=vec3(0.0),m2=vec3(0.0),m3=vec3(0.0); vec3 s0=vec3(0.0),s1=vec3(0.0),s2=vec3(0.0),s3=vec3(0.0); float r=mix(0.8,1.6,k);
 for(int i=0;i<=3;i++){ for(int j=0;j<=3;j++){ vec2 o=vec2(float(i),float(j))*r; vec3 c=at(-o); m0+=c; s0+=c*c; c=at(vec2(o.x,-o.y)); m1+=c; s1+=c*c; c=at(o); m2+=c; s2+=c*c; c=at(vec2(-o.x,o.y)); m3+=c; s3+=c*c; } }
 m0/=16.0; m1/=16.0; m2/=16.0; m3/=16.0; float a=lum(abs(s0/16.0-m0*m0)),b=lum(abs(s1/16.0-m1*m1)),c=lum(abs(s2/16.0-m2*m2)),d=lum(abs(s3/16.0-m3*m3));
 vec3 o=m0; float v=a; if(b<v){v=b;o=m1;} if(c<v){v=c;o=m2;} if(d<v){o=m3;} o=vec3(lum(o))+(o-vec3(lum(o)))*1.3; gl_FragColor=vec4(clamp(o*1.04+0.02+grain()*0.03,0.0,1.0),1.0); }`,
  film: `${HEAD} void main(){ vec3 c=at(vec2(0.0)); float g=lum(c); vec3 f=vec3(c.r*0.82+g*0.22,c.g*0.86+0.06,c.b*0.78+(1.0-g)*0.27); vec2 d=uv-vec2(0.5); float v=1.0-dot(d,d)*mix(0.6,1.5,k); gl_FragColor=vec4(clamp(mix(c,f,mix(0.5,1.0,k))*v+grain()*0.05,0.0,1.0),1.0); }`,
  poster: `${HEAD} void main(){ float n=mix(6.0,3.0,k)-1.0; float v=floor(lum(blur(0.67))*n+0.5)/n; gl_FragColor=vec4(0.08+0.92*v,min(1.0,0.16+0.67*v*v+0.08*v),0.43+0.08*v,1.0); }`,
};
FRAG.quote = FRAG.film; FRAG.sketchbook = FRAG.coloursketch;
export const strokes = (w: number) => Math.max(0.6, w / 600);

export const THEMES: { key: Theme; name: string; one: string; two: string; photoAlso?: boolean }[] = [
  { key: 'comic', name: 'Comic', one: 'First speech bubble', two: 'Second speech bubble' }, { key: 'sketchbook', name: 'Sketchbook', one: 'Title', two: 'Small line', photoAlso: true }, { key: 'sketch', name: 'Pencil sketch', one: 'Title', two: 'Small line' },
  { key: 'coloursketch', name: 'Colour sketch', one: 'Title', two: 'Small line' }, { key: 'paint', name: 'Painting', one: 'Title', two: 'Small line' }, { key: 'film', name: 'Film still', one: 'Words at the bottom', two: 'Second line' }, { key: 'quote', name: 'Quote', one: 'Your quote', two: 'Who said it' },
  { key: 'poster', name: 'Poster', one: 'Big title', two: 'Small line' }, { key: 'festival', name: 'Festival card', one: 'Greeting', two: 'From' }, { key: 'birthday', name: 'Birthday card', one: 'Name', two: 'From' }, { key: 'number', name: 'Birthday number', one: 'Age, for example 25', two: 'Name' }, { key: 'photo', name: 'Photo with words', one: 'Title', two: 'Small line' }];
export const ONE_MAX = 90, TWO_MAX = 60;

const INK = '#14193A';
const tidy = (s: string, n: number) => s.replace(/\s+/g, ' ').trim().slice(0, n);
type Txt = Extract<Op, { t: 'text' }>;
/** Lines of words around a middle height; the size goes down for a long text, so nothing leaves its box. */
export function words(text: string, x: number, mid: number, size: number, wide: number, max: number, o: Partial<Txt> & { fill: string }): Op[] {
  if (!text) return []; let z = size, L: string[] = []; const per = () => Math.max(4, Math.floor(wide / (z * 0.56)));
  for (; z > size * 0.55; z -= 1) { L = cardLines(text, per(), 99); if (L.length <= max) break; }
  L = cardLines(text, per(), max); const lh = z * 1.25; return L.map((l, i) => ({ t: 'text', x, y: mid + (i - (L.length - 1) / 2) * lh + z * 0.35, size: z, text: l, anchor: 'middle', weight: '700', ...o }));
}
/** A speech bubble: an outline box, a box inside it, and a tail pointing up to the person, so it never covers the face at the top. */
const bubble = (text: string, x: number, y: number, w: number, h: number, tail: number): Op[] => (!text ? [] : [
  { t: 'rect', x: x - 2.5, y: y - 2.5, w: w + 5, h: h + 5, r: 14, fill: INK }, { t: 'path', d: `M${x + tail - 3} ${y} L${x + tail + 14} ${y - 27} L${x + tail + 25} ${y} Z`, fill: INK }, { t: 'rect', x, y, w, h, r: 12, fill: '#FFFFFF' },
  { t: 'path', d: `M${x + tail + 1} ${y + 2} L${x + tail + 13} ${y - 20} L${x + tail + 21} ${y + 2} Z`, fill: '#FFFFFF' }, ...words(text, x + w / 2, y + h / 2, 17, w - 20, 3, { fill: INK, weight: '800' })]);

/** Every draw step of one picture, in order. The made picture is photo 0; the plain photo is photo 1 (only the sketchbook asks for it). */
export function photoOps(k: Theme, oneRaw: string, twoRaw: string, greet = 'Happy birthday'): Op[] {
  const { w, h } = SHEET, one = tidy(oneRaw, ONE_MAX), two = tidy(twoRaw, TWO_MAX), mid = w / 2; const full: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: '#FFFFFF' }, { t: 'photo', x: 0, y: 0, w, h, top: true }];
  const strip = (dark: string, op: number): Op[] => (one || two ? [{ t: 'rect', x: 0, y: h - 96, w, h: 96, fill: dark, opacity: op }, ...words(one, mid, two ? h - 60 : h - 48, 25, w - 40, 2, { fill: '#FFFFFF', weight: '800' }), ...words(two, mid, h - 20, 14, w - 40, 1, { fill: '#FFFFFF' })] : []);
  switch (k) {
    case 'comic': return [...full, ...bubble(one, 18, h - 178, 190, 66, 130), ...bubble(two, w - 198, h - 82, 180, 60, 30), { t: 'path', d: `M0 0 H${w} V${h} H0 Z M7 7 V${h - 7} H${w - 7} V7 Z`, fill: INK }];
    case 'sketchbook': { const H = 196; return [{ t: 'rect', x: 0, y: 0, w, h, fill: '#C9A77D' }, { t: 'rect', x: 12, y: 10, w: w - 24, h: h - 20, r: 8, fill: '#F4EEE0' }, { t: 'rect', x: 26, y: 24, w: w - 52, h: H + 12, fill: '#FFFFFF' }, { t: 'photo', x: 32, y: 30, w: w - 64, h: H, n: 1, top: true }, { t: 'rect', x: mid - 32, y: 17, w: 64, h: 15, fill: '#F5D77E', opacity: 0.75 },
      ...Array.from({ length: 10 }, (_, i) => ({ t: 'rect' as const, x: 38 + i * 35, y: 241, w: 4, h: 20, r: 2, fill: '#9AA0AE' })), { t: 'rect', x: 30.5, y: 268.5, w: w - 61, h: H - 25, fill: '#2B2622' }, { t: 'photo', x: 32, y: 270, w: w - 64, h: H - 28, top: true },
      ...words(one, mid, two ? 451 : 459, 19, w - 70, 1, { fill: '#2B2622', weight: '800' }), ...words(two, mid, 473, 13, w - 70, 1, { fill: '#5A5148' })]; }
    case 'film': return [{ t: 'rect', x: 0, y: 0, w, h, fill: '#000000' }, { t: 'photo', x: 0, y: 54, w, h: h - 108, top: true }, { t: 'rect', x: 0, y: 0, w, h: 54, fill: '#000000' }, { t: 'rect', x: 0, y: h - 54, w, h: 54, fill: '#000000' }, ...(one || two ? [{ t: 'rect' as const, x: 0, y: h - 110, w, h: 56, fill: '#000000', opacity: 0.35 }] : []), ...words(one, mid, two ? h - 91 : h - 82, 17, w - 40, 2, { fill: '#FFFFFF' }), ...words(two, mid, h - 66, 13, w - 40, 1, { fill: '#E6E8F2' })];
    case 'quote': return [...full, { t: 'rect', x: 0, y: h * 0.52, w, h: h * 0.48, fill: '#0E1838', opacity: 0.74 }, { t: 'rect', x: mid - 22, y: h * 0.57, w: 44, h: 3, r: 1.5, fill: '#60A5FA' }, ...words(one, mid, h * 0.74, 25, w - 50, 4, { fill: '#FFFFFF', weight: '800' }), ...words(two, mid, h * 0.93, 14, w - 50, 1, { fill: '#C9CEE0' })];
    case 'poster': return [...full, { t: 'rect', x: 0, y: h * 0.74, w, h: h * 0.26, fill: '#14287A' }, ...words(one.toUpperCase(), mid, two ? h * 0.845 : h * 0.87, 40, w - 76, 2, { fill: '#FFFFFF', weight: '800' }), ...words(two, mid, h * 0.955, 14, w - 40, 1, { fill: '#C9CEE0' })];
    case 'festival': return [{ t: 'rect', x: 0, y: 0, w, h, fill: '#B4232A' }, { t: 'rect', x: 10, y: 10, w: w - 20, h: h - 20, r: 10, fill: '#F2B632' }, { t: 'rect', x: 14, y: 14, w: w - 28, h: h - 28, r: 7, fill: '#B4232A' }, { t: 'photo', x: 28, y: 28, w: w - 56, h: 340, top: true },
      ...Array.from({ length: 12 }, (_, i) => ({ t: 'path' as const, d: `M${28 + i * 28.7} 368 L${42.3 + i * 28.7} 384 L${56.6 + i * 28.7} 368 Z`, fill: '#F2B632' })), ...words(one, mid, two ? 423 : 432, 27, w - 60, 2, { fill: '#FFFFFF', weight: '800' }), ...words(two, mid, 468, 14, w - 60, 1, { fill: '#FFE9B8' })];
    case 'birthday': return [{ t: 'rect', x: 0, y: 0, w, h, fill: '#FFF1F5' }, ...Array.from({ length: 26 }, (_, i) => ({ t: 'rect' as const, x: (i * 83) % 392, y: (i * 137) % 490, w: 8, h: 8, r: i % 3 ? 4 : 1, fill: ['#DB2777', '#2563EB', '#F59E0B', '#7C3AED'][i % 4], opacity: 0.6 })), { t: 'rect', x: 34, y: 34, w: w - 68, h: 336, r: 12, fill: '#FFFFFF' }, { t: 'photo', x: 42, y: 42, w: w - 84, h: 320, top: true },
      { t: 'rect', x: 34, y: 384, w: w - 68, h: 92, r: 12, fill: '#FFFFFF' }, ...words(greet, mid, 403, 16, w - 80, 1, { fill: '#DB2777' }), ...words(one, mid, two ? 430 : 438, 26, w - 80, 1, { fill: INK, weight: '800' }), ...words(two, mid, 460, 13, w - 80, 1, { fill: '#5B6480' })];
    case 'number': { const n = (one.match(/\d{1,3}/) ?? [''])[0], size = n.length > 2 ? 205 : n.length > 1 ? 300 : 400;      // the age is filled with the photo; bits of paper around it
      return [{ t: 'rect', x: 0, y: 0, w, h, fill: '#F1F5FF' }, ...Array.from({ length: 34 }, (_, i) => ({ t: 'rect' as const, x: (i * 97) % 390, y: i % 2 ? (i * 23) % 84 : 400 + ((i * 41) % 96), w: 7, h: 7, r: i % 3 ? 3.5 : 1, fill: ['#2563EB', '#DB2777', '#F59E0B', '#7C3AED'][i % 4], opacity: 0.55 })),
        ...words(greet, mid, 60, 24, w - 60, 1, { fill: '#2563EB', weight: '800' }), ...(n ? [{ t: 'photoText' as const, x: mid, y: 250 + size * 0.36, size, text: n, px: 0, py: 90, w, h: 320 }] : [{ t: 'photo' as const, x: 60, y: 100, w: w - 120, h: 290, top: true }]), ...words(two, mid, 446, 30, w - 60, 1, { fill: INK, weight: '800' })]; }
    default: return [...full, ...strip('#0E1838', k === 'sketch' ? 0.85 : 0.7)];
  }
}
/** What the server lets this person see, in its order, with the staff's own names. */
export type ThemeRow = { key: string; name: string };
export const openThemes = (rows: ThemeRow[] | undefined) => (rows ?? []).map(r => { const t = THEMES.find(x => x.key === r.key); return t ? { ...t, name: r.name || t.name } : null; }).filter((x): x is (typeof THEMES)[number] => !!x);
export const photoFile = (k: Theme) => `loopvib-${k}`;
