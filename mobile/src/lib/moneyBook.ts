// Money books (moneyBook, moneyTogether, bizBills; server: money_book.py, money_bills.py): the sums and checks the pages share. Whole paise everywhere.
import { toPaise } from '../shop/storeRules';

export type Person = { id: string; name: string; handle: string };
export type MoneyRow = { id: string; number: string; way: 'in' | 'out'; amount: number; category: string; day: string; paidBy: string; note: string; party: string; contact: string; photos: string[]; person: Person | null; department: string; state: 'ok' | 'waits' | 'due' | 'no' | 'void'; dueDay: string; late: boolean; repeat: string; by: string; mine: boolean; auto: boolean; why: string };
export type BookInfo = { id: string; kind: 'person' | 'family' | 'business'; name: string; role: 'owner' | 'manager' | 'adds' | 'sees'; categories: { in: string[]; out: string[] }; departments: string[]; storeId: string | null; apiCosts?: boolean };
export type Limit = { id: string; span: 'day' | 'week' | 'month'; by: 'all' | 'category' | 'person' | 'department'; of: string; amount: number; name?: string; used?: number };
export type Totals = { in: number; out: number; left: number; toPay: number; toGet: number; categories: { name: string; way: 'in' | 'out'; amount: number; count: number }[]; people: { id: string; name: string; way: 'in' | 'out'; amount: number }[]; departments: { name: string; way: 'in' | 'out'; amount: number }[] };
export type BookPage = { book: BookInfo; from: string; to: string; totals: Totals; rows: MoneyRow[]; more: boolean; open: MoneyRow[]; waiting: MoneyRow[]; limits: Limit[]; can: { add: boolean; decide: boolean; bills: boolean } };
export type Line = { what: string; code: string; qty: string; price: string; off: string; gst: string };
export type Bill = { id: string; kind: 'quote' | 'invoice' | 'receipt' | 'refund' | 'claim'; title: string; about: string; number: string; state: string; to: any; seller: any; lines: any[]; sums: any; total: number; paid: number; back: number; left: number; day: string; dueDay: string; late: boolean; note: string };

export const emptyLine = (): Line => ({ what: '', code: '', qty: '1', price: '', off: '', gst: '' });
/** How much of a limit is used, for the bar: never more than full. */
export const usedPct = (l: Limit): number => (l.amount > 0 ? Math.min(100, Math.floor(((l.used ?? 0) * 100) / l.amount)) : 0);
/** A number with at most `places` figures after the point, as a whole number of the smallest part; null when it isn't one. */
export function whole(t: string, places: number): number | null {
  const m = /^(\d{1,9})(?:\.(\d+))?$/.exec(t.trim().replace(/,/g, '')); if (!m || (m[2]?.length ?? 0) > places) return null;
  return Number(m[1]) * 10 ** places + Number((m[2] ?? '').padEnd(places, '0') || 0);
}
/** What the server takes for a row of a bill, or the first box that needs a look. */
export function lineBody(l: Line): { body: { what: string; code: string; qty: number; price: number; off: number; bps: number } } | { wrong: 'what' | 'code' | 'qty' | 'price' | 'off' | 'gst' } {
  const qty = whole(l.qty, 3), price = toPaise(l.price), off = l.off.trim() ? toPaise(l.off) : 0, bps = l.gst.trim() ? whole(l.gst, 2) : 0;
  if (!l.what.trim()) return { wrong: 'what' }; if (!/^\d{0,10}$/.test(l.code.trim())) return { wrong: 'code' }; if (!qty) return { wrong: 'qty' }; if (price == null) return { wrong: 'price' }; if (off == null) return { wrong: 'off' }; if (bps === null || bps > 10_000) return { wrong: 'gst' };
  return { body: { what: l.what.trim(), code: l.code.trim(), qty, price, off, bps } };
}
/** The same sum as the server: each row rounded once, halves upwards. */
export function billTotal(ls: { qty: number; price: number; off: number; bps: number }[]): { base: number; tax: number; total: number } {
  let base = 0, tax = 0; for (const l of ls) { const b = Math.floor((l.qty * l.price + 500) / 1000) - l.off; base += b; tax += Math.floor((b * l.bps + 5000) / 10_000); }
  return { base, tax, total: base + tax };
}
export const lineOf = (l: any): Line => ({ what: l.what, code: l.code ?? '', qty: String(l.qty / 1000), price: String(l.price / 100), off: l.off ? String(l.off / 100) : '', gst: l.bps ? String(l.bps / 100) : '' });
