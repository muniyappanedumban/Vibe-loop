// My Day, the newer parts (owner's yes, 16 Dec): rings and days in a row, routines, year garden, little friend, savings jars, RAJI's "empty my head",
// plan by energy and the spoken brief. Plain rules only (test/myDayMore.test.ts): no model, no network; what is typed stays on this phone.
import { dayOf, daysUpTo } from './myDayStoreCore';
import { datesOn, type OwnDate } from './myDayRest';
import type { Slot } from './myDayRaji';

export type Habit = { id: string; name: string; goal?: number };
/** How much of a habit is done: true (older notes) or a count. */
export const habitPart = (v: unknown, goal = 1): number => v === true ? 1 : typeof v === 'number' && v > 0 ? Math.min(1, v / Math.max(1, goal)) : 0;
/** Days in a row up to today, oldest first in. Today not done yet breaks nothing, and one missed day in any seven is a rest day. */
export function inARow(done: boolean[]): number {
  let n = 0, rest = -99; const last = done.length - 1;
  for (let i = last, back = 0; i >= 0; i--, back++) {
    if (done[i]) { n++; continue; }
    if (back === 0) continue;
    if (back - rest < 7) break;
    if (!done.slice(0, i).some(Boolean) || !done[i - 1]) break;
    rest = back;
  }
  return n;
}

export type Step = { id: string; name: string; min: number };
export type Routine = { id: string; name: string; time?: string; steps: Step[] };
export const minutesOf = (r: Pick<Routine, 'steps'>): number => r.steps.reduce((a, s) => a + s.min, 0);
export const MAX_ROUTINES = 6, MAX_STEPS = 15;

/** Every day of the year of `today`, and how many of them have come. */
export function yearDays(today: string): { days: string[]; come: number } {
  const y = +today.slice(0, 4), end = `${y}-12-31`, n = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0) ? 366 : 365, days = daysUpTo(end, n);
  return { days, come: days.indexOf(today) + 1 };
}

/** The little friend grows with days on which the person cared for themselves. It only grows: a missed day takes nothing away. */
export const STAGES = [0, 1, 3, 7, 14, 30, 60] as const;
export function growth(days: number): { stage: number; next: number | null; pct: number } {
  let stage = 0; STAGES.forEach((d, i) => { if (days >= d) stage = i; });
  const next = STAGES[stage + 1] ?? null; return { stage, next: next === null ? null : next - days, pct: next === null ? 100 : Math.round((days - STAGES[stage]) / (next - STAGES[stage]) * 100) };
}

/** A jar is a note of money put aside somewhere else. Whole rupees; taking out never goes below zero. */
export type Move = { at: number; amount: number };
export type Jar = { id: string; name: string; goal: number; by?: string; moves: Move[] };
export const MAX_JAR = 100_000_000;
export const inJar = (j: Pick<Jar, 'moves'>): number => j.moves.reduce((a, m) => Math.max(0, a + m.amount), 0);
export const rupees = (t: string): number | null => { const s = t.replace(/[₹,\s]/g, ''); if (!/^\d{1,9}$/.test(s)) return null; const n = +s; return n > 0 && n <= MAX_JAR ? n : null; };
export const jarPct = (have: number, goal: number): number => goal > 0 ? Math.min(100, Math.round(have / goal * 100)) : 0;

