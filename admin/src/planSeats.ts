/* What staff typed as steps for more people on a plan, turned into what the server gets (plan_seats.py). No step = no more places are sold. Nothing is made up or rounded. */
import { toPaise } from './brandBooks.ts';
export type Step = { from: number; to: number; price: number; sum: number; drops: boolean };
export type SeatPlan = { id: string; name: string; period: string; active: boolean; price: number | null; included: number; kind: 'graduated' | 'volume'; steps: Step[]; people: number };
export type Row = { to: string; price: string };
export type Draft = { kind: 'graduated' | 'volume'; rows: Row[] };
export const draftOf = (p: SeatPlan): Draft => ({ kind: p.kind, rows: p.steps.map(s => ({ to: String(s.to), price: String(s.price / 100) })) });
/** steps for the server, or the first thing to put right, in words. A row left empty is not a step. */
export function stepsOf(d: Draft, included: number, most: number): { steps: { to: number; price: number }[]; wrong: string } {
  const steps: { to: number; price: number }[] = []; let last = 0;
  for (const r of d.rows) {
    if (!r.to.trim() && !r.price.trim()) continue;
    const to = /^\d{1,4}$/.test(r.to.trim()) ? Number(r.to) : 0, price = toPaise(r.price), n = steps.length + 1;
    if (to <= last) return { steps: [], wrong: `Step ${n}: type a number of people above ${last}.` };
    if (to + included > most) return { steps: [], wrong: `Step ${n}: at most ${most} people can be on one plan.` };
    if (price === null || price < 100) return { steps: [], wrong: `Step ${n}: type the price for one person in rupees, 1 or more.` };
    steps.push({ to, price }); last = to;
  }
  return { steps, wrong: '' };
}
export const same = (p: SeatPlan, d: Draft, steps: { to: number; price: number }[]): boolean => (d.kind === p.kind || !steps.length) && steps.length === p.steps.length && steps.every((s, i) => s.to === p.steps[i].to && s.price === p.steps[i].price);
