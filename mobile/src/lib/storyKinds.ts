// What a story can become besides slides (owner 14 Dec 2026; server switches storyMap, storyTimeline, storyQuiz, storyComic, storyVideo, all OFF).
// Pure: the person's own words in, draw steps out, on the same 4:5 sheet as the slides, so pictures, PDF and video all come from one drawing.
// Nothing is written for the person and no model is used. The people in the comic are our own simple drawings.
import { cardLines } from './cardLines';
import { SLIDE, SLIDES_MAX, slideOps, slidesOf, type Look, type Op } from './designKinds';

export type StoryKind = 'slides' | 'map' | 'timeline' | 'quiz' | 'comic';
export const STORY_KINDS: StoryKind[] = ['slides', 'map', 'timeline', 'quiz', 'comic'];
const one = (x: string) => x.replace(/\s+/g, ' ').trim();
const lines = (t: string) => t.replace(/\r/g, '').split('\n').map(one).filter(Boolean);
const blocks = (t: string) => t.replace(/\r/g, '').split(/\n\s*\n+/).map(lines).filter(b => b.length);
const { w: W, h: H } = SLIDE;
const page = (L: Look): Op[] => [{ t: 'rect', x: 0, y: 0, w: W, h: H, fill: L.bg }, { t: 'rect', x: 0, y: 0, w: W, h: 8, fill: L.accent }];
const foot = (out: Op[], i: number, n: number, L: Look, from: string): Op[] => { const f = one(from);
  if (f) out.push({ t: 'text', x: 18, y: H - 10, size: 10, fill: L.soft, text: cardLines(f, 44, 1)[0] }); if (n > 1) out.push({ t: 'text', x: W - 18, y: H - 10, size: 10, fill: L.soft, anchor: 'end', text: `${i + 1} / ${n}` }); return out; };
const chunk = <T,>(a: T[], n: number): T[][] => Array.from({ length: Math.ceil(a.length / n) }, (_, i) => a.slice(i * n, i * n + n));

// ---- map: the first line is the main idea; every other line is a part, "Part: one, two, three"
export type Branch = { name: string; leaves: string[] };
export function mapOf(text: string): { centre: string; branches: Branch[] } {
  const [centre = '', ...rest] = lines(text);
  return { centre, branches: rest.slice(0, 6 * SLIDES_MAX).map(l => { const m = /^([^:]{1,60}):\s*(.+)$/.exec(l); return m ? { name: one(m[1]), leaves: m[2].split(/;|,(?!\d)/).map(one).filter(Boolean) } : { name: l, leaves: [] }; }) };
}
function mapPages(text: string, L: Look, from: string): Op[][] {
  const m = mapOf(text); if (!m.centre) return []; const pages = m.branches.length ? chunk(m.branches, 6) : [[]]; const rowY = [22, 232, 354], BW = 172, BH = 112, MID = 186;
  return pages.map((bs, pi) => { const out = page(L);
    bs.forEach((_, i) => { const y = rowY[i >> 1] + BH / 2, left = i % 2 === 0; out.push({ t: 'path', d: `M ${W / 2} ${MID} L ${W / 2} ${y} L ${left ? 16 + BW : W - 16 - BW} ${y}`, stroke: L.accent, sw: 3 }); });
    const c = cardLines(m.centre, 24, 2); out.push({ t: 'rect', x: 60, y: MID - 32, w: W - 120, h: 64, r: 20, fill: L.accent });
    c.forEach((l, i) => out.push({ t: 'text', x: W / 2, y: MID + 6 + (i - (c.length - 1) / 2) * 22, size: 18, weight: '800', anchor: 'middle', fill: L.onAccent, text: l }));
    bs.forEach((b, i) => { const x = i % 2 ? W - 16 - BW : 16; let y = rowY[i >> 1]; out.push({ t: 'rect', x, y, w: BW, h: BH, r: 14, fill: L.accent, opacity: 0.12 });
      y += 22; cardLines(b.name, 19, 2).forEach(l => { out.push({ t: 'text', x: x + 12, y, size: 14, weight: '800', fill: L.ink, text: l }); y += 17; });
      const end = rowY[i >> 1] + BH - 8; const all = b.leaves.map(v => cardLines(v, 22, 2)); let shown = 0;
      for (const ls of all) { if (y + (ls.length - 1) * 14 > end) break; out.push({ t: 'circle', x: x + 15, y: y - 4, r: 2, fill: L.accent }); ls.forEach(l => { out.push({ t: 'text', x: x + 23, y, size: 12, fill: L.soft, text: l }); y += 14; }); shown++; }
      if (shown < all.length) out.push({ t: 'text', x: x + BW - 12, y: end, size: 12, weight: '800', anchor: 'end', fill: L.accent, text: `+${all.length - shown}…` }); });
    return foot(out, pi, pages.length, L, from); });
}

