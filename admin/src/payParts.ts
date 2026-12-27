/* The numbers of "pay in parts" as staff type them, turned into what the server gets (pay_parts.py RuleIn). Nothing is filled in. */
import { toPaise } from './brandBooks.ts';
export type Rule = { least: number; count: number; first: number; days: number; wait: number };
export const FIELDS: { key: keyof Rule; label: string; lo: number; hi: number }[] = [{ key: 'least', label: 'From this price, ₹', lo: 300, hi: 100_000_000 }, { key: 'count', label: 'Number of parts', lo: 2, hi: 6 }, { key: 'first', label: 'First part, %', lo: 10, hi: 90 }, { key: 'days', label: 'Days between parts', lo: 7, hi: 60 }, { key: 'wait', label: 'Days to wait when late', lo: 1, hi: 30 }];
export const typedRule = (r: Rule | null): Record<string, string> => (r ? Object.fromEntries(FIELDS.map(f => [f.key, String(f.key === 'least' ? r.least / 100 : r[f.key])])) : {});
export function partsBody(t: Record<string, string>): { body: Rule | null; wrong: string } {
  const out = {} as Rule;
  for (const f of FIELDS) {
    const x = (t[f.key] ?? '').trim(); if (!x) return { body: null, wrong: '' };
    const n = f.key === 'least' ? toPaise(x) : /^\d+$/.test(x) ? Number(x) : null;
    if (n === null || n < f.lo || n > f.hi) return { body: null, wrong: `${f.label}: ${f.key === 'least' ? '3 or more, for example 999' : `a whole number from ${f.lo} to ${f.hi}`}` };
    out[f.key] = n;
  }
  return { body: out, wrong: '' };
}
