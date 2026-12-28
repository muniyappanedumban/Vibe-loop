// One filter catalog (features.filterCatalog, OFF; backend/app/filter_catalog.py is the server side and holds the same rows): the 71 photo
// filters and 54 video presets of the owner-approved preview. The phone draws them, so any viewer sees the look without asking the server.
// React Native has no CSS filter and the app has no colour-matrix library, so brightness, contrast, saturation, sepia, grayscale and hue
// are APPROXIMATED with see-through colour layers, like every Vibe Lens; the wash is drawn without its blend mode, grain is left out,
// blur only works on photos. Preview rows that already were lenses (Raw, Golden Hour, …) keep their lens key and are drawn as that lens.
// Pure, so test/filterCatalog.test.ts covers it.
type Row = [string, string, number, number, number, number, number, number, number, string, number, number, string];
export const CATS = ['Natural', 'Cinematic', 'Portrait', 'Vintage', 'Warm', 'Cool', 'Dreamy', 'Dark', 'Festival', 'Travel', 'Food', 'Night', 'Artistic', 'Premium'] as const;
export const PHOTO: Row[] = [
  ["Raw","Natural",1,1,1,0,0,0,0,"",0,0,""],
  ["Clear Sky","Natural",1.05,1.05,1.1,0,0,0,0,"",0,0,""],
  ["Banyan Shade","Natural",0.97,1.08,1.05,-6,0.05,0,0,"#2f6b3a@0.08@soft-light",0.15,0,""],
  ["Riverbank","Natural",1.03,0.98,1.15,8,0,0,0,"#5fb0c9@0.07@overlay",0,0,""],
  ["Soft Morning","Natural",1.08,0.94,1.02,0,0.06,0,0,"#ffe9c7@0.12@soft-light",0,0,""],
  ["Cinematic","Cinematic",0.95,1.2,0.9,-8,0.1,0,0,"#0e6f75@0.14@soft-light",0.35,0.1,"bars"],
  ["Cinema Bars","Cinematic",1,1.12,1,0,0,0,0,"",0.2,0,"bars"],
  ["Teal Talkies","Cinematic",0.98,1.25,1.1,-14,0,0,0,"#13868f@0.18@overlay",0.3,0.05,""],
  ["Single Screen","Cinematic",0.92,1.3,0.85,4,0.18,0,0,"#5a3a1a@0.12@multiply",0.45,0.18,"bars"],
  ["Interval","Cinematic",1.02,1.15,0.75,-20,0.05,0,0,"#2a3d6e@0.15@soft-light",0.25,0.06,""],
  ["Kajal","Portrait",1.02,1.18,0.95,0,0.08,0,0,"#3a2030@0.08@soft-light",0.3,0,""],
  ["Haldi Glow","Portrait",1.08,1.02,1.12,-4,0.12,0,0,"#ffcf5a@0.12@soft-light",0.1,0,""],
  ["Mehndi Skin","Portrait",1.04,1.05,1.05,-10,0.2,0,0,"#a8642a@0.1@soft-light",0.15,0,""],
  ["Studio Soft","Portrait",1.1,0.92,0.98,0,0.04,0,0.3,"#ffffff@0.08@screen",0,0,""],
  ["Jasmine","Portrait",1.12,0.95,0.9,0,0.02,0,0,"#fff4e8@0.15@soft-light",0.05,0,""],
  ["Snapshot","Vintage",1.05,0.92,0.85,0,0.3,0,0,"#f6d9a8@0.16@multiply",0.3,0.2,"polaroid"],
  ["Film Strip","Vintage",1,1.08,0.9,0,0.22,0,0,"#c9984f@0.1@soft-light",0.3,0.3,"film"],
  ["Doordarshan","Vintage",1.04,0.85,0.7,10,0.25,0,0.4,"#7fa4a0@0.14@overlay",0.4,0.4,""],
  ["Ambassador","Vintage",0.98,1.05,0.8,-8,0.4,0,0,"#d6a35b@0.12@multiply",0.35,0.22,""],
  ["Old Bazaar","Vintage",1.02,1.12,0.65,0,0.55,0,0,"",0.45,0.28,""],
  ["Cassette","Vintage",1.06,0.9,1.15,16,0.15,0,0,"#e07ab0@0.08@screen",0.25,0.25,""],
  ["Golden Hour","Warm",1.06,1.05,1.2,-10,0.18,0,0,"#ffb347@0.18@soft-light",0.2,0,""],
  ["Chai Tone","Warm",1.02,1.04,0.95,-5,0.35,0,0,"#b57a3c@0.15@multiply",0.2,0.05,""],
  ["Diya Glow","Warm",1,1.1,1.25,-15,0.25,0,0,"#ff8a2a@0.2@overlay",0.45,0,""],
  ["Thar Dusk","Warm",0.98,1.15,1.15,-18,0.3,0,0,"#d9622b@0.16@soft-light",0.3,0.08,""],
  ["Saffron","Warm",1.04,1.06,1.35,-8,0.1,0,0,"#ff9933@0.14@overlay",0.1,0,""],
  ["Monsoon","Cool",0.96,1.08,0.85,12,0,0,0,"#3c6e8f@0.18@soft-light",0.25,0.06,""],
  ["Nilgiri Mist","Cool",1.08,0.88,0.8,18,0,0,0.4,"#c8e3ef@0.2@screen",0.1,0,""],
  ["Mint Haze","Cool",1.06,0.95,0.95,30,0,0,0,"#9be3c4@0.14@soft-light",0.1,0,""],
  ["Marina Dawn","Cool",1.05,1,1.05,22,0,0,0,"#7fb8e6@0.16@overlay",0.15,0,""],
  ["Ladakh Ice","Cool",1.1,1.12,0.75,25,0,0.1,0,"#dff2ff@0.15@soft-light",0.05,0,""],
  ["Sparkle","Dreamy",1.1,0.95,1.2,0,0,0,0.2,"#ffd6f0@0.15@screen",0.1,0.12,""],
  ["Dusk Drift","Dreamy",1.02,0.92,1.1,-25,0.1,0,0.3,"#c77dff@0.16@soft-light",0.25,0,""],
  ["Lotus Pond","Dreamy",1.08,0.9,1.05,-35,0,0,0.5,"#f7b2d9@0.18@screen",0.1,0,""],
  ["Cloud Nine","Dreamy",1.15,0.85,0.9,10,0,0,0.6,"#ffffff@0.18@screen",0,0,""],
  ["Rose Water","Dreamy",1.06,0.95,1,-12,0.08,0,0.2,"#ff9fb8@0.14@soft-light",0.15,0,""],
  ["Noir","Dark",1,1.3,0,0,0,1,0,"",0.4,0.15,""],
  ["Kolam Ink","Dark",1.05,1.5,0,0,0,1,0,"",0.25,0,""],
  ["Amavasya","Dark",0.78,1.25,0.8,6,0,0,0,"#0b1030@0.25@multiply",0.55,0.1,""],
  ["Charcoal","Dark",0.9,1.15,0.4,0,0.1,0.5,0,"",0.4,0.2,""],
  ["Shadow Play","Dark",0.85,1.4,0.9,-6,0,0,0,"#1a0f22@0.2@multiply",0.6,0,""],
  ["Rangoli","Festival",1.05,1.15,1.6,0,0,0,0,"#ff3e8a@0.08@overlay",0.15,0,""],
  ["Holi Splash","Festival",1.08,1.1,1.8,20,0,0,0,"#ffe14a@0.1@overlay",0.05,0,""],
  ["Diwali Night","Festival",0.95,1.2,1.4,-12,0.15,0,0,"#ffae00@0.18@screen",0.45,0,""],
  ["Pongal Sun","Festival",1.1,1.05,1.3,-6,0.12,0,0,"#ffd166@0.15@soft-light",0.1,0,""],
  ["Onam Bloom","Festival",1.05,1.08,1.45,-20,0,0,0,"#ffb703@0.1@overlay",0.12,0,""],
  ["Malabar Green","Travel",1.02,1.08,1.25,-18,0,0,0,"#2f8f4e@0.12@soft-light",0.12,0,""],
  ["Ghat Road","Travel",1,1.12,1.1,-8,0.08,0,0,"#6b8f3a@0.1@soft-light",0.25,0.05,""],
  ["Backwater","Travel",1.04,1,1.15,14,0,0,0,"#3aa38f@0.14@soft-light",0.1,0,""],
  ["Desert Sun","Travel",1.08,1.1,1.05,-14,0.22,0,0,"#e9a75b@0.15@overlay",0.2,0,""],
  ["Hill Station","Travel",1.06,1.02,0.95,10,0,0,0,"#b9d7e8@0.12@screen",0.08,0,""],
  ["Filter Coffee","Food",1,1.15,1.05,-8,0.28,0,0,"#6f4422@0.12@multiply",0.25,0,""],
  ["Masala Pop","Food",1.06,1.12,1.45,-6,0.05,0,0,"#ff7b2a@0.08@overlay",0.1,0,""],
  ["Banana Leaf","Food",1.04,1.08,1.3,-24,0,0,0,"#4caf50@0.08@soft-light",0.1,0,""],
  ["Mithai","Food",1.1,1,1.2,-4,0.1,0,0,"#ffd1a6@0.14@soft-light",0.05,0,""],
  ["Tandoor","Food",0.98,1.18,1.2,-14,0.25,0,0,"#c0392b@0.1@overlay",0.3,0,""],
  ["Neon Gali","Night",0.95,1.25,1.5,-30,0,0,0,"#e0457b@0.15@screen",0.4,0.08,""],
  ["Metro Line","Night",0.9,1.2,1.1,40,0,0,0,"#3b3fb6@0.2@soft-light",0.4,0.1,""],
  ["Street Lamp","Night",0.95,1.15,1.05,-16,0.3,0,0,"#ff9e3d@0.18@overlay",0.5,0.12,""],
  ["Moonlit","Night",0.88,1.1,0.6,24,0,0,0,"#5f74c9@0.22@soft-light",0.45,0.08,""],
  ["Late Show","Night",0.86,1.3,1.2,-40,0,0,0,"#7a2bb5@0.18@screen",0.5,0.15,""],
  ["Madhubani","Artistic",1.05,1.4,1.5,-10,0.2,0,0,"#d4462b@0.1@multiply",0.2,0,""],
  ["Warli","Artistic",1.1,1.6,0.2,0,0.5,0,0,"#8a4b2a@0.18@multiply",0.2,0,""],
  ["Pichwai","Artistic",1.02,1.2,1.3,160,0,0,0,"#1e6b6b@0.12@overlay",0.2,0,""],
  ["Watercolour","Artistic",1.12,0.85,1.3,0,0,0,0.8,"#ffffff@0.12@screen",0,0.2,""],
  ["Pop Poster","Artistic",1.05,1.7,2,0,0,0,0,"",0,0,""],
  ["Royal Velvet","Premium",0.97,1.18,1.1,-22,0.1,0,0,"#5a1846@0.16@soft-light",0.35,0.05,""],
  ["Peacock","Premium",1.02,1.15,1.35,28,0,0,0,"#0b7a75@0.14@overlay",0.25,0,""],
  ["Zari Gold","Premium",1.05,1.12,1.15,-12,0.3,0,0,"#d4af37@0.18@soft-light",0.3,0.04,""],
  ["Indigo Silk","Premium",0.98,1.15,1.05,30,0,0,0,"#3b3fb6@0.18@soft-light",0.3,0,""],
  ["Marble Palace","Premium",1.12,1.05,0.7,0,0.1,0,0,"#fdf6ec@0.16@soft-light",0.15,0.05,""],
];
export const VIDEO: Row[] = [
  ["Clean Cut","Natural",1,1.04,1.05,0,0,0,0,"",0,0,""],
  ["True Tone","Natural",1.02,1,1,0,0.03,0,0,"",0,0,""],
  ["Daylight Doc","Natural",1.05,1.08,1.08,4,0,0,0,"",0.1,0,""],
  ["Vlog Bright","Natural",1.1,1.02,1.12,0,0,0,0,"#ffffff@0.06@screen",0,0,""],
  ["Street Doc","Natural",0.98,1.15,0.9,0,0.05,0,0,"",0.25,0.08,""],
  ["Blockbuster","Cinematic",0.95,1.25,1.05,-12,0,0,0,"#138a8f@0.16@overlay",0.35,0.06,"bars"],
  ["Premiere","Cinematic",0.93,1.3,0.9,-6,0.08,0,0,"#22385e@0.14@soft-light",0.4,0.1,"bars"],
  ["Matinee","Cinematic",1,1.12,0.85,4,0.18,0,0,"#a0703a@0.1@soft-light",0.3,0.12,""],
  ["Climax","Cinematic",0.88,1.4,1.1,-18,0,0,0,"#0c4f66@0.2@overlay",0.5,0.08,"bars"],
  ["Flashback","Cinematic",1.05,0.9,0.6,0,0.4,0,0.3,"#f3d19c@0.14@soft-light",0.45,0.3,""],
  ["Title Card","Cinematic",1,1.2,0.75,0,0,0,0,"#283c8c@0.14@soft-light",0.3,0,"bars"],
  ["Wedding Film","Portrait",1.08,0.95,1.05,-6,0.1,0,0.2,"#ffe1c4@0.16@soft-light",0.2,0,""],
  ["Sangeet","Portrait",1.04,1.08,1.3,-14,0.08,0,0,"#ff7aa8@0.1@soft-light",0.2,0,""],
  ["Face Cam","Portrait",1.08,1,1.02,0,0.04,0,0.2,"",0.1,0,""],
  ["Interview","Portrait",1,1.1,0.95,0,0.06,0,0,"#3a2a20@0.06@soft-light",0.3,0,""],
  ["Super 8","Vintage",1.04,0.9,0.85,-6,0.3,0,0.2,"#e9b26a@0.15@multiply",0.45,0.4,"film"],
  ["VHS Shaadi","Vintage",1.06,0.88,1.15,14,0.15,0,0.5,"#d070c0@0.08@screen",0.35,0.35,""],
  ["Newsreel","Vintage",1.02,1.3,0,0,0,1,0,"",0.5,0.45,"film"],
  ["Seventies","Vintage",1,1.05,0.9,-10,0.35,0,0,"#c88a3a@0.12@multiply",0.3,0.25,""],
  ["Sunset Ride","Warm",1.04,1.1,1.25,-14,0.18,0,0,"#ff8a3d@0.16@overlay",0.25,0,""],
  ["Campfire","Warm",0.96,1.15,1.15,-18,0.3,0,0,"#e0622a@0.16@soft-light",0.45,0.06,""],
  ["Masala Chai","Warm",1.02,1.05,1,-6,0.32,0,0,"#a86a33@0.14@multiply",0.25,0.05,""],
  ["Harvest","Warm",1.06,1.06,1.3,-10,0.14,0,0,"#ffb347@0.14@soft-light",0.15,0,""],
  ["Rain Window","Cool",0.95,1.05,0.8,14,0,0,0.3,"#4b7fa0@0.18@soft-light",0.3,0.08,""],
  ["Ocean Drive","Cool",1.04,1.06,1.1,20,0,0,0,"#4aa3df@0.16@overlay",0.15,0,""],
  ["Frost","Cool",1.1,1.1,0.7,28,0,0.1,0,"#e6f4ff@0.16@soft-light",0.1,0,""],
  ["Arctic Teal","Cool",1,1.15,0.95,34,0,0,0,"#14868c@0.16@soft-light",0.25,0,""],
  ["Daydream","Dreamy",1.12,0.88,1.1,-10,0,0,0.5,"#ffd1ec@0.18@screen",0.1,0.1,""],
  ["Lavender Haze","Dreamy",1.06,0.9,1,-30,0.05,0,0.3,"#b48cff@0.16@soft-light",0.2,0,""],
  ["Slow Love","Dreamy",1.08,0.92,1.05,-8,0.1,0,0.4,"#ffb8c8@0.14@screen",0.2,0.08,""],
  ["Thriller","Dark",0.82,1.35,0.7,10,0,0,0,"#0a1a2a@0.25@multiply",0.6,0.12,""],
  ["Mono Drama","Dark",1,1.45,0,0,0,1,0,"",0.5,0.2,""],
  ["Midnight Blue","Dark",0.8,1.2,0.9,20,0,0,0,"#0d1650@0.25@multiply",0.55,0.08,""],
  ["Baraat","Festival",1.06,1.15,1.6,-8,0.05,0,0,"#ffcc33@0.12@overlay",0.15,0,""],
  ["Garba Night","Festival",0.98,1.2,1.5,-30,0,0,0,"#e0457b@0.14@screen",0.35,0,""],
  ["Fireworks","Festival",0.92,1.3,1.4,0,0,0,0,"#ffb000@0.16@screen",0.5,0.05,""],
  ["Utsav","Festival",1.05,1.1,1.45,-12,0.08,0,0,"#ff6f3c@0.1@overlay",0.15,0,""],
  ["Road Trip","Travel",1.04,1.1,1.15,-8,0.06,0,0,"#e9a75b@0.1@soft-light",0.2,0.04,""],
  ["Konkan Coast","Travel",1.05,1.05,1.25,16,0,0,0,"#2bb3a3@0.12@soft-light",0.1,0,""],
  ["Himalayan","Travel",1.08,1.12,0.9,18,0,0,0,"#cfe6ff@0.12@screen",0.15,0,""],
  ["Train Window","Travel",1,1,0.95,-4,0.15,0,0.2,"#c0a070@0.1@soft-light",0.4,0.12,""],
  ["Street Food","Food",1.06,1.15,1.4,-8,0.08,0,0,"#ff7b2a@0.1@overlay",0.15,0,""],
  ["Bakery Warm","Food",1.08,1.02,1.15,-6,0.16,0,0,"#ffd1a6@0.14@soft-light",0.1,0,""],
  ["Kitchen Fresh","Food",1.1,1.08,1.25,-14,0,0,0,"",0.05,0,""],
  ["City Neon","Night",0.92,1.3,1.5,-35,0,0,0,"#e0457b@0.16@screen",0.45,0.1,""],
  ["Night Bus","Night",0.88,1.2,1,36,0,0,0,"#3b3fb6@0.2@soft-light",0.45,0.12,""],
  ["Sodium Light","Night",0.95,1.15,1.1,-18,0.32,0,0,"#ff9e3d@0.2@overlay",0.5,0.14,""],
  ["Comic Pop","Artistic",1.05,1.8,2.1,0,0,0,0,"",0,0,""],
  ["Ink Wash","Artistic",1.12,1.5,0,0,0.2,0.9,0.3,"",0.2,0.1,""],
  ["Pastel Flick","Artistic",1.14,0.82,0.9,-10,0,0,0,"#fbe3f0@0.18@screen",0,0.08,""],
  ["Duotone Loop","Artistic",1,1.3,1,200,0,0,0,"#3b3fb6@0.2@overlay",0.2,0,""],
  ["Velvet Flick","Premium",0.95,1.2,1.15,-24,0.08,0,0,"#5a1846@0.18@soft-light",0.4,0.05,""],
  ["Gold Frame","Premium",1.04,1.15,1.15,-12,0.28,0,0,"#d4af37@0.18@soft-light",0.35,0.05,"bars"],
  ["Indigo Night","Premium",0.92,1.2,1.1,28,0,0,0,"#3b3fb6@0.22@soft-light",0.45,0.05,""],
];
export const BOUND: Record<string, string> = { 'Raw': 'none', 'Golden Hour': 'warm', 'Monsoon': 'cool', 'Noir': 'noir', 'Sparkle': 'sparkle', 'Chai Tone': 'chai', 'Mint Haze': 'mint',
  'Dusk Drift': 'dusk', 'Snapshot': 'polaroid', 'Film Strip': 'film', 'Cinema Bars': 'cinema', 'Cinematic': 'cinematic' };
