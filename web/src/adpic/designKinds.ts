// Design maker (owner 13 Dec 2026; server switch designMaker, OFF): words to a resume, an invitation, a visiting card or a photo card.
// Pure: the fields of each kind and where every word is drawn. The same list of draw steps makes the picture on the phone (PNG) and,
// wrapped by the server, the PDF. Nothing here is somebody else's design: plain blocks, the person's own words and their own photo.
import { designOf } from '../engines/palette';
import { cardLines } from './cardLines';

export type DesignKind = 'resume' | 'invitation' | 'card' | 'photo' | 'compare';
export type DField = { key: string; label: string; max: number; lines?: number; hint?: string };
export type Look = { key: string; name: string; bg: string; ink: string; soft: string; accent: string; onAccent: string };
export type Op =
  | { t: 'rect'; x: number; y: number; w: number; h: number; fill: string; r?: number; opacity?: number }
  | { t: 'text'; x: number; y: number; size: number; fill: string; text: string; weight?: '400' | '700' | '800'; anchor?: 'start' | 'middle' | 'end'; /** other letters than the page's own */ face?: string; opacity?: number; /** a line around the letters, under them */ stroke?: string; sw?: number }
  | { t: 'photoText'; x: number; y: number; size: number; text: string; px: number; py: number; w: number; h: number }      // the photo seen only through the words
  | { t: 'brand'; x: number; y: number; size: number }      // our own logo
  | { t: 'circle'; x: number; y: number; r: number; fill: string }
  | { t: 'path'; d: string; fill?: string; stroke?: string; sw?: number; opacity?: number; /** moved to x, y and k times as big */ at?: [number, number, number]; even?: boolean }
  | { t: 'photo'; x: number; y: number; w: number; h: number; n?: number; /** round corners */ r?: number; top?: boolean; /** all of the picture inside the box, nothing cut off */ meet?: boolean };      // n: which picture of the sheet (1 = the second); top: a tall photo keeps its top, where the face is

export const LOOKS: Look[] = [      // no green anywhere (owner's rule)
  { key: 'sky', name: 'Sky', bg: '#FFFFFF', ink: '#0E1838', soft: '#5B6480', accent: '#2563EB', onAccent: '#FFFFFF' },
  { key: 'indigo', name: 'Indigo', bg: '#FFFFFF', ink: '#1E1B4B', soft: '#5B5F86', accent: '#4F46E5', onAccent: '#FFFFFF' },
  { key: 'rose', name: 'Rose', bg: '#FFF8FA', ink: '#3B0A1E', soft: '#7A5361', accent: '#BE123C', onAccent: '#FFFFFF' },
  { key: 'saffron', name: 'Saffron', bg: '#FFFBF2', ink: '#3A2200', soft: '#7A6240', accent: '#C2410C', onAccent: '#FFFFFF' },
  { key: 'night', name: 'Night', bg: '#0E1838', ink: '#FFFFFF', soft: '#C9CEE0', accent: '#60A5FA', onAccent: '#0E1838' },
  // Creative Studio (owner 19 Dec): seven more, so designs stop looking alike. Still no green.
  { key: 'marigold', name: 'Marigold', bg: '#FFF7E6', ink: '#3D1F00', soft: '#7C5A2E', accent: '#D97706', onAccent: '#FFFFFF' },
  { key: 'temple', name: 'Temple', bg: '#FFF4EC', ink: '#4A0D0D', soft: '#7D4A3A', accent: '#9F1239', onAccent: '#FDE68A' },
  { key: 'royal', name: 'Royal', bg: '#FAF5FF', ink: '#2E1065', soft: '#6B5B8C', accent: '#7E22CE', onAccent: '#FFFFFF' },
  { key: 'coral', name: 'Coral', bg: '#FFF5F2', ink: '#431407', soft: '#8A5A4C', accent: '#EA580C', onAccent: '#FFFFFF' },
  { key: 'ocean', name: 'Ocean', bg: '#F0F9FF', ink: '#082F49', soft: '#4B6A80', accent: '#0369A1', onAccent: '#FFFFFF' },
  { key: 'gold', name: 'Gold night', bg: '#1C1917', ink: '#FEF3C7', soft: '#D6C9A8', accent: '#F59E0B', onAccent: '#1C1917' },
  { key: 'plum', name: 'Plum night', bg: '#2A0F2E', ink: '#FFFFFF', soft: '#E0C8E4', accent: '#F472B6', onAccent: '#2A0F2E' },
];
export const lookOf = (key?: string): Look => LOOKS.find(l => l.key === key) ?? designOf(key) ?? LOOKS[0];      // designOf: colours of the person's own photo (photoColours, OFF)

