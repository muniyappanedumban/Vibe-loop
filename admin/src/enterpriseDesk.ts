// LoopVib for Enterprise, staff desk (owner approved 13 Dec; server: backend/app/enterprise_admin.py, switch `enterprise`, OFF by default).
// Pure helpers for pages/Enterprise.tsx: names, money in whole paise, and what may be done to a company in each state.
export type EntRequest = { id: string; companyName: string; type: string; brands: number; branches: number; gstin: string; email: string; need: string; status: 'new' | 'more' | 'approved' | 'rejected'; note: string; companyId: string | null; at: number; handle: string | null; business?: string | null };
export type EntLimits = { brands: number; branches: number; people: number; monthlySpend: number; approvalAbove: number };
export type EntCompany = { id: string; name: string; businessStatus: string | null; type: string; status: 'on' | 'frozen' | 'closed'; features: Record<string, boolean>; limits: EntLimits; settings: Record<string, unknown>; contract: { startAt?: number | null; endAt?: number | null; po?: string }; supportUser: string | null; branches: number; at: number };
export type EntTemplate = { features: string[]; radiusM: number; limits: EntLimits };

export const TYPES: [string, string][] = [['food', 'Food'], ['retail', 'Retail'], ['travel', 'Travel'], ['other', 'Other']];
export const FEATURE_NAMES: Record<string, string> = { panel: 'Company panel', hush: 'Hush for the company', glow: 'Glow pages', campaigns: 'Campaigns for many branches', budgets: 'Budgets and limits', payments: 'One payment for all brands (test mode)',
  deals: 'Deals', branchMap: 'Branch map', rji: 'RJI AI answers', bulkSetup: 'Bulk branch setup' };
export const featureName = (k: string) => FEATURE_NAMES[k] ?? k;
export const LIMIT_NAMES: [keyof EntLimits, string, boolean][] = [['brands', 'Brands', false], ['branches', 'Branches', false], ['people', 'People', false], ['monthlySpend', 'Spend each month (₹)', true], ['approvalAbove', 'Second person approves above (₹)', true]];

export const rupees = (paise: number) => `₹${(Math.round(paise) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
/** What staff typed in rupees, as whole paise; null when it is not a plain amount. */
export function toPaise(s: string): number | null { const t = s.trim().replace(/,/g, ''); if (!/^\d{1,11}(\.\d{1,2})?$/.test(t)) return null; return Math.round(Number(t) * 100); }

/** Only what changed goes to the server (it merges the keys sent). Null: nothing changed. An error string: something typed is not a number. */
export function limitsPatch(now: EntLimits, typed: Record<string, string>): Partial<EntLimits> | string | null {
  const out: Partial<EntLimits> = {};
  for (const [k, label, money] of LIMIT_NAMES) {
    const raw = typed[k]; if (raw === undefined || raw.trim() === '') continue;
    const v = money ? toPaise(raw) : (/^\d{1,7}$/.test(raw.trim()) ? Number(raw.trim()) : null);
    if (v === null || (!money && v < 1)) return `${label}: write a ${money ? 'rupee amount' : 'whole number of 1 or more'}`;
    if (v !== now[k]) out[k] = v;
  }
  return Object.keys(out).length ? out : null;
}

/** Freeze comes before close; a closed company cannot be changed again. */
export function stateActions(status: EntCompany['status']): ['freeze' | 'resume' | 'close', string][] {
  return status === 'on' ? [['freeze', 'Freeze']] : status === 'frozen' ? [['resume', 'Resume'], ['close', 'Close for good']] : [];
}
export const statusWords = (s: EntCompany['status']) => ({ on: 'Open', frozen: 'Frozen', closed: 'Closed' }[s] ?? s);
export const reasonOk = (r: string | null | undefined) => (r ?? '').trim().length >= 3;

/** A request from someone who already has a business: the panel keeps that business's own checked name, not the name typed in the request. The other name, when they differ. */
export function keptName(r: { companyName: string; business?: string | null }): string | null {
  const b = (r.business ?? '').trim(); return b && b.toLowerCase() !== r.companyName.trim().toLowerCase() ? b : null;
}
