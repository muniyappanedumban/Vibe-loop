// The books of our brands: the words and checks of the page. No imports (test/brandBooks.test.ts). The server keeps paise.
export type Draft = { day: string; way: 'in' | 'out'; category: string; amount: string; note: string; party: string; module: string; between: string; due: boolean; ref: string };
export const emptyDraft = (day: string): Draft => ({ day, way: 'in', category: '', amount: '', note: '', party: '', module: '', between: '', due: false, ref: '' });
/** "1,20,000.50" in rupees → paise; anything else is nothing, never a guess. */
export const toPaise = (s: string): number | null => { const x = s.replace(/[₹,\s]/g, ''); return /^\d{1,10}(\.\d{1,2})?$/.test(x) && Number(x) > 0 ? Math.round(Number(x) * 100) : null; };
/** What the server takes, or what is missing in words. */
export function bodyOf(d: Draft, today: string): { row: object } | { wrong: string } {
  const amount = toPaise(d.amount); if (!/^\d{4}-\d\d-\d\d$/.test(d.day)) return { wrong: 'Choose the day.' }; if (!d.category) return { wrong: 'Choose a category.' }; if (!amount) return { wrong: 'Type the amount like 250 or 250.50.' }; if (d.day > today && !d.due) return { wrong: 'A day in the future is for something still open.' };
  return { row: { ...d, amount } };
}
/** One of our brands sold to another, but the two books say different amounts. */
export const unequal = (xs: { seller: string; buyer: string; sold: number; bought: number; same: boolean }[]): string[] => xs.filter(x => !x.same).map(x => `${x.seller} wrote ${x.sold / 100} from ${x.buyer}, ${x.buyer} wrote ${x.bought / 100} to ${x.seller}.`);