// ---- timeline: one line for each event, "2019 - We opened the shop"; a first line without a date is the heading
export type Event = { when: string; what: string };
export function timelineOf(text: string): { title: string; events: Event[] } {
  const ev = lines(text).map(l => { const m = /^(.{1,24}?)(?:\s+[-–—|]\s+|\s*[–—]\s*|:\s+)(.+)$/.exec(l); return m ? { when: one(m[1]), what: one(m[2]) } : { when: '', what: l }; });
  const title = ev.length > 1 && !ev[0].when ? ev.shift()!.what : ''; return { title, events: ev.slice(0, 5 * SLIDES_MAX) };
}
function timelinePages(text: string, L: Look, from: string): Op[][] {
  const t = timelineOf(text); const pages = chunk(t.events, 5);
  return pages.map((ev, pi) => { const out = page(L); let top = 34;
    if (t.title) { cardLines(t.title, 28, 1).forEach(l => out.push({ t: 'text', x: 24, y: 44, size: 23, weight: '800', fill: L.accent, text: l })); top = 70; }
    const step = (H - 40 - top) / 5; out.push({ t: 'rect', x: 34, y: top + 6, w: 4, h: Math.max(4, step * (ev.length - 1)), r: 2, fill: L.accent, opacity: 0.4 });
    ev.forEach((e, i) => { let y = top + 12 + i * step; out.push({ t: 'circle', x: 36, y: y - 5, r: 9, fill: L.accent }, { t: 'circle', x: 36, y: y - 5, r: 4, fill: L.bg });
      if (e.when) { out.push({ t: 'text', x: 60, y, size: 16, weight: '800', fill: L.accent, text: cardLines(e.when, 24, 1)[0] }); y += 20; }
      cardLines(e.what, 36, e.when ? 3 : 4).forEach(l => { out.push({ t: 'text', x: 60, y, size: 14, fill: L.ink, text: l }); y += 18; }); });
    return foot(out, pi, pages.length, L, from); });
}

// ---- quiz: a question, then 2 to 4 answers on their own lines, a * in front of the right one; an empty line before the next question
export const QUIZ_MAX = 8;
export type Question = { q: string; answers: string[]; right: number };
export function quizOf(text: string): { questions: Question[]; wrong: number[] } {
  const questions: Question[] = [], wrong: number[] = [];      // wrong: the numbers of the parts that aren't a question yet
  blocks(text).slice(0, QUIZ_MAX).forEach(([q, ...a], i) => { const marks = a.map(x => x.startsWith('*')); const answers = a.map(x => one(x.replace(/^\*+/, '')));
    if (answers.length < 2 || answers.length > 4 || answers.some(x => !x) || marks.filter(Boolean).length !== 1) wrong.push(i + 1); else questions.push({ q, answers, right: marks.indexOf(true) }); });
  return { questions, wrong };
}
const LETTER = ['A', 'B', 'C', 'D'];
function quizPages(text: string, L: Look, from: string): Op[][] {
  const { questions } = quizOf(text); if (!questions.length) return []; const n = questions.length + 1;
  const pages = questions.map((x, pi) => { const out = page(L); out.push({ t: 'circle', x: 46, y: 58, r: 22, fill: L.accent }, { t: 'text', x: 46, y: 65, size: 20, weight: '800', anchor: 'middle', fill: L.onAccent, text: String(pi + 1) });
    let y = 112; cardLines(x.q, 26, 4).forEach(l => { out.push({ t: 'text', x: 24, y, size: 21, weight: '800', fill: L.ink, text: l }); y += 27; }); y = Math.max(y, 180);
    x.answers.forEach((a, i) => { out.push({ t: 'rect', x: 24, y, w: W - 48, h: 56, r: 14, fill: L.accent, opacity: 0.12 }, { t: 'text', x: 44, y: y + 34, size: 17, weight: '800', fill: L.accent, text: LETTER[i] });
      const ls = cardLines(a, 32, 2); ls.forEach((l, k) => out.push({ t: 'text', x: 72, y: y + 33 + (k - (ls.length - 1) / 2) * 18, size: 15, fill: L.ink, text: l })); y += 66; });
    return foot(out, pi, n, L, from); });
  const ans = page(L); questions.forEach((x, i) => { const y = 40 + i * 54; ans.push({ t: 'text', x: 24, y, size: 18, weight: '800', fill: L.accent, text: `${i + 1}  ${LETTER[x.right]}` }); cardLines(x.answers[x.right], 34, 2).forEach((l, k) => ans.push({ t: 'text', x: 76, y: y + k * 17, size: 15, fill: L.ink, text: l })); });
  return [...pages, foot(ans, n - 1, n, L, from)];
}

