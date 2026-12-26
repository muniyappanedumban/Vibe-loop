// "Simpler Ads Manager" (features['adworks.simple'], OFF): a short first form, a menu of five parts, a live picture of the ad beside the
// form, and lists instead of typed IDs. Pure helpers, tested in test/simpleModel.test.ts.
import type { Day } from './dashboard.ts';
export const simpleOn = (f: Record<string, unknown> | null | undefined) => f?.['adworks.simple'] === true;

const PARTS: readonly (readonly [string, readonly string[]])[] = [
  ['Home', ['/', '/week', '/notifications']], ['Ads', ['/campaigns', '/create', '/ad-pictures', '/library', '/audiences', '/planner', '/ab-tests', '/compose']], ['Customers', ['/leads', '/forms']],
  ['Results', ['/analytics', '/website-check', '/ai', '/measure', '/installs']], ['Money', ['/billing', '/invoices', '/plan']]];
type Item = readonly [string, string];
/** Five parts and one last fold with everything else, so no page is lost. */
export function fiveParts(items: readonly Item[]): [string, Item[]][] {
  const named = new Set(PARTS.flatMap(([, ps]) => ps));
  return [...PARTS.map(([n, ps]): [string, Item[]] => [n, ps.flatMap(p => items.filter(x => x[0] === p))]), ['Help and settings', items.filter(x => !named.has(x[0]))] as [string, Item[]]].filter(([, xs]) => xs.length);
}

/** What the first form still needs. The rest (legal name, address, GSTIN or PAN) is asked before the first payment. */
export function firstFormProblem(f: { businessName: string; email: string; phone: string }, town: string, phone: string | null): string | null {
  if (f.businessName.trim().length < 2) return 'Give the name of your business.';
  if (!f.phone.trim() || phone === null) return 'Give a 10-digit Indian mobile number.';
  if (town.trim().length < 2) return 'Give your town.';
  return f.email.trim() ? null : 'Give your e-mail.';
}

/** The days from one date to another, both included. An empty side is open; dates the wrong way round are turned. */
export function between(days: readonly Day[], from: string, to: string): Day[] {
  const [a, b] = from && to && from > to ? [to, from] : [from, to]; return days.filter(d => (!a || d.day >= a) && (!b || d.day <= b));
}
/** Paise for one click and for 1,000 views; null while there is nothing to divide by (never 0). */
export const costs = (t: { impressions: number; clicks: number; spend: number }) => ({ click: t.clicks ? Math.round(t.spend / t.clicks) : null, thousand: t.impressions ? Math.round(t.spend * 1000 / t.impressions) : null });

export type Pick = { id: string; name: string; picture?: string | null; note?: string };
/** Tap to choose, tap again to take away; one place means the new one replaces the old one. */
export const pickOne = (now: readonly string[], id: string, most: number): string[] => now.includes(id) ? now.filter(x => x !== id) : most === 1 ? [id] : now.length < most ? [...now, id] : [...now];
export const found = (list: readonly Pick[], q: string) => { const w = q.trim().toLowerCase(); return w ? list.filter(x => x.name.toLowerCase().includes(w)) : [...list]; };

export type Rules = { guardPct?: number | null; stopCpc?: number | null; pincodes?: string[]; districts?: string[]; salaryWeek?: boolean; festivalBoost?: boolean; webSlots?: string[]; weather?: string | null; pack?: string | null; matchMode?: string | null; holdoutPct?: number | null; repeatOnly?: boolean; keywords?: string[]; negatives?: string[]; rivals?: string[] };
export type RulesForm = { guardPct: string; stopCpc: string; pincodes: string; districts: string; salaryWeek: boolean; festivalBoost: boolean; webSlots: string[]; weather: string; pack: string; matchMode: string; holdoutPct: string; repeatOnly: boolean; keywords: string; negatives: string; rivals: string[] };
/** The switches of this card, each its own. */
export const RULE_SWITCHES = ['budgetGuard', 'pincodeAds', 'districtAds', 'salaryWeek', 'festivalBooster', 'weatherAds', 'regionalAdPacks', 'matchMode', 'rivalBlock', 'mkAttribution', 'mkRetention', 'adKeywords'] as const;
/** The places on LoopVib's own website, in reading order; staff open each one. */
export const WEB_PLACES: readonly (readonly [string, string])[] = [['web_landing', 'Home page'], ['web_watch', 'Videos'], ['web_trending', 'Trending'], ['web_categories', 'Topics'], ['web_communities', 'Communities']];
export const webPlaces = (open: Record<string, boolean> | null | undefined) => WEB_PLACES.filter(([k]) => open?.[k]);
export const toForm = (r: Rules): RulesForm => ({ guardPct: r.guardPct ? String(r.guardPct) : '', stopCpc: r.stopCpc ? String(r.stopCpc / 100) : '', pincodes: (r.pincodes ?? []).join(', '), districts: (r.districts ?? []).join(', '), salaryWeek: !!r.salaryWeek, festivalBoost: !!r.festivalBoost, webSlots: r.webSlots ?? [], weather: r.weather ?? '', pack: r.pack ?? '', matchMode: r.matchMode ?? '',
  holdoutPct: r.holdoutPct ? String(r.holdoutPct) : '', repeatOnly: !!r.repeatOnly, keywords: (r.keywords ?? []).join(', '), negatives: (r.negatives ?? []).join(', '), rivals: r.rivals ?? [] });
const words = (s: string) => [...new Set(s.split(/[,\n]+/).map(x => x.trim()).filter(Boolean))];
export function rulesProblem(f: RulesForm): string | null {
  const g = Number(f.guardPct), c = Number(f.stopCpc);
  if (f.guardPct && !(Number.isInteger(g) && g >= 5 && g <= 100)) return 'The part for one day is from 5 to 100 percent.';
  if (f.stopCpc && !(c >= 1 && c <= 10000)) return 'The most for one click is from ₹1 to ₹10,000.';
  if (words(f.keywords).length > 50 || words(f.negatives).length > 50) return 'At most 50 words in each list.';
  if (f.rivals.length > 20) return 'At most 20 businesses.';
  return words(f.pincodes).some(p => !/^\d{6}$/.test(p)) ? 'A PIN code has 6 digits.' : null;
}
/** The whole saved answer again with these fields changed: the server replaces everything, so what this card does not show has to go along. */
export function rulesBody(saved: Record<string, unknown>, f: RulesForm): Record<string, unknown> {
  const { on: _o, webOpen: _w, webFits: _f, resting: _r, ...rest } = saved;
  return { ...rest, guardPct: f.guardPct ? Number(f.guardPct) : null, stopCpc: f.stopCpc ? Math.round(Number(f.stopCpc) * 100) : null, pincodes: words(f.pincodes), districts: words(f.districts), salaryWeek: f.salaryWeek, festivalBoost: f.festivalBoost, webSlots: f.webSlots,
    weather: f.weather || null, pack: f.pack || null, matchMode: f.matchMode || null, holdoutPct: f.holdoutPct ? Number(f.holdoutPct) : null, repeatOnly: f.repeatOnly, keywords: words(f.keywords), negatives: words(f.negatives), rivals: f.rivals };
}
