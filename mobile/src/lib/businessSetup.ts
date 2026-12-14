// LoopVib Business step 1: "Open a business account" in five small steps. The pure part (what each step needs, the closed days a
// person types, the body sent to PUT /org/page), so node can test it. Nothing here talks to the server.
import { readDay, type Day } from './openingHours';

export type Buttons = { message: boolean; call: boolean; directions: boolean };
export type Setup = { name: string; email: string; category: string; handle: string; about: string; days: string[]; closed: string; buttons: Buttons; showPhone: boolean; showAddress: boolean };
export const STEPS = ['name', 'page', 'hours', 'buttons', 'check'] as const;
export type Step = typeof STEPS[number];
export const empty = (): Setup => ({ name: '', email: '', category: 'other', handle: '', about: '', days: Array(7).fill(''), closed: '', buttons: { message: true, call: false, directions: false }, showPhone: false, showAddress: false });

const DATE = /^\d{4}-\d{2}-\d{2}$/;
/** "2026-12-25, 2027-01-26" → the days, in order, once each; null when one of them is not a date. */
export function closedDays(text: string): string[] | null {
  const parts = text.split(/[\s,;]+/).filter(Boolean);
  if (parts.some(d => !DATE.test(d) || Number.isNaN(Date.parse(d + 'T00:00:00Z')) || new Date(d + 'T00:00:00Z').toISOString().slice(0, 10) !== d)) return null;
  return [...new Set(parts)].sort();
}
export const hoursOf = (days: string[]): (Day | undefined)[] => days.map(readDay);

/** What is still wrong on a step, as a key the screen turns into words; null = may go on. hasBusiness: step one then asks nothing. */
export function problem(step: Step, f: Setup, hasBusiness: boolean): string | null {
  if (step === 'name' && !hasBusiness) { if (f.name.trim().length < 2) return 'name'; if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email.trim())) return 'email'; }
  if (step === 'page') { if (!/^[a-z0-9._]{3,20}$/.test(f.handle)) return 'handle'; }
  if (step === 'hours') { if (hoursOf(f.days).some(x => x === undefined)) return 'hours'; if (closedDays(f.closed) === null) return 'closed'; }
  return null;
}
export const firstProblem = (f: Setup, hasBusiness: boolean): { step: Step; why: string } | null => { for (const s of STEPS) { const w = problem(s, f, hasBusiness); if (w) return { step: s, why: w }; } return null; };

/** The body for PUT /org/page. Call and Directions are only asked for when the number or address is shown: the server hides them otherwise too. */
export function pageBody(f: Setup) {
  const hours = hoursOf(f.days) as Day[];
  return { live: true, handle: f.handle, about: f.about.trim(), hours: hours.some(Boolean) ? hours : null, showPhone: f.showPhone, showAddress: f.showAddress, category: f.category,
    buttons: { message: f.buttons.message, call: f.buttons.call && f.showPhone, directions: f.buttons.directions && f.showAddress }, closed: closedDays(f.closed) ?? [] };
}
