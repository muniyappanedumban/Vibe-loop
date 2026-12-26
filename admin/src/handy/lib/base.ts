// Handy answers: 240 small answers for every part of LoopVib (owner's yes, 26 Dec 2026). Each one is a pure function: what a person types goes in, a plain
// answer comes out. Nothing here reads the network, the clock of the server or a file, so it works without a line and nothing a person types leaves the phone.
// The admin panel keeps an identical copy of this folder (admin/src/handy/lib), so that staff can try each one before it is switched on; a test compares the two.
import { num } from '../../lib/locale';
export type V = Record<string, any>;
export type Inp = { k: string; label: string; type: 'n' | 't' | 'c' | 'col'; def: number | string; min?: number; max?: number; step?: number; opts?: string[] };
export type Bar = [string, number, string?];
export type Ans = { big: string; sub: string; b?: Bar[]; l?: string[]; s?: string };
/** tool: a person opens it and types. auto: it works by itself inside a page. staff: only in the admin panel. */
export type How = 'tool' | 'auto' | 'staff';
export type Handy = { id: string; sec: string; name: string; say: string; uniq: boolean; how: How; ins: Inp[]; f: (v: V) => Ans };

export const BOOK: Handy[] = [];
let cur = '';
export const sec = (id: string) => { cur = id; };
export const idOf = (s: string, name: string) => s + '-' + name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
/** flags: u = not known from the big apps, a = works by itself, w = for staff. */
export const e = (name: string, say: string, flags: string, ins: Inp[], f: (v: V) => Ans) => {
  BOOK.push({ id: idOf(cur, name), sec: cur, name, say, uniq: flags.includes('u'), how: flags.includes('a') ? 'auto' : flags.includes('w') ? 'staff' : 'tool', ins, f });
};
export const n = (k: string, label: string, min: number, max: number, def: number, step = 1): Inp => ({ k, label, type: 'n', min, max, def, step });
export const t = (k: string, label: string, def: string): Inp => ({ k, label, type: 't', def });
export const c = (k: string, label: string, opts: string[], def = opts[0]): Inp => ({ k, label, type: 'c', opts, def });
export const col = (k: string, label: string, def: string): Inp => ({ k, label, type: 'col', def });
/** A headline, a line under it, and if needed bars [label, 0 to 1, text], a list of lines, or a drawing. */
export const O = (big: string | number, sub: string | number = '', x: Pick<Ans, 'b' | 'l' | 's'> = {}): Ans => ({ big: String(big), sub: String(sub), ...x });