// ---- comic: an empty line starts a new picture. "Asha: Good morning!" is said by Asha; a line without a name is told above the picture
export type Place = 'outside' | 'room' | 'night'; export const PLACES: Place[] = ['outside', 'room', 'night'];
export type Panel = { told: string; says: { who: string; words: string }[] };
export function comicOf(text: string): { panels: Panel[]; people: string[]; crowded: number[] } {
  const people: string[] = [], crowded: number[] = [];      // crowded: pictures with more than two people speaking
  const panels = blocks(text).slice(0, 2 * SLIDES_MAX).map((b, i) => { const p: Panel = { told: '', says: [] };
    for (const l of b) { const m = /^([^:]{1,20}):\s*(.+)$/.exec(l); if (!m) { p.told = one(`${p.told} ${l}`); continue; }
      const who = one(m[1]); if (!people.includes(who)) people.push(who); const had = p.says.find(x => x.who === who);
      if (had) had.words += ` ${one(m[2])}`; else if (p.says.length < 2) p.says.push({ who, words: one(m[2]) }); else if (!crowded.includes(i + 1)) crowded.push(i + 1); }
    return p; });
  return { panels, people, crowded };
}
const SKIN = ['#E8B48A', '#C98A5E', '#A56A43', '#F1C7A3'], SHIRT = ['#F97316', '#2563EB', '#DB2777', '#7C3AED', '#EAB308', '#DC2626'], HAIR = ['#22150F', '#3B2417', '#111827'];
/** One of our own people, from the chest up: the same name always looks the same. */
function person(cx: number, base: number, n: number, words: string, faces: 1 | -1): Op[] {
  const y = base - 62, skin = SKIN[n % SKIN.length], hair = HAIR[n % HAIR.length]; const out: Op[] = [];
  if (n % 2) out.push({ t: 'path', d: `M ${cx - 24} ${y} Q ${cx - 27} ${y + 38} ${cx - 17} ${y + 42} L ${cx + 17} ${y + 42} Q ${cx + 27} ${y + 38} ${cx + 24} ${y} Z`, fill: hair });      // long hair, behind
  out.push({ t: 'path', d: `M ${cx - 38} ${base} Q ${cx - 36} ${base - 32} ${cx - 12} ${base - 35} L ${cx + 12} ${base - 35} Q ${cx + 36} ${base - 32} ${cx + 38} ${base} Z`, fill: SHIRT[n % SHIRT.length] },
    { t: 'rect', x: cx - 7, y: y + 14, w: 14, h: 18, r: 6, fill: skin }, { t: 'circle', x: cx, y, r: 22, fill: skin },
    { t: 'path', d: n % 3 === 2 ? `M ${cx - 23} ${y - 2} Q ${cx - 26} ${y - 30} ${cx} ${y - 29} Q ${cx + 26} ${y - 30} ${cx + 23} ${y - 2} Q ${cx + 12} ${y - 18} ${cx} ${y - 12} Q ${cx - 12} ${y - 18} ${cx - 23} ${y - 2} Z` : `M ${cx - 23} ${y - 1} Q ${cx - 24} ${y - 26} ${cx} ${y - 26} Q ${cx + 24} ${y - 26} ${cx + 23} ${y - 1} Q ${cx + 10} ${y - 15} ${cx - 23} ${y - 1} Z`, fill: hair });
  const ex = faces * 4; out.push({ t: 'circle', x: cx - 8 + ex, y: y + 1, r: 2.4, fill: '#1B1B2A' }, { t: 'circle', x: cx + 8 + ex, y: y + 1, r: 2.4, fill: '#1B1B2A' });
  if (/!\s*$/.test(words)) out.push({ t: 'path', d: `M ${cx - 7 + ex} ${y + 8} Q ${cx + ex} ${y + 20} ${cx + 7 + ex} ${y + 8} Z`, fill: '#7F1D1D' });
  else if (/\?\s*$/.test(words)) out.push({ t: 'circle', x: cx + ex, y: y + 12, r: 3, fill: '#7F1D1D' });
  else out.push({ t: 'path', d: `M ${cx - 6 + ex} ${y + 10} Q ${cx + ex} ${y + 15} ${cx + 6 + ex} ${y + 10}`, stroke: '#7F1D1D', sw: 2 });
  return out;
}
function backdrop(p: Place, x: number, y: number, w: number, h: number): Op[] {
  if (p === 'room') return [{ t: 'rect', x, y, w, h, fill: '#FDE9D3' }, { t: 'rect', x, y: y + h - 34, w, h: 34, fill: '#C68B59' }, { t: 'rect', x: x + w / 2 - 34, y: y + h - 124, w: 68, h: 56, r: 4, fill: '#FFFFFF' }, { t: 'rect', x: x + w / 2 - 29, y: y + h - 119, w: 27, h: 46, fill: '#BAE0FF' }, { t: 'rect', x: x + w / 2 + 2, y: y + h - 119, w: 27, h: 46, fill: '#BAE0FF' }];
  const night = p === 'night', hill = (dx: number, r: string) => ({ t: 'path' as const, d: `M ${x} ${y + h - 30} Q ${x + dx} ${y + h - 104} ${x + w * 0.62} ${y + h - 30} Z`, fill: r });
  return [{ t: 'rect', x, y, w, h, fill: night ? '#1E2A5A' : '#CDE7FF' }, { t: 'circle', x: x + w / 2, y: y + h - 112, r: 15, fill: night ? '#F5F3D7' : '#FFC94D' }, ...(night ? [40, 120, 250, 330].map((d, i) => ({ t: 'circle' as const, x: x + d, y: y + 46 + (i % 2) * 22, r: 1.6, fill: '#FFFFFF' })) : []),
    hill(w * 0.28, night ? '#2F3C78' : '#B9B5E8'), { t: 'rect', x, y: y + h - 34, w, h: 34, fill: night ? '#3A3560' : '#EBCB93' }];
}
/** Chosen drawn people for the names of a comic: n is the first of three pictures of the sheet: calm, laughing, speaking. */
export type Cast = Record<string, { n: number; ratio: number; /** their dress over all three */ over?: number; /** the small word under one's own avatar */ mark?: string }>;
const mood = (words: string) => (/!\s*$/.test(words) ? 1 : /\?\s*$/.test(words) ? 2 : 0);
function comicPages(text: string, L: Look, from: string, place: Place, cast: Cast = {}): Op[][] {
  const c = comicOf(text); const pages = chunk(c.panels, 2); const X = 16, PW = W - 32, PH = 226;
  return pages.map((ps, pi) => { const out: Op[] = page(L);
    ps.forEach((p, k) => { const y = 18 + k * (PH + 10); out.push(...backdrop(place, X, y, PW, PH)); let top = y + 8;
      if (p.told) { const ls = cardLines(p.told, p.says.length ? 46 : 38, p.says.length ? 2 : 5), sz = p.says.length ? 13 : 16; out.push({ t: 'rect', x: X, y, w: PW, h: ls.length * (sz + 4) + 12, fill: L.accent }); ls.forEach((l, i) => out.push({ t: 'text', x: X + 12, y: y + sz + 6 + i * (sz + 4), size: sz, weight: '700', fill: L.onAccent, text: l })); top = y + ls.length * (sz + 4) + 18; }
      const base = y + PH, head = base - 96; const solo = p.says.length === 1;
      p.says.forEach((s, i) => { const n = c.people.indexOf(s.who), left = solo ? n % 2 === 0 : i === 0, cx = left ? X + 62 : X + PW - 62; const own = cast[s.who]; if (own) { const w = Math.min(112 * own.ratio, 116), h = w / own.ratio; out.push({ t: 'photo', x: cx - w / 2, y: base - h, w, h, n: own.n + mood(s.words), meet: true }); if (own.over !== undefined) out.push({ t: 'photo', x: cx - w / 2, y: base - h, w, h, n: own.over, meet: true });
          if (own.mark) out.push({ t: 'rect', x: cx - 20, y: base - 13, w: 40, h: 11, r: 5.5, fill: '#10121C', opacity: 0.62 }, { t: 'text', x: cx, y: base - 5, size: 7.5, weight: '700', anchor: 'middle', fill: '#FFFFFF', text: own.mark }); } else out.push(...person(cx, base, n, s.words, left ? 1 : -1));
        const bw = solo ? 250 : 174, bx = left ? X + 6 : X + PW - 6 - bw; const room = Math.max(1, Math.floor((head - top - 14) / 15)); const ls = cardLines(s.words, solo ? 36 : 24, Math.min(room, 6)), bh = ls.length * 15 + 12;
        out.push({ t: 'path', d: `M ${cx - 7} ${top + bh - 2} L ${cx + 9} ${top + bh - 2} L ${cx + 3} ${top + bh + 11} Z`, fill: '#FFFFFF' }, { t: 'rect', x: bx, y: top, w: bw, h: bh, r: 12, fill: '#FFFFFF' });
        ls.forEach((l, j) => out.push({ t: 'text', x: bx + 10, y: top + 17 + j * 15, size: 12.5, weight: '700', fill: '#1B1B2A', text: l }));
        const nx = left ? cx + 44 : cx - 44; out.push({ t: 'text', x: nx, y: base - 10, size: 12, weight: '800', anchor: left ? 'start' : 'end', fill: place === 'night' ? '#FFFFFF' : '#1B1B2A', text: cardLines(s.who, 12, 1)[0] }); });
    });
    return foot(out, pi, pages.length, L, from); });
}

