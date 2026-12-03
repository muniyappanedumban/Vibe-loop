// R136 §6: the whole cost, before a campaign is sent (GET /business/campaigns/{id}/bill-preview, shapes vibeloop8). Amounts in paise.
export type Bill = { type: string; targeting: string | null; days: number; lines: { code: string; label: string; amount: number; unit: string | null }[]; taxPct: number; tax: number; totalMax: number; paymentNeeded: boolean; refundTerms: string | null };
const n = (x: any) => Number.isInteger(x) && x >= 0;
export const isBill = (b: any): b is Bill => !!b && typeof b.type === 'string' && Array.isArray(b.lines) && b.lines.every((l: any) => typeof l?.label === 'string' && n(l.amount)) && n(b.tax) && n(b.totalMax) && typeof b.paymentNeeded === 'boolean';
export const rupees = (p: number) => '₹' + (p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 });
export const lineWords = (l: Bill['lines'][number]) => `${l.label}: ${rupees(l.amount)}${l.unit ? ` ${l.unit}` : ''}`;
