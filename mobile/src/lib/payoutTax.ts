// Tax held back from a payout (server: payout_tax.py; switch payoutTax, OFF). The server works it out. The app shows it before the person signs, and nobody signs for an amount the server hasn't answered for. Pure, no phone needed.
type Say = (key: string, english: string) => string;
/** Paise. on false: no tax is held back from anybody. */
export type Held = { on: boolean; amount?: number; tax?: number; net?: number };
export const rs = (paise: number): string => `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
/** needs: the server said that tax is held back from payouts. rupees: what the person typed. */
export const isKnown = (needs: boolean | undefined, h: Held | null, rupees: number): boolean => !needs || (!!h && (!h.on || h.amount === Math.round(rupees * 100)));
/** What stands under the amount: held back, what arrives, and why. */
export function heldLines($t: Say, h: Held): { held: string; get: string; why: string } | null {
  if (!h.on) return null;
  const tax = h.tax ?? 0; return { held: rs(tax), get: rs(h.net ?? (h.amount ?? 0) - tax),
    why: tax > 0 ? $t('app.payoutTax.why', 'We pay this tax to the government in your name. It shows in your income tax account.') : $t('app.payoutTax.none', 'No tax is held back from this payout.') };
}
/** Beside a payout in the list: what is sent (rupees) and the tax, or nothing when none was held back. */
export const listed = ($t: Say, p: { amount: number; tax?: number; net?: number }): { sent: string; note: string } | null =>
  p.tax ? { sent: rs(Math.round((p.net ?? p.amount - p.tax) * 100)), note: $t('app.payoutTax.note', '{tax} tax (TDS) held back').replace('{tax}', rs(Math.round(p.tax * 100))) } : null;
