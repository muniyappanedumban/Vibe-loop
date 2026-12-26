// Tax held back on creators' payouts (switch payoutTax), and tax that was paid to the government (switch taxHanded): what finance types, and what the server gets. No rate is suggested anywhere: it comes from the CA.
// Server: backend/app/payout_tax.py. Pure, tested in test/payoutTaxModel.test.ts.
import { money, paiseOf } from './refundModel';

export type Rule = { bps: number | null; noPanBps: number | null; fromPaise: number; whole: boolean; section: string };
export type RuleForm = { rate: string; noPan: string; from: string; whole: boolean; section: string };
const typed = (bps?: number | null) => (bps === null || bps === undefined ? '' : String(bps / 100));
export const ruleForm = (r?: Partial<Rule>): RuleForm => ({ rate: typed(r?.bps), noPan: typed(r?.noPanBps), from: r?.fromPaise ? String(r.fromPaise / 100) : '', whole: !!r?.whole, section: r?.section ?? '' });
/** '' = not set (null). Something that isn't a rate up to 30 is a mistake (undefined), never "not set". */
const rate = (s: string): number | null | undefined => { const t = s.trim(); return !t ? null : /^\d{1,2}(\.\d{1,2})?$/.test(t) && Number(t) <= 30 ? Math.round(Number(t) * 100) : undefined; };
export const ruleOf = (f: RuleForm): Rule => ({ bps: rate(f.rate) ?? null, noPanBps: rate(f.noPan) ?? null, fromPaise: paiseOf(f.from) ?? 0, whole: f.whole, section: f.section.trim() });
/** What is wrong with the rule, or ''. */
export function ruleProblem(f: RuleForm, caReference: string): string {
  if (rate(f.rate) === undefined || rate(f.noPan) === undefined) return 'A rate is a number from 0 to 30, with at most two decimals.';
  if (paiseOf(f.from) === undefined) return 'Type the yearly amount in rupees, or leave it empty.';
  if (rate(f.rate) === null) return f.noPan.trim() || f.from.trim() || f.section.trim() || f.whole ? 'Without the first rate nothing is held back. Type it, or empty the other fields.' : '';
  return caReference.trim() ? '' : 'Write the CA’s reference: this rate comes from them.';
}
/** The rule in words, so that whoever types it sees what it does to a payout. */
export function ruleSays(f: RuleForm): string {
  const r = ruleOf(f); if (r.bps === null) return 'No rate: nothing is held back and every payout goes out in full.';
  const when = r.fromPaise ? `once a creator’s payouts of a financial year (April to March) are over ${money(r.fromPaise)}, ${r.whole ? 'then of all payouts of that year' : 'and only of what is above it'}` : 'of every payout';
  return `${r.bps / 100}% is held back ${when}. ${r.noPanBps === null ? 'A creator without a checked PAN has to add it before they can cash out.' : `Without a checked PAN it is ${r.noPanBps / 100}%.`}`;
}

export type Owed = { gst: number; tds: number; credit: number };
export type Handed = { kind: 'gst' | 'tds'; amount: string; credit: string; day: string; reference: string; reason: string };
/** What is wrong with an entry "paid to the government", or ''. The books must not say that more was paid than was owed. */
export function handedProblem(f: Handed, owed: Owed, today: string): string {
  const n = paiseOf(f.amount), c = f.kind === 'gst' ? paiseOf(f.credit) : null; if (!n) return n === null ? 'Type the tax in rupees.' : 'Type the tax in rupees, for example 1250 or 1250.50.';
  if (n > owed[f.kind]) return `The books owe ${money(Math.max(0, owed[f.kind]))}. Interest and late fees are not tax: leave them out here.`;
  if (c === undefined) return 'Type the input tax credit in rupees, or leave it empty.';
  if (c && c > Math.min(n, owed.credit)) return `The books have ${money(Math.max(0, owed.credit))} of input tax credit, and it can’t be more than the tax itself.`;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.day)) return 'Choose the day it was paid.';
  if (f.day > today) return 'The day can’t be in the future: write it down once it is paid.';
  if (!/^[0-9A-Za-z/\- ]{5,60}$/.test(f.reference.trim())) return 'Type the challan number, 5 to 60 letters and digits.';
  return f.reason.trim().length < 3 ? 'Say what it was for, for example: GSTR-3B of November.' : '';
}
export const handedBody = (f: Handed) => ({ kind: f.kind, amount: paiseOf(f.amount), credit: f.kind === 'gst' ? paiseOf(f.credit) ?? 0 : 0, day: f.day, reference: f.reference.trim(), reason: f.reason.trim() });
