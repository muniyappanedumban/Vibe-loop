// The 3D story, the pure part (owner's yes 16 Dec 2026; server switch story3d, OFF; components/Story3D and backend/app/story3d.py). A few words
// become a filled-in story by the fixed rules here: no model is used, and nothing is ever added that the person did not write, but one short line
// that can be changed. Only the title is needed unless the admin asks for more.
import { cardLines } from './cardLines';
import type { Op } from './designKinds';
import type { Hour } from './scene3d';
import type { Pattern } from './scenePatterns';

export type DesignId = 'temple' | 'palace' | 'beach' | 'diwali' | 'shop' | 'product' | 'feast' | 'home' | 'birthday' | 'fair' | 'rocket' | 'village';
export const DESIGNS: { id: DesignId; pattern: Pattern; hour: Hour }[] = [{ id: 'temple', pattern: 'Kolam', hour: 'day' }, { id: 'palace', pattern: 'Mandala', hour: 'evening' }, { id: 'beach', pattern: 'Waves', hour: 'evening' }, { id: 'diwali', pattern: 'Mandala', hour: 'night' }, { id: 'shop', pattern: 'Marigold', hour: 'day' }, { id: 'product', pattern: 'Lotus', hour: 'day' },
  { id: 'feast', pattern: 'Paisley', hour: 'evening' }, { id: 'home', pattern: 'Jaali', hour: 'day' }, { id: 'birthday', pattern: 'Bandhani', hour: 'day' }, { id: 'fair', pattern: 'Ikat', hour: 'evening' }, { id: 'rocket', pattern: 'Waves', hour: 'night' }, { id: 'village', pattern: 'Warli', hour: 'day' }];
export type ShapeId = 'story' | 'post' | 'square' | 'wide' | 'home' | 'store' | 'adwide' | 'card' | 'poster';
export const SHAPES: Record<ShapeId, [number, number]> = { story: [720, 1280], post: [864, 1080], square: [960, 960], wide: [1280, 720], home: [1280, 640], store: [1280, 512], adwide: [1200, 628], card: [810, 1080], poster: [760, 1064] };      // the same list as backend/app/story3d.py
export type Letters = 'simple' | 'classic' | 'flowing';
/** day: 2027-02-12, time: 19:30. Both may be empty. */
export type Story3 = { design: DesignId; hour: Hour; pattern: Pattern; letters: Letters; shape: ShapeId; title: string; line: string; day: string; time: string; place: string; photos: { url: string; w: number; h: number }[] };
export const EMPTY: Story3 = { design: 'temple', hour: 'day', pattern: 'Kolam', letters: 'classic', shape: 'story', title: '', line: '', day: '', time: '', place: '', photos: [] };
export const MOST = { title: 60, line: 90, place: 80, photos: 3, ask: 300 };

// ---- from words
const RULES: [DesignId, RegExp][] = [['feast', /restaurant|hotel|food|meals?\b|biryani|thali|catering|feast|lunch|dinner|cafe|virundhu|சாப்பாடு|விருந்து|भोज|खाना/i], ['home', /\bhouse|\bhome\b|\bflat\b|villa|apartment|\bplot\b|\brent\b|\bbhk\b|வீடு|घर|मकान/i], ['shop', /\bshop|\bstore|\bsale\b|offer|opening|inaugurat|showroom|கடை|दुकान/i], ['birthday', /birthday|\bbaby\b|naming|turns? \d|பிறந்த|जन्मदिन/i], ['diwali', /diwali|deepavali|\blamps?\b|new year|\beid\b|christmas|தீபாவளி|दिवाली/i], ['village', /pongal|harvest|sankranti|onam|\bfarm|organic|பொங்கல்/i],
  ['rocket', /\bapp\b|launch|school|course|college|start-?up|tuition/i], ['beach', /beach|\bgoa\b|\bsea\b|\btrip\b|\btour\b|holiday/i], ['temple', /wedding|marriage|temple|muhurtham|marry|weds|திருமண|கல்யாண|शादी|विवाह/i], ['palace', /palace|reception|royal|engagement/i], ['product', /product|perfume|cream|\bphone\b|watch|shoes?\b|soap|jewel/i], ['fair', /\bfair\b|event|\bshow\b|concert|exhibition|\bmela\b|\bfest/i]];
