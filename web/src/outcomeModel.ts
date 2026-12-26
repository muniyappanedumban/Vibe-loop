// R135 §8: Ads outcome billing (pay per lead / install / download), against vibeloop8's contract. Pure rules, tested in
// test/outcomeModel.test.ts. OFF unless /app-config features.adsOutcomeBilling is exactly true; the server answers 404 while off.
type Features = Record<string, unknown> | null | undefined;
export const OUTCOME_FLAG = 'adsOutcomeBilling';
export const outcomeBillingOn = (f: Features) => f?.[OUTCOME_FLAG] === true;

export type BidType = 'cpm' | 'cpc' | 'cpv' | 'cpl' | 'cpi' | 'cpd' | 'cpa' | 'cpe' | 'day' | 'dur';
export const BASE_BIDS: BidType[] = ['cpm', 'cpc', 'cpv'];
export const OUTCOME_BIDS: BidType[] = ['cpl', 'cpi', 'cpd'];
/** #44 (features.adsMoreBids, OFF): per action, per engagement, a flat day, the whole run. */
export const MORE_BIDS: BidType[] = ['cpa', 'cpe', 'day', 'dur'];
export const moreBidsOn = (f: Features) => f?.adsMoreBids === true;
export const isMoreBid = (t: string) => MORE_BIDS.includes(t as BidType);
export const MORE_NOTE: Record<string, string> = { cpa: 'You pay once for each conversion your site or app reports and we accept.', cpe: "The most you pay for a person's first tap or view in a day.",
  day: 'You pay this once for each day the ad is shown.', dur: 'The price for the whole run, taken in equal daily parts on the days the ad is shown.' };
export const BID_LABEL: Record<BidType, string> = { cpm: 'Per 1,000 views (CPM)', cpc: 'Per click (CPC)', cpv: 'Per video view (CPV)',
  cpl: 'Per lead (CPL)', cpi: 'Per app install (CPI)', cpd: 'Per download (CPD)',
  cpa: 'Per action (CPA)', cpe: 'Per engagement (CPE)', day: 'Flat price per day', dur: 'Flat price for the whole run' };
/** How an ad is paid for, in words. A list row, the review page and the ad's own page all say the same. */
export const priceWords = (p: string) => p === 'free' ? 'Free ad' : p === 'fixed' ? 'Fixed budget' : BID_LABEL[p as BidType] ?? 'Paid ad';
/** Bid types to offer: outcome types only while the switch is on. A campaign already on an outcome type keeps it listed so it isn't silently changed. */
export function offeredBids(f: Features, current?: string | null): BidType[] {
  const out = [...BASE_BIDS, ...(outcomeBillingOn(f) ? OUTCOME_BIDS : []), ...(moreBidsOn(f) ? MORE_BIDS : [])];
  return current && (OUTCOME_BIDS.includes(current as BidType) || isMoreBid(current)) && !out.includes(current as BidType) ? [...out, current as BidType] : out;
}
/** vibeloop8 4a7f5e0d8: an outcome is billed only at the full bid; if the wallet can't cover it, it isn't billed at all. */
export const FULL_BID_NOTE = "Each outcome is billed at exactly this amount. If your wallet can't cover it, that outcome isn't billed.";
export const isOutcomeBid = (t: string) => OUTCOME_BIDS.includes(t as BidType);
/** Admin minimum (paise) for an outcome bid, only if a source exposes it: keys 'ads.bid_min.<type>' or '<type>'. Otherwise null (show no number). */
export function bidMinimum(type: BidType, ...sources: unknown[]): number | null {
  for (const s of sources) {
    if (!s || typeof s !== 'object') continue; const m = s as Record<string, unknown>;
    for (const k of [`ads.bid_min.${type}`, type]) { const v = m[k]; if (typeof v === 'number' && Number.isInteger(v) && v > 0) return v; }
  }
  return null;
}