export type FilterDef = { id: string; name: string; cat: string; b: number; c: number; s: number; h: number; sp: number; gr: number; bl: number;
  wash: { color: string; alpha: number; blend: string } | null; vig: number; grain: number; frame: string; lens?: string | null };
/** What the server sends for one item (GET /filters). */
export type CatalogItem = Partial<FilterDef> & { id: string; name: string; cat: string; source: 'vibe' | 'lens' | 'magic'; kind: string; premium?: boolean; lens?: string | null };
const ID = /^fc_([pv])(\d{1,3})$/;
export const isCatalogKey = (k?: string | null) => !!k && ID.test(k);
function toDef(r: Row, id: string): FilterDef {
  const w = r[9] ? r[9].split('@') : null;
  return { id, name: r[0], cat: r[1], b: r[2], c: r[3], s: r[4], h: r[5], sp: r[6], gr: r[7], bl: r[8], wash: w ? { color: w[0], alpha: +w[1], blend: w[2] } : null, vig: r[10], grain: r[11], frame: r[12] };
}
/** The numbers for a catalog key ("fc_p12", "fc_v3"), or null. */
export function defOf(key?: string | null): FilterDef | null {
  const m = key ? ID.exec(key) : null; if (!m) return null;
  const rows = m[1] === 'p' ? PHOTO : VIDEO; const r = rows[Number(m[2])];
  return r ? toDef(r, key!) : null;
}
export type Layer = { backgroundColor: string; opacity: number };
export type CatalogLook = { layers: Layer[]; vignette: number; frame: 'cinema' | 'film' | 'polaroid' | null; blurRadius: number };
const clamp = (n: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, n));
const r3 = (n: number) => Math.round(n * 1000) / 1000;
/** A definition at an intensity (0–1) as see-through layers over the image (top to bottom order), a vignette strength, a frame and a blur. */
export function lookStyle(f: FilterDef, intensity = 1): CatalogLook {
  const t = clamp(Number.isFinite(intensity) ? intensity : 1); const L: Layer[] = [];
  const add = (color: string, a: number) => { const o = r3(clamp(a * t, 0, 0.85)); if (o > 0) L.push({ backgroundColor: color, opacity: o }); };
  if (f.b > 1) add('#FFFFFF', (f.b - 1) * 1.2); else if (f.b < 1) add('#000000', (1 - f.b) * 1.2);
  if (f.c < 1) add('#808080', (1 - f.c) * 0.6);
  if (f.s < 1 || f.gr > 0) add('#808080', Math.max((1 - f.s) * 0.35, f.gr * 0.55));
  if (f.sp > 0) add('#704214', f.sp * 0.35);
  if (f.h) add(`hsl(${(((f.h % 360) + 360) % 360 + 30) % 360}, 70%, 50%)`, Math.min(Math.abs(f.h), 60) / 60 * 0.12);
  if (f.wash) add(f.wash.color, f.wash.alpha);
  const vignette = r3(clamp((f.vig + Math.max(0, f.c - 1) * 0.3) * t, 0, 0.85));
  const frame = f.frame === 'bars' ? 'cinema' : f.frame === 'film' ? 'film' : f.frame === 'polaroid' ? 'polaroid' : null;
  return { layers: L, vignette, frame, blurRadius: r3(f.bl * t * 4) };
}
/** The row the app shows: the server's items, minus the person's hidden ones, in one category (or all). */
export function rowOf(items: CatalogItem[], hidden: string[], cat: string | null): CatalogItem[] {
  const h = new Set(hidden); return items.filter(x => x.source !== 'magic' && !h.has(x.id) && (!cat || x.cat === cat));
}
/** The lens key a picked item puts on the post: a bound/old lens keeps its key; a new one is its catalog key. */
export const keyOf = (x: CatalogItem) => x.lens || x.id;
