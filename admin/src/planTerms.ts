/* What staff typed in the table of lengths, turned into what the server gets (plan_terms.py). No price typed = that length isn't sold. Nothing is made up or rounded. */
import { toPaise } from './brandBooks.ts';
export type Len = { length: 'month' | 'quarter' | 'year'; name: string; id?: string; price: number | null; active: boolean; people: number };
export type LenPlan = { id: string; name: string; active: boolean; own: string; graceDays: number | null; lengths: Len[] };
export type Typed = Record<string, { price: string; active: boolean }>;
export const keyOf = (p: { id: string }, l: { length: string }) => `${p.id} ${l.length}`;
export const rupeesOf = (n: number | null) => (n == null ? '' : String(n / 100));
/** Only what differs from the server. wrong: the first thing to put right, in words. */
export function changes(plans: LenPlan[], typed: Typed): { items: { planId: string; length: string; price: number | null; active: boolean }[]; wrong: string } {
  const items: { planId: string; length: string; price: number | null; active: boolean }[] = []; let wrong = '';
  for (const p of plans) for (const l of p.lengths) {
    const t = typed[keyOf(p, l)]; if (!t) continue; const price = t.price.trim() ? toPaise(t.price) : null, say = (w: string) => { wrong ||= `${p.name}, ${l.name.toLowerCase()}: ${w}`; };
    if (t.price.trim() && (price === null || price < 100)) { say('type the price in rupees, 1 or more, for example 99'); continue; }
    if (t.active && price === null) { say('type a price first, then put it on sale'); continue; }
    if (price !== l.price || t.active !== l.active) items.push({ planId: p.id, length: l.length, price, active: t.active });
  }
  return { items, wrong };
}