export type Pair = [string, number];
export const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));
const cut = (s: unknown, by: RegExp) => String(s).split(by).map(x => x.trim()).filter(Boolean).slice(0, 60);
/** A number as people type it: 1,000 and 1,00,000 are thousands, 1,5 is one and a half. Null: no number. */
export const typedNum = (s: string): number | null => { const t = s.trim(), n = Number(/^-?\d{1,3}(,\d{2,3})*,\d{3}(\.\d*)?$/.test(t) ? t.replace(/,/g, '') : t.replace(',', '.')); return t && Number.isFinite(n) ? n : null; };
export const list = (s: unknown) => cut(s, /[,;\n]/);
export const lines = (s: unknown) => cut(s, /[;|\n]/);
export const nums = (s: unknown): number[] => (String(s).match(/-?(?:\d+(?:\.\d+)?|(?<![\w.])\.\d+)/g) || []).slice(0, 200).map(Number).map(x => clamp(x, -1e9, 1e9));
export const words = (s: unknown): string[] => String(s).toLowerCase().match(/[\p{L}\p{M}\p{N}']+/gu) || [];
/** 1,250 and 1,00,000 behind a name are one amount; the comma between two entries stays. */
const joined = (s: unknown) => String(s).replace(/([^\d\s,;][ \t]*)(\d{1,3}(?:,\d{2,3})*,\d{3})(?!\d|,\d)/g, (_, a, b) => a + b.replace(/,/g, ''));
export const pairs = (s: unknown): Pair[] => list(joined(s)).map((x): Pair => { const m = x.match(/^(.*?)[\s:=₹]*((?<![\p{L}\p{M}])-)?(?:-\s*)?(\d+(?:\.\d+)?|(?<![\w.])\.\d+)\s*(?:₹|%|°c?|\/-|w|watts?|min|mins|minutes?|h|hours?|days?|km|kg|g|times?)?$/iu); return m ? [m[1] || 'item', clamp(+((m[2] || '') + m[3]), -1e9, 1e9)] : [x, 0]; });
/** One line with a name and then numbers: "Gym 1,200 1". */
export const rowNums = (s: unknown) => nums(joined(s));
export const rowName = (s: unknown) => String(s).replace(/[\d.,:₹\s]+$/, '').trim();
/** Times from-to as people write them, in minutes: 9:00-17:00, 6-8 pm, 11-1 pm, 22-2. Over midnight the end is more than 1440. */
export const spans = (s: unknown): [number, number][] => [...String(s).matchAll(/(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?\s*(?:-|–|to)\s*(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?/gi)].map(m => { const at = (h: string, q: string | undefined, k?: string) => clamp((k ? (+h % 12) + (/pm/i.test(k) ? 12 : 0) : +h) * 60 + +(q || 0), 0, 1440), b = at(m[4], m[5], m[6]); let a = at(m[1], m[2], m[3] ?? (+m[1] <= 12 ? m[6] : undefined)); if (!m[3] && m[6] && a > b) a = (a + 720) % 1440; return [a, b < a ? b + 1440 : b]; });
export const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
export const avg = (a: number[]) => (a.length ? sum(a) / a.length : 0);
export const med = (a: number[]) => { if (!a.length) return 0; const b = [...a].sort((x, y) => x - y), m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; };
export const sd = (a: number[]) => { const m = avg(a); return a.length ? Math.sqrt(avg(a.map(x => (x - m) ** 2))) : 0; };
export const tally = (a: string[]): Pair[] => { const m = new Map<string, number>(); a.forEach(x => m.set(x, (m.get(x) || 0) + 1)); return [...m].sort((x, y) => y[1] - x[1]); };
export const r1 = (x: number) => Math.round(x * 10) / 10;
export const r0 = (x: number) => Math.round(x);
export const pc = (x: number) => r0(x * 100) + '%';
export const inr = (x: number) => '₹' + num(x);
export const min2t = (x: number) => { const m = ((r0(x) % 1440) + 1440) % 1440, h = (m / 60) | 0; return (h % 12 || 12) + ':' + String(m % 60).padStart(2, '0') + (h < 12 ? ' am' : ' pm'); };
export const t2min = (s: unknown) => { const m = String(s).match(/(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?/i); if (!m) return 0; let h = +m[1]; if (m[3]) h = (h % 12) + (/pm/i.test(m[3]) ? 12 : 0); return clamp(h, 0, 23) * 60 + clamp(+(m[2] || 0), 0, 59); };
export const dur = (x: number) => { const m = r0(x); return m < 60 ? m + ' min' : ((m / 60) | 0) + ' h' + (m % 60 ? ' ' + (m % 60) + ' min' : ''); };
export const pl = (x: number, w: string, ws = w + 's') => x + ' ' + (x === 1 ? w : ws);
const two = (x: unknown) => { const s = String(x).toLowerCase().replace(/\s+/g, ''); const a: string[] = []; for (let i = 0; i < s.length - 1; i++) a.push(s.slice(i, i + 2)); return a; };
/** How alike two texts are, 0 to 1. */
export const sim = (a: unknown, b: unknown) => { if (String(a).toLowerCase() === String(b).toLowerCase()) return 1; const x = two(a), y = two(b); if (!x.length || !y.length) return 0; const m = [...y]; let k = 0; x.forEach(g => { const i = m.indexOf(g); if (i >= 0) { k++; m.splice(i, 1); } }); return (2 * k) / (x.length + y.length); };
/** The same text always gives the same row of numbers from 0 to 1: a drawing or a table plan can be made again. */
export const rng = (s: unknown) => { let a = 2166136261; for (const ch of String(s)) a = Math.imul(a ^ ch.charCodeAt(0), 16777619); return () => { a = (a + 0x6d2b79f5) | 0; let q = Math.imul(a ^ (a >>> 15), 1 | a); q = (q + Math.imul(q ^ (q >>> 7), 61 | q)) ^ q; return ((q ^ (q >>> 14)) >>> 0) / 4294967296; }; };
export const hex = (h: unknown): [number, number, number] => { const m = /^#?([0-9a-f]{6})$/i.exec(String(h).trim()); const v = parseInt(m ? m[1] : '888888', 16); return [v >> 16, (v >> 8) & 255, v & 255]; };
export const toHex = (a: number[]) => '#' + a.map(x => clamp(r0(x), 0, 255).toString(16).padStart(2, '0')).join('');
export const lum = (h: unknown) => { const [r, g, b] = hex(h).map(x => { const v = x / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
/** A small drawing. Its colours are words (var(--acc), --ink, --field, --line, --bad, --card) that each app fills with its own look. */
export const svg = (w: number, h: number, inner: string) => `<svg viewBox="0 0 ${w} ${h}" role="img">${inner}</svg>`;
/** Words that a person typed may stand inside a drawing only without the signs a drawing is made of. */
export const plain = (s: unknown) => String(s).replace(/[<>&"']/g, '');

/** Places for the sun and the distances: latitude, longitude. */
export const CITY: Record<string, [number, number]> = { Chennai: [13.08, 80.27], Bengaluru: [12.97, 77.59], Dharmapuri: [12.13, 78.16], Salem: [11.66, 78.15], Coimbatore: [11.02, 76.96], Madurai: [9.93, 78.12], Tiruchirappalli: [10.79, 78.7], Mysuru: [12.3, 76.64], Kochi: [9.93, 76.27], Thiruvananthapuram: [8.52, 76.94], Hyderabad: [17.39, 78.49], Vijayawada: [16.51, 80.65], Mumbai: [19.08, 72.88], Pune: [18.52, 73.86], Ahmedabad: [23.02, 72.57], Jaipur: [26.91, 75.79], Delhi: [28.61, 77.21], Lucknow: [26.85, 80.95], Kolkata: [22.57, 88.36], Guwahati: [26.14, 91.74] };
export const CN = Object.keys(CITY);
export const RAD = Math.PI / 180;
export const km = (a: [number, number], b: [number, number]) => { const s = Math.sin(((b[0] - a[0]) * RAD) / 2) ** 2 + Math.cos(a[0] * RAD) * Math.cos(b[0] * RAD) * Math.sin(((b[1] - a[1]) * RAD) / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(s))); };
export const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** Sunrise, sunset and noon in minutes of the Indian clock, for a place given by latitude and longitude. */
export const sunAt = ([lat, lon]: [number, number], mon: number) => { const d = clamp(mon, 0, 11) * 30.4 + 15, B = (2 * Math.PI * (d - 81)) / 364, eot = 9.87 * Math.sin(2 * B) - 7.53 * Math.cos(B) - 1.5 * Math.sin(B), dec = 23.45 * Math.sin(B) * RAD, la = lat * RAD, noon = 720 + 4 * (82.5 - lon) - eot, ha = Math.acos(clamp((Math.sin(-0.833 * RAD) - Math.sin(la) * Math.sin(dec)) / (Math.cos(la) * Math.cos(dec)), -1, 1)) / RAD; return { rise: noon - 4 * ha, set: noon + 4 * ha, noon, dec, la }; };
export const sun = (city: string, mon: string) => sunAt(CITY[city] || CITY.Chennai, Math.max(0, MON.indexOf(mon)));