export const KINDS: Record<DesignKind, { name: string; w: number; h: number; photo: boolean; need: string; fields: DField[] }> = {
  resume: { name: 'Resume', w: 420, h: 594, photo: false, need: 'name', fields: [
    { key: 'name', label: 'Your name', max: 40 }, { key: 'role', label: 'Job title', max: 50 },
    { key: 'phone', label: 'Phone', max: 20 }, { key: 'email', label: 'Email', max: 60 }, { key: 'city', label: 'City', max: 40 },
    { key: 'about', label: 'About you', max: 300, lines: 3 },
    { key: 'work', label: 'Work', max: 700, lines: 5, hint: 'One job on each line' },
    { key: 'study', label: 'Education', max: 400, lines: 3, hint: 'One on each line' },
    { key: 'skills', label: 'Skills', max: 200, lines: 2, hint: 'With commas between them' }] },
  invitation: { name: 'Invitation', w: 400, h: 500, photo: false, need: 'title', fields: [
    { key: 'top', label: 'First line', max: 40, hint: 'You are invited' }, { key: 'title', label: 'What is it', max: 60, hint: 'Wedding, birthday, opening' },
    { key: 'names', label: 'Names', max: 60 }, { key: 'when', label: 'Date and time', max: 60 }, { key: 'where', label: 'Place', max: 120, lines: 2 },
    { key: 'from', label: 'From', max: 60 }, { key: 'reply', label: 'Reply to', max: 40, hint: 'Phone number' }] },
  card: { name: 'Visiting card', w: 420, h: 240, photo: false, need: 'name', fields: [
    { key: 'name', label: 'Your name', max: 36 }, { key: 'role', label: 'What you do', max: 44 }, { key: 'shop', label: 'Shop or company', max: 44 },
    { key: 'phone', label: 'Phone', max: 20 }, { key: 'email', label: 'Email', max: 50 }, { key: 'address', label: 'Address', max: 110, lines: 2 }, { key: 'site', label: 'Website', max: 50 }] },
  photo: { name: 'Photo card', w: 400, h: 400, photo: true, need: 'title', fields: [
    { key: 'title', label: 'Big line', max: 40 }, { key: 'line', label: 'Small line', max: 80 }, { key: 'from', label: 'From', max: 40 }] },
  compare: { name: 'Two side by side', w: 400, h: 500, photo: false, need: 'one', fields: [      // shown when features.sideBySide is on
    { key: 'title', label: 'Title', max: 60, hint: 'Which one is for me?' }, { key: 'one', label: 'First thing', max: 30 }, { key: 'onelines', label: 'What to know about it', max: 300, lines: 5, hint: 'One on each line, up to 5' },
    { key: 'two', label: 'Second thing', max: 30 }, { key: 'twolines', label: 'What to know about it', max: 300, lines: 5, hint: 'One on each line, up to 5' }, { key: 'end', label: 'Last line', max: 80 }] },
};
export const KIND_ORDER: DesignKind[] = ['resume', 'invitation', 'card', 'photo', 'compare'];

type V = Record<string, string | undefined>;
const s = (v: V, k: string) => (v[k] ?? '').replace(/\s+/g, ' ').trim();
const rows = (v: V, k: string) => (v[k] ?? '').split(/\n+/).map(x => x.replace(/\s+/g, ' ').trim()).filter(Boolean);