export type OutcomeKind = 'lead' | 'install' | 'download' | 'action';
export type EventStatus = 'billed' | 'disputed' | 'refunded' | 'kept';
export type BillingEvent = { id: string; kind: OutcomeKind; ref: string; amount: number; status: EventStatus; at: number; dedupKey: string };
export const KIND_TEXT: Record<OutcomeKind, string> = { lead: 'Lead', install: 'App install', download: 'Download', action: 'Action' };
export const STATUS_PILL: Record<EventStatus, [string, 'ok' | 'warn' | 'muted' | 'bad']> = { billed: ['Billed', 'ok'], disputed: ['Disputed', 'warn'], refunded: ['Refunded', 'muted'], kept: ['Charge kept', 'bad'] };

/** Every row the server returns is shown; pages merge by id only (a newer copy of the same id replaces the old one). */
export function mergeEvents(have: BillingEvent[], page: BillingEvent[]): BillingEvent[] {
  const ids = new Map(page.map(r => [r.id, r]));
  const seen = new Set<string>(); const out: BillingEvent[] = [];
  for (const r of [...have.map(r => ids.get(r.id) ?? r), ...page]) if (!seen.has(r.id)) { seen.add(r.id); out.push(r); }
  return out;
}
/** Rows that share a dedupKey with an earlier row: every row after the first is a possible duplicate charge. */
export function possibleDuplicates(rows: BillingEvent[]): Set<string> {
  const first = new Set<string>(); const dup = new Set<string>();
  for (const r of rows) { if (!r.dedupKey) continue; if (first.has(r.dedupKey)) dup.add(r.id); else first.add(r.dedupKey); }
  return dup;
}
export const DUP_TEXT = 'Possible duplicate charge';
export const dupReason = (dedupKey: string) => `${DUP_TEXT} for ${dedupKey}`;
export type Totals = { count: number; billed: number; refunded: number };
/** Client sum over ALL rows (duplicates included): used only when the server sends no totals. */
export function eventTotals(rows: BillingEvent[]) {
  const t = { count: 0, billed: 0, refunded: 0, lead: 0, install: 0, download: 0, action: 0 };
  for (const r of rows) { t.count++; t[r.kind]++; if (r.status === 'refunded') t.refunded += r.amount; else t.billed += r.amount; }
  return t;
}
const isN = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
/** Server totals win: billing-events totals {billed, refunded, count}, then the report's outcomes.billed/refunded; the client sum fills the rest. */
export function shownTotals(rows: BillingEvent[], pageTotals?: unknown, outcomes?: { billed?: unknown; refunded?: unknown } | null): Totals & { fromServer: boolean } {
  const c = eventTotals(rows); const t = pageTotals && typeof pageTotals === 'object' ? pageTotals as Record<string, unknown> : null;
  if (t && isN(t.billed) && isN(t.refunded)) return { count: isN(t.count) ? t.count : c.count, billed: t.billed, refunded: t.refunded, fromServer: true };
  if (outcomes && isN(outcomes.billed) && isN(outcomes.refunded)) return { count: c.count, billed: outcomes.billed, refunded: outcomes.refunded, fromServer: true };
  return { count: c.count, billed: c.billed, refunded: c.refunded, fromServer: false };
}

export const DAY_MS = 86_400_000;
export const DEFAULT_DISPUTE_DAYS = 7;
export const disputeDays = (limits: unknown) => { const v = (limits as { outcomeDisputeDays?: unknown } | null)?.outcomeDisputeDays; return typeof v === 'number' && Number.isInteger(v) && v >= 0 ? v : DEFAULT_DISPUTE_DAYS; };
/** Dispute button: only for a billed row, within the window counted from the event time; a possible duplicate charge
 *  can be disputed even after the window. */
export const canDispute = (e: Pick<BillingEvent, 'status' | 'at'>, now: number, days = DEFAULT_DISPUTE_DAYS, duplicate = false) =>
  e.status === 'billed' && (duplicate || (now >= e.at && now - e.at <= days * DAY_MS));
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
