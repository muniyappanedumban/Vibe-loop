// The credit line of a verified business (routes_ad_billing.py): ads run first, the invoice comes later. Pure, tested in test/creditLine.test.ts.
import { money, paiseOf } from './refundModel';

export const MOST_LINE = 2_000_000_000;      // paise, as the server
const paise = (typed: string) => (/^0+(\.0+)?$/.test(typed.trim()) ? 0 : paiseOf(typed));
/** '' = it can be saved. */
export function lineProblem(amount: string, days: string, reason: string): string {
  const n = paise(amount); if (n === null || n === undefined) return 'Type the credit line in rupees. 0 ends it.';
  if (n > MOST_LINE) return `At most ${money(MOST_LINE)}.`;
  if (!/^\d{1,2}$/.test(days.trim()) || Number(days) > 90) return 'Type how many days they have to pay an invoice, 0 to 90.';
  return reason.trim().length < 3 ? 'Write the reason. It stays in the history.' : '';
}
export const lineBody = (amount: string, days: string, reason: string) => ({ creditLimit: paise(amount), termsDays: Number(days), reason: reason.trim() });