/** Can it be saved: the one field a design can't do without, and the photo where the kind is built on one. */
export const ready = (kind: DesignKind, v: V, hasPhoto: boolean) => s(v, KINDS[kind].need).length >= 2 && (!KINDS[kind].photo || hasPhoto) && (kind !== 'compare' || s(v, 'two').length >= 2);

function resume(v: V, L: Look): Op[] {
  const { w, h } = KINDS.resume; const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.bg }, { t: 'rect', x: 0, y: 0, w, h: 92, fill: L.accent }];
  cardLines(s(v, 'name'), 26, 1).forEach(l => out.push({ t: 'text', x: 28, y: 44, size: 24, weight: '800', fill: L.onAccent, text: l }));
  if (s(v, 'role')) out.push({ t: 'text', x: 28, y: 64, size: 12, fill: L.onAccent, text: cardLines(s(v, 'role'), 56, 1)[0] });
  const contact = [s(v, 'phone'), s(v, 'email'), s(v, 'city')].filter(Boolean).join('  ·  ');
  if (contact) out.push({ t: 'text', x: 28, y: 82, size: 9, fill: L.onAccent, text: cardLines(contact, 84, 1)[0] });
  let y = 118; const room = () => y < h - 34;
  const head = (t: string) => { out.push({ t: 'text', x: 28, y, size: 11, weight: '800', fill: L.accent, text: t.toUpperCase() }, { t: 'rect', x: 28, y: y + 5, w: w - 56, h: 1, fill: L.accent, opacity: 0.35 }); y += 22; };
  const para = (t: string, width: number, max: number, bullet = false) => cardLines(t, width, max).forEach((l, i) => { if (!room()) return;
    if (bullet && i === 0) out.push({ t: 'rect', x: 28, y: y - 5, w: 3, h: 3, fill: L.accent, r: 1.5 });
    out.push({ t: 'text', x: bullet ? 38 : 28, y, size: 10, fill: i === 0 && bullet ? L.ink : bullet ? L.soft : L.ink, text: l }); y += 14; });
  if (s(v, 'about')) { head('About'); para(s(v, 'about'), 78, 5); y += 10; }
  if (rows(v, 'work').length && room()) { head('Work'); rows(v, 'work').slice(0, 8).forEach(r => { para(r, 74, 3, true); y += 3; }); y += 8; }
  if (rows(v, 'study').length && room()) { head('Education'); rows(v, 'study').slice(0, 5).forEach(r => { para(r, 74, 2, true); y += 3; }); y += 8; }
  if (s(v, 'skills') && room()) { head('Skills'); para(s(v, 'skills').split(/\s*,\s*/).filter(Boolean).join('  ·  '), 78, 4); }
  return out;
}

function invitation(v: V, L: Look): Op[] {
  const { w, h } = KINDS.invitation; const mid = w / 2;
  const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.bg }, { t: 'rect', x: 14, y: 14, w: w - 28, h: h - 28, fill: L.accent, r: 14 }, { t: 'rect', x: 18, y: 18, w: w - 36, h: h - 36, fill: L.bg, r: 11 }];
  let y = 92; const put = (t: string, size: number, fill: string, width: number, max: number, weight: '400' | '700' | '800' = '400', gap = 8) => {
    cardLines(t, width, max).forEach(l => { out.push({ t: 'text', x: mid, y, size, fill, weight, anchor: 'middle', text: l }); y += size * 1.3; }); y += gap; };
  put(s(v, 'top') || 'You are invited', 13, L.soft, 40, 1, '400', 22);
  put(s(v, 'title'), 30, L.accent, 18, 3, '800', 14);
  if (s(v, 'names')) put(s(v, 'names'), 18, L.ink, 28, 2, '700', 18);
  out.push({ t: 'rect', x: mid - 30, y: y - 6, w: 60, h: 2, fill: L.accent, r: 1 }); y += 22;
  if (s(v, 'when')) put(s(v, 'when'), 15, L.ink, 34, 2, '700', 10);
  if (s(v, 'where')) put(s(v, 'where'), 13, L.soft, 40, 3, '400', 10);
  const foot = [s(v, 'from') && `From ${s(v, 'from')}`, s(v, 'reply') && `Reply: ${s(v, 'reply')}`].filter(Boolean) as string[];
  foot.forEach((l, i) => out.push({ t: 'text', x: mid, y: h - 52 + i * 17, size: 12, fill: L.soft, anchor: 'middle', text: cardLines(l, 46, 1)[0] }));
  return out;
}

