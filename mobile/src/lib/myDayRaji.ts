// My Day: RAJI plans the day (features.myDayRaji; OFF). Pure rules for the screen. The plan and the chat are kept on this phone only (myDayStore);
// the server (POST /raji/day/plan) hears the words and only what the person ticked to include, and keeps nothing.
import type { Reminder } from './myDayRules';

export type Slot = { time: string; text: string; kind: string; fixed?: boolean; done?: boolean };
export type Plan = { slots: Slot[]; by: 'raji' | 'me' };
export type Mode = 'ask' | 'auto';
export type RajiChoices = { rajiMode?: Mode; wake?: string; sleep?: string; want?: string[] };
export type Answer = { kind: 'plan' | 'next' | 'fits' | 'swap' | 'unknown'; say: string; slots?: Slot[]; note?: string; day?: string; recipes?: { slug: string; title: string; minutes: number }[]; meal?: string; open?: string | null; lighter?: boolean; assumed?: boolean };
export type Line = { who: 'me' | 'raji'; text: string };
export const WANTS = ['walk', 'workout', 'yoga', 'meals', 'water', 'focus', 'sleep'] as const;
export const PLAN_REMINDER = 'raji-plan';
const two = (n: number) => String(n).padStart(2, '0');

export const validTime = (t: string): boolean => /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
export const clock = (d: Date): string => `${two(d.getHours())}:${two(d.getMinutes())}`;
export function nextDay(day: string): string { const [y, m, d] = day.split('-').map(Number); const x = new Date(y, m - 1, d + 1); return `${x.getFullYear()}-${two(x.getMonth() + 1)}-${two(x.getDate())}`; }
export const sorted = (slots: Slot[]): Slot[] => [...slots].sort((a, b) => a.time.localeCompare(b.time));
/** Planned things whose time has passed and that are not ticked. RAJI uses the number only to make the next plan lighter. */
export const missed = (slots: Slot[], now: string): number => slots.filter(s => !s.done && s.kind !== 'wake' && s.kind !== 'sleep' && s.time < now).length;
export const retime = (slots: Slot[], i: number, time: string): Slot[] => validTime(time) ? sorted(slots.map((s, k) => k === i ? { ...s, time } : s)) : slots;
export const without = (slots: Slot[], i: number): Slot[] => slots.filter((_, k) => k !== i);
export const tick = (slots: Slot[], i: number): Slot[] => slots.map((s, k) => k === i ? { ...s, done: !s.done } : s);
/** What goes to the server with the words: the person's own choices, and today's plan only when they left "include my plan" on. */
export function include(c: RajiChoices, today: Slot[] | null, now: string, share: boolean) {
  return { ...(c.wake && validTime(c.wake) ? { wake: c.wake } : {}), ...(c.sleep && validTime(c.sleep) ? { sleep: c.sleep } : {}), want: (c.want ?? []).filter(w => (WANTS as readonly string[]).includes(w)), now,
    ...(share && today ? { today: today.slice(0, 40).map(s => ({ time: s.time, text: s.text.slice(0, 120), kind: s.kind.slice(0, 12) })), missed: Math.min(30, missed(today, now)),
      fixed: today.filter(s => s.fixed && s.kind === 'own').slice(0, 20).map(s => ({ time: s.time, text: s.text.slice(0, 120) })) } : {}) };
}
/** One dated reminder for an accepted plan: it rings at the plan's times on that day only, and replaces the one from an older plan. */
export function withPlanReminder(list: Reminder[], slots: Slot[], day: string, text: string, max = 8): Reminder[] {
  const times = [...new Set(slots.filter(s => !s.done).map(s => s.time))].slice(0, max); const rest = list.filter(r => r.id !== PLAN_REMINDER);
  return times.length ? [...rest, { id: PLAN_REMINDER, kind: 'own', text, times, date: day, on: true }] : rest;
}
/** "Do it for me" makes tomorrow's plan by itself only in the evening, only once, and never over a plan that is already there. */
export const shouldAuto = (mode: Mode | undefined, hasTomorrow: boolean, hour: number): boolean => mode === 'auto' && !hasTomorrow && hour >= 18;
export const keepChat = (lines: Line[], max = 40): Line[] => lines.slice(-max);
