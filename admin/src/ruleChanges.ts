/* Prices and rules by day: what staff typed next to each line, turned into the values the server gets (rule_changes.py). Only lines that differ are sent; nothing is rounded or made up. */
import { toPaise } from './brandBooks.ts';
export type Field = { key: string; label: string; unit: 'paise' | 'days' | 'percent' | 'yes'; value: number | boolean | null; people: number | null };
export type Val = number | boolean | null;
export const sayVal = (v: Val | undefined, unit: string): string => (v == null ? 'no price' : typeof v === 'boolean' ? (v ? 'yes' : 'no') : unit === 'paise' ? `₹${(v / 100).toLocaleString('en-IN')}` : unit === 'percent' ? `${v}%` : `${v} ${v === 1 ? 'day' : 'days'}`);
export const typedOf = (f: Field): string => (f.value == null ? '' : f.unit === 'yes' ? (f.value ? 'yes' : 'no') : f.unit === 'paise' ? String((f.value as number) / 100) : String(f.value));
export function valuesOf(fields: Field[], typed: Record<string, string>): { values: Record<string, Val>; wrong: string } {
  const values: Record<string, Val> = {}; let wrong = '';
  for (const f of fields) {
    const t = typed[f.key]; if (t === undefined || t.trim() === typedOf(f)) continue; const x = t.trim(); let v: Val;
    if (f.unit === 'yes') v = x === 'yes';
    else if (f.unit === 'paise') { v = x ? toPaise(x) : 0; if (v === null) { wrong ||= `${f.label}: type rupees, for example 99`; continue; } if (!x && f.value === 0) continue; }
    else { v = x ? Number(x) : NaN; if (!Number.isFinite(v) || v < 0 || (f.unit === 'days' && !Number.isInteger(v)) || v > (f.unit === 'days' ? 90 : 50)) { wrong ||= `${f.label}: type a number from 0 to ${f.unit === 'days' ? 90 : 50}`; continue; } }
    if (v !== f.value) values[f.key] = v;
  }
  return { values, wrong };
}
