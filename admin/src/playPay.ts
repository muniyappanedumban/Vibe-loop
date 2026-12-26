/* The pure part of the Google Play card (pages/PlayPay.tsx). */
export type PlayPlan = { item: string; name: string; period: string; amount: number | null; on: boolean };
export type Products = Record<string, { product: string; base: string }>;
const ID = /^[a-z0-9][a-z0-9_.-]{0,139}$/;

export const periodName = (p: string): string => ({ month: 'monthly', year: 'yearly', week: 'weekly', quarter: 'every 3 months' } as Record<string, string>)[p] ?? (/^\d+d$/.test(p) ? `every ${parseInt(p, 10)} days` : p);
export const planName = (p: PlayPlan): string => `${p.name}, ${periodName(p.period)}${p.item.startsWith('rji:') ? ' (RAJI)' : ''}`;
/** What is wrong with what was typed, in words, or ''. Empty lines aren't sold through Google Play. */
export function wrong(v: Products): string {
  const seen = new Set<string>();
  for (const [, x] of Object.entries(v)) {
    const a = x.product.trim(), b = x.base.trim(); if (!a && !b) continue;
    if (!a || !b) return 'A plan needs both: the product and the base plan.';
    if (!ID.test(a) || !ID.test(b)) return 'Write them as in Play Console: small letters, numbers, dots and lines.';
    if (seen.has(`${a}/${b}`)) return 'Two plans can’t have the same product and base plan.'; seen.add(`${a}/${b}`);
  }
  return '';
}
/** What is sent: only the lines that are filled in. */
export const filled = (v: Products): Products => Object.fromEntries(Object.entries(v).map(([k, x]) => [k, { product: x.product.trim(), base: x.base.trim() }]).filter(([, x]) => (x as Products[string]).product && (x as Products[string]).base));
export const STATES: Record<string, string> = { active: 'Open', grace: 'Open, payment failed', cancelled: 'Open, stopped by the person', hold: 'On hold', paused: 'Paused', pending: 'Waiting for the bank', expired: 'Ended', replaced: 'Replaced by another' };