// ---- empty my head: spoken or typed words, sorted into lists by fixed word rules ----
export type Thought = { kind: 'todo' | 'date' | 'shop' | 'idea' | 'message'; text: string; date?: string; to?: string };
const WEEK = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'], MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const DO = 'call|buy|get|pick up|order|tell|message|text|remind|pay|book|send|write|finish|clean|fix|take|bring|go|meet|ask|check|email|wash|cook|return|renew|submit|an idea|idea|i need to|i have to|i must|don[’\']?t forget';
/** A day said in words, as yyyy-mm-dd: today, tomorrow, a weekday (the next one), "18 December", "18/12". A day of the year already past means next year. */
export function dayIn(text: string, today: string): string | null {
  const s = text.toLowerCase(), [y, m, d] = today.split('-').map(Number); const at = (n: number) => dayOf(new Date(y, m - 1, d + n, 12));
  if (/\bday after tomorrow\b/.test(s)) return at(2); if (/\btomorrow\b/.test(s)) return at(1); if (/\b(today|tonight)\b/.test(s)) return at(0);
  const a = /\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/.exec(s), b = /\b(\d{1,2})[/-](\d{1,2})\b/.exec(s);
  const dd = a ? +a[1] : b ? +b[1] : 0, mm = a ? MONTHS.indexOf(a[2]) : b ? +b[2] - 1 : -1;
  if (dd && mm >= 0 && mm < 12) { for (const yy of [y, y + 1]) { const x = new Date(yy, mm, dd, 12); if (x.getMonth() !== mm) return null; const k = dayOf(x); if (k >= today) return k; } }
  const w = WEEK.findIndex(n => new RegExp(`\\b${n}\\b`).test(s)); if (w >= 0) { const here = new Date(y, m - 1, d, 12).getDay(); return at((w - here + 7) % 7); }
  return null;
}
const tidy = (t: string) => { const s = t.trim().replace(/^(?:and|also|then|so|oh)\s+/i, '').replace(/\s+/g, ' '); return s ? s[0].toUpperCase() + s.slice(1) : ''; };
export function sortHead(words: string, today: string): Thought[] {
  const bits = words.slice(0, 2000).split(/[.;\n,!?]+/).flatMap(b => b.split(new RegExp(`\\s+(?:and|then|also)\\s+(?=(?:${DO})\\b)`, 'i'))).map(tidy).filter(Boolean); const out: Thought[] = []; let shopping = false;
  for (const raw of bits) {
    const buy = /^(?:i need to |i have to |i must |remind me to |don[’']?t forget to )?(?:buy|pick up|order)\s+(.+)$/i.exec(raw);
    if (buy) { buy[1].split(/\s+and\s+/i).map(tidy).filter(Boolean).forEach(text => out.push({ kind: 'shop', text })); shopping = true; continue; }
    if (shopping && raw.split(' ').length <= 3 && !new RegExp(`^(?:${DO})\\b`, 'i').test(raw) && !dayIn(raw, today)) { raw.split(/\s+and\s+/i).map(tidy).filter(Boolean).forEach(text => out.push({ kind: 'shop', text })); continue; }
    shopping = false;
    const tell = /^(?:tell|message|text)\s+([\p{L}\p{M}]+)\s+(?:that\s+)?(.{2,})$/iu.exec(raw); if (tell) { out.push({ kind: 'message', to: tidy(tell[1]), text: tidy(tell[2]) }); continue; }
    const idea = /^(?:an? |i have an? |new )?ideas?\b\s*(?:for|about|:|-)?\s*(.*)$/i.exec(raw); if (idea) { out.push({ kind: 'idea', text: tidy(idea[1]) || raw }); continue; }
    const date = dayIn(raw, today) ?? undefined, act = new RegExp(`^(?:${DO}|remind me)\\b`, 'i').test(raw);
    if (date && !act) { out.push({ kind: 'date', text: tidy(raw.replace(/\s+(?:is|falls)?\s*(?:on|by)?\s*(?:(?:this|next|coming)\s+)?(?:today|tomorrow|tonight|day after tomorrow|(?:sun|mon|tues|wednes|thurs|fri|satur)day|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?[a-z]+|\d{1,2}[/-]\d{1,2}).*$/i, '')) || raw, date }); continue; }
    out.push({ kind: 'todo', text: tidy(raw.replace(/^(?:i need to|i have to|i must|remind me to|don[’']?t forget to)\s+/i, '')), ...(date ? { date } : {}) });
  }
  return out.slice(0, 40).map(t => ({ ...t, text: t.text.slice(0, 120) }));
}

// ---- plan by energy ----
export type Job = { id: string; text: string; hard: boolean; min: number };
export type Peak = 'morning' | 'afternoon' | 'evening';
export const PEAKS: Peak[] = ['morning', 'afternoon', 'evening'];
const HIGH: Record<Peak, [number, number]> = { morning: [9 * 60, 12 * 60], afternoon: [14 * 60, 17 * 60], evening: [17 * 60, 20 * 60] }, LOW: Record<Peak, [number, number]> = { morning: [13 * 60 + 30, 17 * 60], afternoon: [9 * 60, 12 * 60], evening: [10 * 60, 13 * 60] };
const hhmm = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
/** Hard work in the strong hours, easy work in the quiet ones, ten minutes between. What doesn't fit is given back, never squeezed in. `from`: minutes of the day already gone. */
export function energyPlan(jobs: Job[], peak: Peak, from = 0): { slots: Slot[]; left: Job[] } {
  const at = { high: Math.max(HIGH[peak][0], from), low: Math.max(LOW[peak][0], from) }, slots: Slot[] = [], left: Job[] = [];
  const put = (j: Job, k: 'high' | 'low') => { const end = (k === 'high' ? HIGH : LOW)[peak][1]; if (at[k] + j.min > end) return false; slots.push({ time: hhmm(at[k]), text: j.text, kind: 'own' }); at[k] += j.min + 10; return true; };
  for (const j of [...jobs].sort((a, b) => +b.hard - +a.hard)) if (!put(j, j.hard ? 'high' : 'low') && !put(j, j.hard ? 'low' : 'high')) left.push(j);
  return { slots: slots.sort((a, b) => a.time.localeCompare(b.time)), left };
}
/** The curve on the screen, 0 to 1 for each hour from 6 to 22. A picture of the person's own choice, not a measurement. */
export const curve = (peak: Peak): number[] => { const top = { morning: 10.5, afternoon: 15.5, evening: 18.5 }[peak]; return Array.from({ length: 17 }, (_, i) => { const h = i + 6; return Math.min(1, 0.18 + 0.8 * Math.exp(-((h - top) ** 2) / 5) + 0.35 * Math.exp(-((h - (peak === 'morning' ? 17 : 10)) ** 2) / 4)); }); };

// ---- the brief ----
export type BriefIn = { name: string; hour: number; say: string[]; plan: Slot[]; dates: OwnDate[]; today: string; sleep: number | null };
export type BriefWords = { morning: string; day: string; evening: string; plan: string; none: string; dates: string; slept: string };
/** What is read out, as short lines. Only what is there: an empty day says so. */
export function briefLines(b: BriefIn, w: BriefWords): string[] {
  const out = [`${b.hour < 12 ? w.morning : b.hour < 17 ? w.day : w.evening}${b.name ? `, ${b.name}` : ''}.`]; const left = b.plan.filter(s => !s.done).slice(0, 8), dates = datesOn(b.dates, b.today);
  if (left.length) out.push(`${w.plan} ${left.map(s => `${s.time}, ${s.text}`).join('. ')}.`); if (dates.length) out.push(`${w.dates} ${dates.map(d => d.name).join(', ')}.`);
  out.push(...b.say.filter(Boolean)); if (b.sleep !== null) out.push(w.slept.replace('{h}', String(Math.floor(b.sleep / 60))).replace('{m}', String(b.sleep % 60)));
  if (out.length === 1) out.push(w.none); return out;
}
