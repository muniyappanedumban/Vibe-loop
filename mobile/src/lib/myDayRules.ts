// My Day: the plain rules of the habit check, vibe meter, reminders, food notes and meal plan (test/myDayRules.test.ts). Nothing here leaves the phone.
/** The five questions of the habit check. An answer is 0 (not yet), 1 (a little) or 2 (yes). No score, no diagnosis. */
export const CHECKS = ['sleep', 'water', 'move', 'food', 'screen'] as const;
export type CheckId = typeof CHECKS[number];
export type Answers = Partial<Record<CheckId, 0 | 1 | 2>>;
/** What gets a tip: the things answered "not yet" first, then "a little". Two at most, so it never reads as a list of faults. */
export const tipsFor = (a: Answers): CheckId[] => [...CHECKS.filter(c => a[c] === 0), ...CHECKS.filter(c => a[c] === 1)].slice(0, 2);

/** Vibe taps: 1 (very low) to 5 (great). */
export const VIBES = [1, 2, 3, 4, 5] as const;
/** Low for many days: four low days of the last seven, or the last three tapped days all low. `week`: oldest first, null = no tap. */
export function lowForDays(week: (number | null)[]): boolean {
  const t = week.slice(-7).filter((x): x is number => x !== null);
  return t.filter(x => x <= 2).length >= 4 || (t.length >= 3 && t.slice(-3).every(x => x <= 2));
}

/** "8:30 pm", "8 pm", "20:30", "8.30pm" to "20:30"; anything unclear (a bare "8") is null, never a guess. */
export function parseTime(s: string): string | null {
  const m = /^\s*(\d{1,2})(?:[:.](\d{2}))?\s*([ap])?\.?\s*(?:m\.?)?\s*$/i.exec(s); if (!m) return null;
  let h = +m[1]; const min = +(m[2] ?? 0), ap = m[3]?.toLowerCase(); if (min > 59 || (!ap && m[2] === undefined)) return null;
  if (ap) { if (h < 1 || h > 12) return null; h = h % 12 + (ap === 'p' ? 12 : 0); }
  return h > 23 ? null : `${String(h).padStart(2, '0')}:${String(min).padStart(2, '0')}`;
}
export function timeLabel(t: string): string { const [h, m] = t.split(':').map(Number); return `${h % 12 || 12}${m ? ':' + String(m).padStart(2, '0') : ''} ${h < 12 ? 'AM' : 'PM'}`; }
/** Day first, the Indian way: "20/12/2026" or "20-12-26" to "2026-12-20"; a day that doesn't exist is null. */
export function parseDate(s: string): string | null {
  const m = /^\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\s*$/.exec(s); if (!m) return null;
  const d = +m[1], mo = +m[2], y = m[3].length === 2 ? 2000 + +m[3] : +m[3], x = new Date(y, mo - 1, d, 12);
  return x.getFullYear() === y && x.getMonth() === mo - 1 && x.getDate() === d ? `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}` : null;
}
export const dateLabel = (d: string) => d.split('-').reverse().join('/');

export type RemKind = 'water' | 'move' | 'medicine' | 'doctor' | 'own';
/** `date` only for something on one day (a doctor's visit); without it the reminder comes every day. */
export type Reminder = { id: string; kind: RemKind; text: string; times: string[]; date?: string; on: boolean };
export const REM_KINDS: RemKind[] = ['water', 'move', 'medicine', 'doctor', 'own'];
export const START_TIMES: Record<RemKind, string[]> = { water: ['09:00', '11:00', '13:00', '15:00', '17:00', '19:00'], move: ['11:00', '16:00'], medicine: [], doctor: [], own: [] };
/** An iPhone holds 64 waiting notices for the whole app; My Day takes 40 at most. */
export const MAX_TIMES = 40;
export const timesUsed = (l: Reminder[], now: number): number => planned(l, now, Infinity).length;
export type Planned = { id: string; kind: RemKind; hour: number; minute: number; date?: number };
/** What the phone should ring for. A past date is left out. */
export function planned(l: Reminder[], now: number, max: number = MAX_TIMES): Planned[] {
  const out: Planned[] = [];
  for (const r of l) if (r.on) for (const t of [...new Set(r.times)].sort()) {
    const [hour, minute] = t.split(':').map(Number); const id = `${r.id}.${t}`;
    if (!r.date) { out.push({ id, kind: r.kind, hour, minute }); continue; }
    const [y, m, d] = r.date.split('-').map(Number), date = new Date(y, m - 1, d, hour, minute).getTime();
    if (date > now) out.push({ id, kind: r.kind, hour, minute, date });
  }
  return out.slice(0, max);
}

export const MEALS = ['breakfast', 'lunch', 'snack', 'dinner'] as const;
export type MealId = typeof MEALS[number];
export type MealPlan = Partial<Record<MealId, string>>;
/** The meal of this hour, so one tap is enough. */
export const mealAt = (hour: number): MealId => hour < 11 ? 'breakfast' : hour < 16 ? 'lunch' : hour < 19 ? 'snack' : 'dinner';
export type Buy = { id: string; text: string; got: boolean };
/** Adding to the shopping list: "rice, dal" is two things, and nothing is listed twice while it is still to buy. */
export function addToBuy(l: Buy[], text: string, id: () => string): Buy[] {
  const have = new Set(l.filter(x => !x.got).map(x => x.text.toLowerCase())), out = [...l];
  for (const t of text.split(/[,\n]/).map(x => x.trim().slice(0, 60)).filter(Boolean)) if (!have.has(t.toLowerCase())) { have.add(t.toLowerCase()); out.push({ id: id(), text: t, got: false }); }
  return out.slice(-200);
}

/** What a person eats. A vegetarian also gets the Jain recipes; a Jain only those marked Jain. */
export const LIKES = ['veg', 'egg', 'nonveg', 'jain'] as const;
export type Like = typeof LIKES[number];
export const fits = (dish: Like, like: Like): boolean => like === 'nonveg' || dish === like || (dish === 'jain' && like !== 'jain') || (dish === 'veg' && like === 'egg');
/** The planned dish of this meal, until it is noted as eaten. */
export function plannedLeft(plan: MealPlan | undefined, meal: MealId, ate: { meal: MealId; text: string }[]): string | null {
  const p = plan?.[meal]; return p && !ate.some(a => a.meal === meal && a.text.trim().toLowerCase() === p.trim().toLowerCase()) ? p : null;
}
