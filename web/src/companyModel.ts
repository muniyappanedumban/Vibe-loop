/* LoopVib for Enterprise (features.enterprise, OFF): the words and small sums of the company panel. The server decides everything; this only shows it. */
export type Scope = { all: boolean; brandIds: string[]; branchIds: string[]; zones: string[] };
export type Me = { company: { id: string; name: string; type: string; status: string; settings: Record<string, unknown>; contract: Record<string, unknown> }; role: string; scope: Scope | null; can: string[];
  features: Record<string, boolean>; hush: boolean; glow: boolean; map?: { url: string; credit?: string } | null; sections: string[] };
/** Off unless the server says exactly true. */
export const companyOn = (f?: Record<string, unknown> | null) => f?.enterprise === true;
export const requestOn = (f?: Record<string, unknown> | null) => companyOn(f) && f?.entRequestForm === true;

export const SECTION: Record<string, string> = { dashboard: 'Company', brands: 'Brands', branches: 'Branches', map: 'Branch map', people: 'People', ads: 'Campaigns', budgets: 'Budgets', deals: 'Deals', payments: 'Payments', invoices: 'Bills', activity: 'Activity', rji: 'RAJI answers', settings: 'Settings', help: 'Help' };
export const PLACE: Record<string, string> = { brands: 'branches' };      // one page for both
/** Only sections this site has a page for, in the server's order. */
export const tabs = (s: string[]) => [...new Set(s.map(k => PLACE[k] ?? k))].filter(k => SECTION[k]);
export const ROLE: Record<string, string> = { owner: 'Owner', admin: 'Admin', billing_manager: 'Finance', marketing_manager: 'Brand manager', campaign_manager: 'Ads manager', read_only: 'Viewer', viewer: 'Viewer', member: 'Member' };
export const WORD: Record<string, string> = { draft: 'Draft', waiting: 'Waiting for approval', sent: 'Sent for review', stopped: 'Stopped', ready: 'Ready to pay', paying: 'Payment open', paid: 'Paid', refused: 'Refused', refunded: 'Refunded', failed: 'Not paid', on: 'Running', ended: 'Ended', 'used up': 'Used up', approved: 'Approved', void: 'No longer valid', withdrawn: 'Taken back' };
export const KIND: Record<string, string> = { campaign: 'Campaign', budget: 'Budget change', payment: 'Payment', deal: 'Deal' };

/** Rupees typed by a person, to whole paise. null = empty; NaN = not an amount. No floating point sums. */
export function paise(t: string): number | null {
  const s = t.replace(/[₹,\s]/g, ''); if (!s) return null;
  const m = /^(\d{1,10})(?:\.(\d{1,2}))?$/.exec(s); return m ? Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : NaN;
}
export const asRupees = (p: number | null | undefined) => p == null ? '' : p % 100 ? (p / 100).toFixed(2) : String(p / 100);
/** Part by part, the whole paise: the first ones get the paisa that can't be shared (as the server does). */
export const equal = (total: number, n: number) => n < 1 ? [] : Array.from({ length: n }, (_, i) => Math.floor(total / n) + (i < total % n ? 1 : 0));
export const scopeWords = (s: Scope | null, brand: (id: string) => string) => {
  if (!s || s.all) return 'Whole company';
  const p = [...s.brandIds.map(brand), ...s.zones.map(z => `Zone ${z}`), ...(s.branchIds.length ? [`${s.branchIds.length} ${s.branchIds.length === 1 ? 'branch' : 'branches'}`] : [])]; return p.length ? p.join(', ') : 'Nothing yet';
};
/** How full a budget is, 0 to 100; null = no limit. */
export const full = (spent: number, limit: number | null) => limit == null ? null : limit <= 0 ? 100 : Math.min(100, Math.floor(spent * 100 / limit));
export const tone = (pct: number | null) => pct == null || pct < 80 ? 'ok' : pct < 100 ? 'warn' : 'bad';
/** A key for "send this once": kept while the same form is being sent again. */
export const once = () => `w-${Date.now().toString(36)}-${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`;
/** Dates as a person picks them: from the start of one India day to the end of another. */
export const dayStart = (d: string) => Date.parse(`${d}T00:00:00+05:30`);
export const dayEnd = (d: string) => Date.parse(`${d}T23:59:00+05:30`);
export const istToday = (add = 0, now = Date.now()) => new Date(now + 19_800_000 + add * 86_400_000).toISOString().slice(0, 10);
/** A payment page we may open: https, or this computer itself while testing. The whole host is compared, so 127.0.0.1.other.site is refused. */
export const payAddress = (url: string): boolean => { try { const u = new URL(url); return !u.username && !u.password && (u.protocol === 'https:' || (u.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(u.hostname))); } catch { return false; } };
