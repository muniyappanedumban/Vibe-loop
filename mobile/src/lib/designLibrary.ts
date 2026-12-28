// Templates of the Design maker (server switch designLibrary, OFF): a template is data from GET /maker/templates; this turns it, the person's
// words and the colour they picked into the same draw steps as lib/designKinds. Pure. Words always stay inside their box: smaller first, then cut with ….
import { cardLines } from './cardLines';
import type { Look, Op } from './designKinds';

export type LField = { key: string; label: string; max: number; lines?: number; hint?: string };
export type LSet = { name: string; w: number; h: number; need: string; photo: boolean; fields: LField[] };
export type Step = (string | number)[];
export type Template = { id: string; set: string; name: string; look: string; ops: Step[]; /** owner 29 Dec: the same page under the photoreal style (features.photorealStyle): lighting, grade, no drawn figures */ real?: Step[]; lang?: string; say?: Record<string, string>; saved?: boolean };
type V = Record<string, string | undefined>;

const role = (k: unknown, L: Look): string => /^#[0-9a-fA-F]{6}$/.test(String(k)) ? String(k) : ({ bg: L.bg, ink: L.ink, soft: L.soft, accent: L.accent, onAccent: L.onAccent } as Record<string, string>)[String(k)] ?? L.ink;      // a fixed colour (hero posters' scene) or a role of the palette
const WIDE = 0.56, LINE = 1.24;      // a letter is about this part of its size wide (bold is wider); lines stand this far apart

/** The biggest size, down to 36%, at which the words fit the box; if even that is too big the last line ends with …. */
export function fit(text: string, w: number, h: number, size: number, bold: boolean): { size: number; lines: string[] } {
  const k = bold ? WIDE * 1.08 : WIDE; let z = size, lines: string[] = [];
  for (const part of [1, 0.9, 0.8, 0.7, 0.62, 0.55, 0.48, 0.42, 0.36]) {
    if (part < 1 && size * part < 5) break;      // smaller than this nobody can read it: rather cut the words
    z = size * part; const cols = Math.max(3, Math.floor(w / (z * k))), max = Math.max(1, Math.floor(h / (z * LINE)));
    lines = cardLines(text, cols, max);
    if (!lines.some(l => l.endsWith('…')) && text.trim().split(/\s+/).every(x => x.length <= cols)) break;
  }
  return { size: z, lines };
}

/** Example words, so an empty template shows what goes where. Never saved: saving needs the person's own first line. */
export const sample = (f: LField) => f.hint && !/one on each line/i.test(f.hint) ? f.hint : f.lines === 8 ? 'Tea - 15\nCoffee - 20\nVada - 12\nMeals - 90' : f.label;

export function drawTemplate(t: Template, set: LSet, v: V, L: Look, samples = false, real = false): Op[] {
  const out: Op[] = []; const val = (k: string) => { const x = (v[k] ?? '').trim(); if (x || !samples) return x; const f = set.fields.find(q => q.key === k); return f ? sample(f) : ''; };
  for (const o of (real && t.real ? t.real : t.ops)) {
    const n = (i: number) => Number(o[i]) || 0;
    if (o[0] === 'r') out.push({ t: 'rect', x: n(1), y: n(2), w: n(3), h: n(4), fill: role(o[5], L), r: n(6), opacity: n(7) });
    else if (o[0] === 'c') out.push({ t: 'rect', x: n(1) - n(3), y: n(2) - n(3), w: n(3) * 2, h: n(3) * 2, r: n(3), fill: role(o[4], L), opacity: n(5) });
    else if (o[0] === 'p') out.push({ t: 'path', d: String(o[1]), fill: o[2] ? role(o[2], L) : 'none', stroke: o[3] ? role(o[3], L) : undefined, sw: n(4), opacity: n(5) });
    else if (o[0] === 'f') out.push({ t: 'photo', x: n(1), y: n(2), w: n(3), h: n(4) });
    else if (o[0] === 't') {
      const words = val(String(o[1])).replace(/\s+/g, ' '); if (!words) continue;
      const [x, y, w, h] = [n(2), n(3), n(4), n(5)]; const bold = n(8) >= 700; const { size, lines } = fit(words, w, h, n(6), bold); const tall = lines.length * size * LINE;
      const top = o[10] === 'b' ? y + h - tall : o[10] === 'm' ? y + (h - tall) / 2 : y; const a = o[9] === 'm' ? 'middle' : o[9] === 'e' ? 'end' : 'start';
      lines.forEach((l, i) => out.push({ t: 'text', x: a === 'middle' ? x + w / 2 : a === 'end' ? x + w : x, y: top + size * (0.95 + i * LINE), size, fill: role(o[7], L), weight: String(n(8)) as '400' | '700' | '800', anchor: a, text: l }));
    } else if (o[0] === 'l') {      // one item on each line; "Tea - 15" puts the price at the right
      const items = val(String(o[1])).split(/\n+/).map(q => q.replace(/\s+/g, ' ').trim()).filter(Boolean); if (!items.length) continue;
      const [x, y, w, h] = [n(2), n(3), n(4), n(5)]; const size = Math.max(n(6) * 0.5, Math.min(n(6), h / (items.length * 1.6))); const room = Math.floor(h / (size * 1.6)); const fill = role(o[7], L);
      items.slice(0, room).forEach((it, i) => { const last = i === room - 1 && items.length > room; const m = /^(.*\S)\s*[-–:]\s*([₹\d][^-–:]{0,11})$/.exec(it); const by = y + size * (1 + i * 1.6);
        const right = m && !last ? m[2] : ''; const cols = Math.max(4, Math.floor((w - right.length * size * 0.62 - (right ? size : 0)) / (size * WIDE)));
        out.push({ t: 'text', x, y: by, size, fill, text: last ? '…' : cardLines(m ? m[1] : it, cols, 1)[0] });
        if (right) out.push({ t: 'text', x: x + w, y: by, size, fill, weight: '700', anchor: 'end', text: right }); });
    }
  }
  return out;
}
export const templateReady = (set: LSet, v: V, hasPhoto: boolean) => (v[set.need] ?? '').trim().length >= 2 && (!set.photo || hasPhoto);
export const templatePixels = (set: LSet) => ({ width: set.w * 3, height: set.h * 3 });      // 1080 wide or more: good for a status and for print
export const templateFile = (set: LSet, v: V) => `${set.name}-${(v[set.need] ?? '').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '').slice(0, 30) || 'design'}`.replace(/\s+/g, '-').toLowerCase();
export type Page = { items: Template[]; total: number; next: number | null; sets: Record<string, LSet>; ideas: string[]; langs?: string[]; count?: Record<string, number> };
export const pagePath = (kind: string, q: string, start: number, lang = '', only = '') => `/maker/templates?start=${start}${only ? `&only=${only}` : ''}${kind ? `&kind=${encodeURIComponent(kind)}` : ''}${q.trim() ? `&q=${encodeURIComponent(q.trim())}` : ''}${lang ? `&lang=${lang}` : ''}`;
export const LANG_NAMES: Record<string, string> = { en: 'English', hi: 'हिन्दी', ta: 'தமிழ்' };