const MON = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];
const two = (n: number) => String(n).padStart(2, '0');
export type Read3 = Partial<Pick<Story3, 'design' | 'hour' | 'pattern' | 'title' | 'day' | 'time' | 'place'>>;
/** What the sentence says: the kind of scene, the names, the day, the time and the place. Only what is there; `open` = the designs that are open. */
export function readWords(raw: string, open: string[], now = new Date()): Read3 { const s = raw.replace(/\s+/g, ' ').trim().slice(0, MOST.ask), out: Read3 = {};
  const hit = RULES.find(([id, re]) => open.includes(id) && re.test(s)); if (hit) { const d = DESIGNS.find(x => x.id === hit[0])!; out.design = d.id; out.pattern = d.pattern; out.hour = d.hour; }
  const pair = /([A-Z][\w’']{1,24}) ?(?:&|and|weds) ?([A-Z][\w’']{1,24})/.exec(s), named = /\b(?:called|named|name is|for) ((?:[A-Z][\w’']{0,24} ?){1,4})/.exec(s), quoted = /[“"]([^”"]{2,60})[”"]/.exec(s);
  if (quoted) out.title = quoted[1].trim(); else if (pair) out.title = `${pair[1]} & ${pair[2]}`; else if (named) out.title = named[1].trim();
  const d = new RegExp(`\\b(\\d{1,2})(?:st|nd|rd|th)? (?:of )?(${MON.map(m => `${m.slice(0, 3)}[a-z]{0,6}`).join('|')})\\b,? ?(\\d{4})?`, 'i').exec(s), t = /\b(\d{1,2})(?:[:.](\d\d))? ?(am|pm)\b/i.exec(s);
  if (d) { const m = MON.findIndex(x => x.startsWith(d[2].slice(0, 3).toLowerCase())), n = +d[1]; let y = d[3] ? +d[3] : now.getFullYear(); if (!d[3] && new Date(y, m, n + 1) < now) y++; if (n > 0 && new Date(y, m, n).getMonth() === m && y < 2100) out.day = `${y}-${two(m + 1)}-${two(n)}`; }
  if (t && +t[1] >= 1 && +t[1] <= 12 && +(t[2] ?? 0) < 60) out.time = `${two(+t[1] % 12 + (/pm/i.test(t[3]) ? 12 : 0))}:${t[2] ?? '00'}`;
  const p = /\b(?:at|in) ((?:[A-Z][\w’']{0,24},? ?){1,5})/.exec(s); if (p) out.place = p[1].trim().replace(/,$/, '');
  if (/\bnight\b/i.test(s)) out.hour = 'night'; else if (/evening|sunset/i.test(s)) out.hour = 'evening'; else if (/morning|daylight/i.test(s)) out.hour = 'day';
  return out; }

/** "Make it night", "Use the Lotus pattern", "Wide banner": one change in plain words, or null when nothing was understood. */
export function change(raw: string, open: string[], patterns: readonly string[]): Partial<Story3> | null { const s = raw.trim().slice(0, MOST.ask); const q = (re: RegExp) => re.test(s); const p = patterns.find(x => new RegExp(`\\b${x}\\b`, 'i').test(s) && (x !== 'Temple' || q(/pattern/i)));
  if (p && q(/pattern|design|floor|use/i)) return { pattern: p };
  if (q(/\b(?:shape|size|banner|square|wide|poster|story|post)\b/i) && !q(/night|evening|\bday\b/i)) { const k: ShapeId | null = q(/store banner/i) ? 'store' : q(/wide ad|ad wide/i) ? 'adwide' : q(/banner/i) ? 'home' : q(/square/i) ? 'square' : q(/wide/i) ? 'wide' : q(/poster/i) ? 'poster' : q(/invitation/i) ? 'card' : q(/\bpost\b/i) ? 'post' : q(/\bstory (?:shape|size)\b/i) ? 'story' : null; if (k) return { shape: k }; }
  const say = /\b(?:title|names?)\b(?: is| to| as)?[: ] ?(.{2,60})$/i.exec(s); if (say) return { title: say[1].trim().replace(/^[“"]|[”"]$/g, '') }; const line = /\bline\b(?: is| to| as)?[: ] ?(.{2,90})$/i.exec(s); if (line) return { line: line[1].trim().replace(/^[“"]|[”"]$/g, '') };
  const r = readWords(s, open); if (q(/night/i)) return { hour: 'night' }; if (q(/evening|sunset/i)) return { hour: 'evening' }; if (q(/\bday\b|morning|bright/i) && !r.day) return { hour: 'day' };
  const got = Object.fromEntries(Object.entries(r).filter(([, v]) => v)); return Object.keys(got).length ? got as Partial<Story3> : null; }

// ---- the film: which views, and the words on each
export type Part3 = 'title' | 'photo' | 'when' | 'around' | 'end'; const VIEW: Record<Part3, number> = { title: 0, photo: 1, when: 2, around: 3, end: 4 };
export const partsOf = (s: Story3): Part3[] => ['title', ...(s.photos.length ? ['photo'] : []), ...(s.day || s.place.trim() ? ['when'] : []), 'around', 'end'] as Part3[];
export const stopsOf = (s: Story3): number[] => partsOf(s).map(p => VIEW[p]);
/** What still has to be filled in before it can be made. */
export const missing = (s: Story3, need: string[]): string[] => ['title', ...need.filter(x => x !== 'title')].filter(k => (k === 'photo' ? !s.photos.length : k === 'date' ? !s.day : !String((s as any)[k] ?? '').trim()));
export const dayOk = (d: string) => { if (!d) return true; const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d); if (!m) return false; const x = new Date(+m[1], +m[2] - 1, +m[3]); return x.getMonth() === +m[2] - 1 && x.getDate() === +m[3]; };
export const timeOk = (t: string) => !t || /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
export function whenText(s: Pick<Story3, 'day' | 'time'>, tag = 'en-IN'): string { if (!s.day || !dayOk(s.day)) return ''; const [y, m, d] = s.day.split('-').map(Number), [h, n] = s.time && timeOk(s.time) ? s.time.split(':').map(Number) : [0, 0], x = new Date(y, m - 1, d, h, n);
  try { return x.toLocaleDateString(tag, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }) + (s.time ? `, ${x.toLocaleTimeString(tag, { hour: 'numeric', minute: '2-digit' })}` : ''); } catch { return s.day + (s.time ? ` ${s.time}` : ''); } }
const FACE: Record<Letters, string | undefined> = { simple: undefined, classic: 'serif', flowing: 'cursive' };
/** The words of one part on a clear sheet as large as the shape. `when`: the date in the person's language. `id`: shown small, when they want it. */
export function wordsOn(s: Story3, part: Part3, when: string, id = ''): { ops: Op[]; w: number; h: number } { const [W, H] = SHAPES[s.shape], w = 360, h = Math.round(360 * H / W), low = w / h > 1.5, wide = w / h > 1.1, k = low ? 0.62 : wide ? 0.8 : 1, ops: Op[] = [];
  const top = part === 'title' || (part === 'around' && !low), face = FACE[s.letters]; type Row = { text: string; size: number; gold?: boolean; own?: boolean }; const rows: Row[] = []; const add = (t: string, size: number, o: Partial<Row> = {}, most = 2) => { if (t.trim()) for (const x of cardLines(t, Math.floor(318 / (size * k * 0.56)), most).filter(Boolean)) rows.push({ text: x, size: size * k, ...o }); };
  if (part === 'title') { add(s.title, 34, { own: true }); add(s.line, 16, { gold: true }); if (!low && when) add(when.split(',').slice(0, 2).join(','), 13); }
  else if (part === 'when') { add(when, 22, { own: true }); add(s.place, 16, { gold: true }); }
  else if (part === 'around') add(s.line || s.title, 22, { own: true, gold: !!s.line });
  else if (part === 'photo') { add(s.title, 26, { own: true }); add(s.line, 14, { gold: true }); }
  else { add(s.title, 28, { own: true }); add(when, 14, { gold: true }); add(s.place, 14); }
  if (!rows.length) return { ops, w, h }; const tall = rows.reduce((n, r) => n + r.size * 1.32, 0), pad = (low ? 12 : 22) * k, box = tall + pad * 2, y0 = top ? (low ? 0 : h * 0.07) : h - box - (low ? 0 : h * 0.06);
  for (let i = 0; i < 14; i++) { const f = i / 13, y = top ? y0 + box + i * 5 * k : y0 - (i + 1) * 5 * k; ops.push({ t: 'rect', x: 0, y, w, h: 5 * k + 0.4, fill: '#0C0A22', opacity: 0.5 * (1 - f) ** 1.6 }); } ops.push({ t: 'rect', x: 0, y: top ? 0 : y0, w, h: top ? y0 + box : h - y0, fill: '#0C0A22', opacity: 0.5 });
  let y = y0 + pad; for (const r of rows) { y += r.size; ops.push({ t: 'text', x: w / 2, y, size: r.size, weight: r.own && face ? '700' : '800', anchor: 'middle', fill: r.gold ? '#FFE3A3' : '#FFFFFF', text: r.text, ...(r.own && face ? { face } : {}) }); y += r.size * 0.32; }
  if (id && part === 'end') ops.push({ t: 'text', x: w - 12, y: top ? h - 12 : 24 * k + 6, size: 12 * k, weight: '700', anchor: 'end', fill: '#FFFFFF', text: id }); return { ops, w, h }; }
/** When each part's words are on the screen. */
export const wordTimes3 = (n: number, sec: number) => Array.from({ length: n }, (_, i) => ({ start: +(i * sec / n + (i ? 0.45 : 0)).toFixed(2), end: +((i + 1) * sec / n - (i === n - 1 ? 0 : 0.1)).toFixed(2) }));
/** The size the phone draws at for the film, small enough to send. */
export const filmSize = (shape: ShapeId): { w: number; h: number } => { const [w, h] = SHAPES[shape], k = Math.min(Math.sqrt(540 * 960 / (w * h)), 1080 / w); return { w: Math.round(w * k / 2) * 2, h: Math.round(h * k / 2) * 2 }; };