export function storyPages(kind: StoryKind, text: string, L: Look, from: string, place: Place = 'outside', cast?: Cast): Op[][] {
  if (kind === 'map') return mapPages(text, L, from); if (kind === 'timeline') return timelinePages(text, L, from);
  if (kind === 'quiz') return quizPages(text, L, from); if (kind === 'comic') return comicPages(text, L, from, place, cast);
  const s = slidesOf(text); return s.map((x, i) => slideOps(x, i, s.length, L, from));
}
/** Parts past what fits (ten sheets, eight questions): said to the person, never dropped in silence. */
export function leftOut(kind: StoryKind, text: string): number {
  const over = (n: number, max: number) => Math.max(0, n - max);
  return kind === 'map' ? over(lines(text).length - 1, 6 * SLIDES_MAX) : kind === 'timeline' ? over(lines(text).length - 1, 5 * SLIDES_MAX) : over(blocks(text).length, kind === 'quiz' ? QUIZ_MAX : kind === 'comic' ? 2 * SLIDES_MAX : SLIDES_MAX);
}
/** Did any words not fit on their sheet (a line that ends with …, which the person didn't type). */
export const wasCut = (pages: Op[][], text: string): boolean => pages.some(p => p.some(o => o.t === 'text' && o.text.endsWith('…') && !text.includes(o.text.slice(-4))));