function card(v: V, L: Look): Op[] {
  const { w, h } = KINDS.card; const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.bg }, { t: 'rect', x: 0, y: 0, w: 12, h, fill: L.accent }];
  out.push({ t: 'text', x: 34, y: 58, size: 22, weight: '800', fill: L.ink, text: cardLines(s(v, 'name'), 28, 1)[0] ?? '' });
  if (s(v, 'role')) out.push({ t: 'text', x: 34, y: 78, size: 12, fill: L.soft, text: cardLines(s(v, 'role'), 52, 1)[0] });
  if (s(v, 'shop')) out.push({ t: 'text', x: 34, y: 104, size: 14, weight: '700', fill: L.accent, text: cardLines(s(v, 'shop'), 44, 1)[0] });
  out.push({ t: 'rect', x: 34, y: 120, w: w - 68, h: 1, fill: L.accent, opacity: 0.35 });
  let y = 144; const line = (t: string, max = 1) => cardLines(t, 60, max).forEach(l => { if (y > h - 16) return; out.push({ t: 'text', x: 34, y, size: 11, fill: L.ink, text: l }); y += 16; });
  [s(v, 'phone'), s(v, 'email'), s(v, 'site')].filter(Boolean).forEach(t => line(t)); if (s(v, 'address')) line(s(v, 'address'), 2);
  return out;
}

function photo(v: V, L: Look): Op[] {
  const { w, h } = KINDS.photo; const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.accent }, { t: 'photo', x: 0, y: 0, w, h }];
  const title = cardLines(s(v, 'title'), 24, 2), small = s(v, 'line') ? cardLines(s(v, 'line'), 46, 2) : []; const from = s(v, 'from');
  const band = 26 + title.length * 30 + small.length * 17 + (from ? 18 : 0); let y = h - band + 34;
  out.push({ t: 'rect', x: 0, y: h - band, w, h: band, fill: '#0E1838', opacity: 0.72 });
  title.forEach(l => { out.push({ t: 'text', x: 22, y, size: 24, weight: '800', fill: '#FFFFFF', text: l }); y += 30; }); y -= 8;
  small.forEach(l => { out.push({ t: 'text', x: 22, y, size: 13, fill: '#FFFFFF', text: l }); y += 17; });
  if (from) out.push({ t: 'text', x: w - 22, y: h - 14, size: 11, fill: '#C9CEE0', anchor: 'end', text: cardLines(from, 40, 1)[0] });
  return out;
}

function compare(v: V, L: Look): Op[] {
  const { w, h } = KINDS.compare; const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.bg }]; const title = s(v, 'title') ? cardLines(s(v, 'title'), 30, 2) : [];
  title.forEach((l, i) => out.push({ t: 'text', x: w / 2, y: 46 + i * 26, size: 21, weight: '800', anchor: 'middle', fill: L.ink, text: l }));
  const top = title.length ? 46 + title.length * 26 : 24, end = s(v, 'end'), low = h - (end ? 62 : 24), wide = (w - 48 - 12) / 2;
  ([['one', 'onelines'], ['two', 'twolines']] as const).forEach(([name, lines], i) => { const x = 24 + i * (wide + 12);
    out.push({ t: 'rect', x, y: top, w: wide, h: low - top, r: 16, fill: L.accent, opacity: 0.12 }, { t: 'rect', x, y: top, w: wide, h: 56, r: 16, fill: L.accent });
    const head = cardLines(s(v, name), 16, 2); head.forEach((l, k) => out.push({ t: 'text', x: x + wide / 2, y: top + (head.length === 1 ? 34 : 25) + k * 18, size: head.length === 1 ? 17 : 14, weight: '800', anchor: 'middle', fill: L.onAccent, text: l }));
    let y = top + 84; rows(v, lines).slice(0, 5).forEach(r => { const ls = cardLines(r, 21, 3); if (y + ls.length * 16 > low - 8) return; out.push({ t: 'rect', x: x + 14, y: y - 8, w: 5, h: 5, r: 2.5, fill: L.accent }); ls.forEach(l => { out.push({ t: 'text', x: x + 26, y, size: 12.5, fill: L.ink, text: l }); y += 16; }); y += 10; }); });
  if (end) out.push({ t: 'text', x: w / 2, y: h - 28, size: 14, weight: '700', anchor: 'middle', fill: L.accent, text: cardLines(end, 44, 1)[0] });
  return out;
}

