// The Ads Manager's pages that only the website had, in the app (features.adsSamePages, OFF): which show, and the rules of the tests and packages. The same as the website's portalModel and measureModel. Pure (test/adSame.test.ts).
type F = Record<string, unknown> | null | undefined;
/** page, the switch of its own, and whether that one is open unless it is closed (as on the website). */
export const SAME: readonly { page: string; path: string; own?: string; released?: boolean }[] = [
  { page: 'audiences', path: '/audiences', own: 'adworks.audiences', released: true }, { page: 'packages', path: '/campaigns/new' }, { page: 'ab-tests', path: '/ab-tests', own: 'adworks.abTests' },
  { page: 'installs', path: '/installs', own: 'adworks.installs', released: true }, { page: 'measure', path: '/measure', own: 'adworks.measure' }, { page: 'website-check', path: '/website-check', own: 'siteCheck' },
  { page: 'policy', path: '/policy', own: 'adworks.appeals' }, { page: 'archived', path: '/campaigns' }];
export const samePages = (f: F, may: (path: string) => boolean): string[] => f?.adsSamePages !== true ? [] : SAME.filter(p => (!p.own || (p.released ? f[p.own] !== false : f[p.own] === true)) && may(p.path)).map(p => p.page);

export type Arm = { campaignId: string; reach: number | null; conversions: number | null; rate: number };
export type Test = { id: string; name: string; status: string; arms: Arm[]; leader: string | null; confidence: number | null; significant: boolean };
const FEW = 50; export const few = (a: Arm) => a.reach == null || a.reach < FEW;
export const result = (t: Test): { say: 'early' | 'none' | 'leader'; id?: string; sure?: number } => t.arms.some(few) ? { say: 'early' } : t.significant && t.leader ? { say: 'leader', id: t.leader, sure: Math.floor((t.confidence ?? 0) * 100) } : { say: 'none' };
export const canStart = (name: string, ids: string[]) => name.trim().length >= 2 && ids.length >= 2 && ids.length <= 4;
export const testable = (status: string) => ['approved', 'active', 'paused'].includes(status);
export const toFix = <X extends { status: string }>(xs: X[]) => xs.filter(x => x.status === 'rejected' || x.status === 'changes');

export type Pack = { id: string; name: string; price: number; days: number; placements?: string[] };
export type Site = { host: string; token: string; tag: string; file: string; proved: boolean; at: number | null; report: { key: string; name: string; state: 'good' | 'fix' | 'unknown'; say: string }[] | null };
/** Whom a saved audience is for, in short: what is set, not the raw data. */
export function audienceWords(t: Record<string, any>): string[] {
  const list = (k: string) => Array.isArray(t[k]) ? t[k].filter((x: unknown) => typeof x === 'string' && x).join(', ') : ''; const out = [list('interests'), list('cities'), list('langs').toUpperCase()].filter(Boolean);
  const a = t.age; if (Array.isArray(a) && a.length === 2) out.push(`${a[0]} to ${a[1]}`); else if (a && typeof a.min === 'number' && typeof a.max === 'number') out.push(`${a.min} to ${a.max}`);
  if (t.adultsOnly) out.push('18+'); return out;
}
/** The line for an own website, the website's siteCode word for word. A wrong ID gives nothing. */
export function siteCode(apiUrl: string, pixelId: string): string {
  if (!/^px_[\w-]{4,40}$/.test(pixelId)) return '';
  return `<script>
(function () {
  var c = new URLSearchParams(location.search).get('vlclid');
  try { if (c) sessionStorage.setItem('vlclid', c); else c = sessionStorage.getItem('vlclid'); } catch (e) {}
  window.vibeloopEvent = function (event, id, paise) {
    if (id == null || !String(id).trim()) return;
    var i = new Image(); i.referrerPolicy = 'no-referrer';
    i.src = ${JSON.stringify(apiUrl.replace(/\/$/, '') + '/measure/px.gif?p=' + pixelId)} + '&e=' + encodeURIComponent(event) +
      '&eid=' + encodeURIComponent(id) + '&v=' + Math.round(Number(paise) || 0) + (c ? '&vlclid=' + encodeURIComponent(c) : '');
  };
})();
</script>`;
}
