// R135 §8: Ads outcome billing (pay per lead / install / download), against vibeloop8's contract. Pure rules, tested in
// test/outcomeModel.test.ts. OFF unless /app-config features.adsOutcomeBilling is exactly true; the server answers 404 while off.
type Features = Record<string, unknown> | null | undefined;
export const OUTCOME_FLAG = 'adsOutcomeBilling';
export const outcomeBillingOn = (f: Features) => f?.[OUTCOME_FLAG] === true;

export type BidType = 'cpm' | 'cpc' | 'cpv' | 'cpl' | 'cpi' | 'cpd';
export const BASE_BIDS: BidType[] = ['cpm', 'cpc', 'cpv'];
export const OUTCOME_BIDS: BidType[] = ['cpl', 'cpi', 'cpd'];
export const BID_LABEL: Record<BidType, string> = { cpm: 'Per 1,000 views (CPM)', cpc: 'Per click (CPC)', cpv: 'Per video view (CPV)',
  cpl: 'Per lead (CPL)', cpi: 'Per app install (CPI)', cpd: 'Per download (CPD)' };
/** Bid types to offer: outcome types only while the switch is on. A campaign already on an outcome type keeps it listed so it isn't silently changed. */
export function offeredBids(f: Features, current?: string | null): BidType[] {
  const out = outcomeBillingOn(f) ? [...BASE_BIDS, ...OUTCOME_BIDS] : [...BASE_BIDS];
  return current && OUTCOME_BIDS.includes(current as BidType) && !out.includes(current as BidType) ? [...out, current as BidType] : out;
}
export const isOutcomeBid = (t: string) => OUTCOME_BIDS.includes(t as BidType);
/** Admin minimum (paise) for an outcome bid, only if a source exposes it: keys 'ads.bid_min.<type>' or '<type>'. Otherwise null (show no number). */
export function bidMinimum(type: BidType, ...sources: unknown[]): number | null {
  for (const s of sources) {
    if (!s || typeof s !== 'object') continue; const m = s as Record<string, unknown>;
    for (const k of [`ads.bid_min.${type}`, type]) { const v = m[k]; if (typeof v === 'number' && Number.isInteger(v) && v > 0) return v; }
  }
  return null;
}

export type OutcomeKind = 'lead' | 'install' | 'download';
export type EventStatus = 'billed' | 'disputed' | 'refunded' | 'kept';
export type BillingEvent = { id: string; kind: OutcomeKind; ref: string; amount: number; status: EventStatus; at: number; dedupKey: string };
export const KIND_TEXT: Record<OutcomeKind, string> = { lead: 'Lead', install: 'App install', download: 'Download' };
export const STATUS_PILL: Record<EventStatus, [string, 'ok' | 'warn' | 'muted' | 'bad']> = { billed: ['Billed', 'ok'], disputed: ['Disputed', 'warn'], refunded: ['Refunded', 'muted'], kept: ['Charge kept', 'bad'] };

/** Never show or sum one outcome twice: first row per dedupKey wins (a row with the same id later replaces it, e.g. after a reload). */
export function dedupEvents(rows: BillingEvent[]): BillingEvent[] {
  const byKey = new Map<string, BillingEvent>();
  for (const r of rows) { const k = r.dedupKey || `id:${r.id}`; const prev = byKey.get(k); if (!prev || prev.id === r.id) byKey.set(k, r); }
  return [...byKey.values()];
}
/** Adds the next page and replaces updated rows (same id), still deduplicated. */
export const mergeEvents = (have: BillingEvent[], page: BillingEvent[]) => {
  const ids = new Map(page.map(r => [r.id, r]));
  return dedupEvents([...have.map(r => ids.get(r.id) ?? r), ...page.filter(r => !have.some(h => h.id === r.id))]);
};
/** Billed money and refunds from the (deduplicated) rows. */
export function eventTotals(rows: BillingEvent[]) {
  const t = { count: 0, billed: 0, refunded: 0, lead: 0, install: 0, download: 0 };
  for (const r of dedupEvents(rows)) {
    t.count++; t[r.kind]++;
    if (r.status === 'refunded') t.refunded += r.amount; else t.billed += r.amount;
  }
  return t;
}

export const DAY_MS = 86_400_000;
export const DEFAULT_DISPUTE_DAYS = 7;
export const disputeDays = (limits: unknown) => { const v = (limits as { outcomeDisputeDays?: unknown } | null)?.outcomeDisputeDays; return typeof v === 'number' && Number.isInteger(v) && v >= 0 ? v : DEFAULT_DISPUTE_DAYS; };
/** Dispute button: only for a billed row, and only within the window counted from the event time. */
export const canDispute = (e: Pick<BillingEvent, 'status' | 'at'>, now: number, days = DEFAULT_DISPUTE_DAYS) => e.status === 'billed' && now >= e.at && now - e.at <= days * DAY_MS;
/** Server rule: reason 10..300 characters (trimmed). Returns the problem, or null. */
export function reasonProblem(reason: string): string | null {
  const n = reason.trim().length;
  if (n < 10) return 'Please say why in at least 10 characters.';
  if (n > 300) return 'Please keep it to 300 characters.';
  return null;
}

export type Outcomes = { leads: number; installs: number; downloads: number; billed: number; refunded: number };
/** The report's outcomes block, only when the server sent a usable one. */
export function outcomesOf(report: unknown): Outcomes | null {
  const o = (report as { outcomes?: unknown } | null)?.outcomes;
  if (!o || typeof o !== 'object') return null;
  const x = o as Record<string, unknown>; const n = (k: string) => typeof x[k] === 'number' ? x[k] as number : 0;
  return { leads: n('leads'), installs: n('installs'), downloads: n('downloads'), billed: n('billed'), refunded: n('refunded') };
}
