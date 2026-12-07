// R136 §6: the whole cost, before a campaign is sent (GET /business/campaigns/{id}/bill-preview, shapes vibeloop8). Amounts in paise.
export type Bill = { type: string; days: number; lines: { code: string; label: string; amount: number; unit: string | null }[]; taxPct: number; tax: number; totalMax: number; /** what is still missing in the ad wallet */ paymentNeeded: number; refundTerms: string | null; taxIncluded?: boolean;
  counts?: { clicks: number | null; downloads: number | null; verifiedInstalls: number | null; billedOn: 'clicks' | 'downloads' | 'verifiedInstalls' | null } };
const n = (x: any) => Number.isInteger(x) && x >= 0;
export const isBill = (b: any): b is Bill => !!b && typeof b.type === 'string' && Array.isArray(b.lines) && b.lines.every((l: any) => typeof l?.label === 'string' && n(l.amount)) && n(b.tax) && n(b.totalMax) && n(b.paymentNeeded);
export const rupees = (p: number) => '₹' + (p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 });
export const lineWords = (l: Bill['lines'][number]) => `${l.label}: ${rupees(l.amount)}`;   // the label already says per what
const KIND: Record<string, string> = { fixed: 'Fixed price', cpm: 'Paid by people shown', cpc: 'Paid by click', cpv: 'Paid by view', cpl: 'Paid by lead', cpi: 'Paid by verified install', cpd: 'Paid by download' };
export const kindWords = (t: string) => KIND[t] ?? t;
export const taxWords = (b: Bill) => (b.tax > 0 ? (b.taxIncluded ? `Includes ${rupees(b.tax)} GST (${b.taxPct}%)` : `GST (${b.taxPct}%): up to ${rupees(b.tax)}`) : '');
const COUNTED = { clicks: 'clicks', downloads: 'downloads', verifiedInstalls: 'verified installs' } as const;
/** null: hidden, because too few people were reached. Never 0. */
const some = (n: number | null | undefined, what: string) => (typeof n === 'number' ? `${n} ${what}` : `${what} hidden`);
export const countWords = (c: NonNullable<Bill['counts']>) => ([c.clicks, c.downloads, c.verifiedInstalls].every(x => x == null) ? '' : `So far: ${some(c.clicks, 'clicks')}, ${some(c.downloads, 'downloads')}, ${some(c.verifiedInstalls, 'verified installs')}.`) + (c.billedOn ? ` You pay for ${COUNTED[c.billedOn]}.` : '');