/** Every draw step of one design, in order. Words never leave the sheet: a long text is cut with … (cardLines). */
export function layout(kind: DesignKind, v: V, look: Look): Op[] { return { resume, invitation, card, photo, compare }[kind](v, look); }

/** Pixels of the saved picture: sharp enough to print (a resume is A4 at about 150 dots an inch). */
export const pixels = (kind: DesignKind) => { const k = KINDS[kind]; const f = kind === 'resume' ? 3 : kind === 'card' ? 2.5 : 2.7; return { width: Math.round(k.w * f), height: Math.round(k.h * f) }; };
export const fileName = (kind: DesignKind, v: V) => `${KINDS[kind].name.replace(/\s+/g, '-')}-${(s(v, KINDS[kind].need) || 'design').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '').slice(0, 30) || 'design'}`.toLowerCase();

// Story maker, slides (server switch storyMaker, OFF): the person's own words, one part on each slide. A blank line starts a new slide;
// the first line of a part is its heading. No model writes or changes anything: what is typed is what is shown.
export const SLIDE = { w: 400, h: 500 }; export const SLIDES_MAX = 10; export const STORY_TEXT_MAX = 2500;
export type Slide = { title: string; body: string };
export function slidesOf(text: string): Slide[] {
  return text.replace(/\r/g, '').split(/\n\s*\n+/).map(p => p.trim()).filter(Boolean).slice(0, SLIDES_MAX).map(p => {
    const [first, ...rest] = p.split('\n').map(x => x.replace(/\s+/g, ' ').trim()).filter(Boolean);
    return rest.length ? { title: first, body: rest.join(' ') } : first.length <= 60 ? { title: first, body: '' } : { title: '', body: first }; });
}
export function slideOps(sl: Slide, i: number, n: number, L: Look, from: string): Op[] {
  const { w, h } = SLIDE; const out: Op[] = [{ t: 'rect', x: 0, y: 0, w, h, fill: L.bg }, { t: 'rect', x: 0, y: 0, w, h: 8, fill: L.accent }];
  const title = sl.title ? cardLines(sl.title, 20, 3) : []; const big = !sl.body;
  const body = sl.body ? cardLines(sl.body, 34, title.length ? 11 : 14) : [];
  let y = big ? h / 2 - (title.length - 1) * 19 : 84;
  title.forEach(l => { out.push({ t: 'text', x: big ? w / 2 : 30, y, size: big ? 32 : 26, weight: '800', fill: L.accent, anchor: big ? 'middle' : 'start', text: l }); y += big ? 40 : 33; });
  if (title.length && body.length) { out.push({ t: 'rect', x: 30, y: y - 12, w: 44, h: 3, fill: L.accent, r: 1.5 }); y += 18; }
  body.forEach(l => { out.push({ t: 'text', x: 30, y, size: 17, fill: L.ink, text: l }); y += 26; });
  const f = from.replace(/\s+/g, ' ').trim(); if (f) out.push({ t: 'text', x: 30, y: h - 24, size: 11, fill: L.soft, text: cardLines(f, 44, 1)[0] });
  out.push({ t: 'text', x: w - 30, y: h - 24, size: 11, fill: L.soft, anchor: 'end', text: `${i + 1} / ${n}` });
  return out;
}
export const SLIDE_PX = { width: 1080, height: 1350 };
