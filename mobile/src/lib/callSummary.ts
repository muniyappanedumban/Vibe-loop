// The summary of a call on this phone: the words for a chat, and one picture drawn with the Design maker's draw steps. Pure.
import { cardLines } from './cardLines';
import type { Look, Op } from './designKinds';
import { CARD_W } from './recipeCard';
import { dateTime } from './locale';

export type Way = 'chat' | 'pdf' | 'docx' | 'png' | 'link';
export type CallSummary = { id: string; convId: string; title: string; group: boolean; media: 'audio' | 'video'; at: number; secs: number; people: string[]; points: string[]; todos: { who: string | null; text: string }[];
  ways: Way[]; somebodySaidNo: boolean; keptUntil: number; linkDays: number; link: { until: number; mine: boolean } | null };
export type Words = { said: string; todo: string; note: string };
export const day = (t: number) => dateTime(new Date(t), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });
export const todoLine = (t: { who: string | null; text: string }) => (t.who ? `${t.who}: ${t.text}` : t.text);
const MOST = 3900;      // a chat message holds 4000

/** The summary as messages: whole, in as many messages as it needs, never cut inside a point. */
export function asMessages(s: CallSummary, w: Words, most = MOST): string[] {
  const lines = [`${s.title} · ${day(s.at)}`, ...(s.points.length ? ['', w.said, ...s.points.map(p => `• ${p}`)] : []), ...(s.todos.length ? ['', w.todo, ...s.todos.map(t => `• ${todoLine(t)}`)] : [])];
  const out: string[] = []; let now = '';
  for (const l of lines) { if (now && now.length + l.length + 1 > most) { out.push(now.trim()); now = ''; } now += (now ? '\n' : '') + l; }
  return now.trim() ? [...out, now.trim()] : out;
}

const PAD = 28, MIN_H = 420;
/** The picture grows with the summary: nothing is cut. */
export function summaryCard(s: CallSummary, w: Words, L: Look): { ops: Op[]; h: number } {
  const ops: Op[] = [{ t: 'rect', x: 0, y: 0, w: CARD_W, h: 10, fill: L.accent }]; let y = 24; const inner = CARD_W - PAD * 2;
  const say = (text: string, size: number, o: { x?: number; fill?: string; weight?: '700' | '800' } = {}) => { const x = o.x ?? PAD;
    for (const l of cardLines(text, Math.max(6, Math.floor((inner - (x - PAD)) / (size * (o.weight ? 0.6 : 0.56)))), 999)) { y += size * 1.35; ops.push({ t: 'text', x, y, size, fill: o.fill ?? L.ink, weight: o.weight, text: l }); } };
  const list = (name: string, items: string[]) => { if (!items.length) return; y += 14; say(name, 15, { weight: '800', fill: L.accent }); y += 2;
    for (const i of items) { const at = ops.length; y += 3; say(i, 13, { x: PAD + 14 }); const first = ops[at]; if (first?.t === 'text') ops.push({ t: 'circle', x: PAD + 4, y: first.y - 4.5, r: 2.5, fill: L.accent }); } };
  say(s.title, 24, { weight: '800' }); y += 4; say(day(s.at), 12, { fill: L.soft }); say(s.people.join(', '), 12, { fill: L.soft });
  list(w.said, s.points); list(w.todo, s.todos.map(todoLine)); y += 10; say(w.note, 10, { fill: L.soft });
  const h = Math.max(MIN_H, Math.ceil(y + 40)); ops.push({ t: 'text', x: CARD_W - PAD, y: h - 16, size: 10, fill: L.soft, anchor: 'end', text: 'LoopVib' });
  return { ops: [{ t: 'rect', x: 0, y: 0, w: CARD_W, h, fill: L.bg }, ...ops], h };
}
