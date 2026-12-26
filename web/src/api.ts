/** Adworks web — API client. Uses the shared LoopVib identity (/auth/login, /auth/mfa/verify): no second credential system.
 *  The token lives in sessionStorage only (closing the tab signs out), never localStorage. The server authorises every call;
 *  nothing here decides prices, entitlements or whether a payment succeeded. */
import { whyNoFile } from './fileSay';
import { ask as askOwn } from './ask';
import { mayOffer, offerSwitch } from './rajiSwitch';
import { after401, makeRefresher, sendFresh, type RefreshDeps } from './tokenRefresh';
import type { SavedVersion } from './creativeModel';
import type { FreeOf, Say, Words } from './freeAdsModel';
export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://localhost:8787';
export const WEB_APP_URL: string = (import.meta.env.VITE_WEB_APP_URL as string | undefined) || '/app/';
const KEY = 'vibeloop.adworks.token';

export class ApiError extends Error {
  status: number; detail?: unknown;      // detail: the server's own answer, for a price question (402)
  constructor(message: string, status: number, detail?: unknown) { super(message); this.status = status; this.detail = detail; }
}

export const getToken = () => { try { return sessionStorage.getItem(KEY); } catch { return null; } };
const RT = KEY + '.refresh';      // the refresh token: same rule, sessionStorage only
export const getRefresh = () => { try { return sessionStorage.getItem(RT); } catch { return null; } };
/** Sign in as `t` (with its refresh token when the server gave one), or sign out with null (both are dropped). */
export function setToken(t: string | null, refresh?: string | null) { keep(t, refresh); dispatchEvent(new Event('vl-auth')); }
/** Stores the pair without saying that somebody signed in or out: the pages start again on 'vl-auth', and a renewed token must not empty a half-filled form. */
function keep(t: string | null, refresh?: string | null) {
  try {
    if (t) sessionStorage.setItem(KEY, t); else sessionStorage.removeItem(KEY);
    if (t && refresh) sessionStorage.setItem(RT, refresh); else if (!t || refresh === null) sessionStorage.removeItem(RT);
  } catch { /* storage blocked */ }
}

/** Security O1: an expired access token is swapped once for a new pair (POST /auth/refresh) and the call is sent again.
 *  Concurrent 401s share that one refresh; a refused refresh signs out once (web/src/tokenRefresh.ts, tested). */
const refreshDeps: RefreshDeps = {
  getToken, getRefresh,
  post: async rt => {
    const r = await fetch(API_URL + '/auth/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refreshToken: rt }), cache: 'no-store', credentials: 'omit' });
    return { status: r.status, data: await r.json().catch(() => null) };
  },
  save: (t, rt, was) => { keep(t, rt); dispatchEvent(new CustomEvent('vl-token-rotated', { detail: { was, now: t, refresh: rt } })); },
  saveFor: (was, t, rt) => { dispatchEvent(new CustomEvent('vl-token-rotated', { detail: { was, now: t, refresh: rt } })); },
  signOut: () => setToken(null),
};
const refresh = makeRefresher(refreshDeps);

/** A sensitive route answers 401 {detail: {code: "step_up_required", scope, methods}}: the sheet (StepUp.tsx) asks, and the request
 *  is sent once more with X-Step-Up. Cancelling, or a wrong password in the sheet, signs nobody out. */
export type StepUpNeed = { scope: string; methods: string[]; message?: string };
let ask: ((n: StepUpNeed) => Promise<string | null>) | null = null;
export const setStepUpHandler = (h: typeof ask) => { ask = h; };
function needOf(status: number, data: unknown): StepUpNeed | null {
  const d = (data as { detail?: unknown } | null)?.detail;
  return status === 401 && !!d && typeof d === 'object' && (d as { code?: string }).code === 'step_up_required' ? d as StepUpNeed : null;
}
async function confirmed(n: StepUpNeed, began: string | null): Promise<string> {
  const t = ask ? await ask(n) : null;
  const now = getToken();
  if (now !== began && refresh.rotated.get(began ?? '') !== now) throw new ApiError('You were signed out meanwhile. Nothing was sent.', 401);   // a waiting action belongs to the sign-in it was started in
  if (!t) throw new ApiError(n.message ?? "Confirm it's you to continue", 401);
  return t;
}

/** What is switched on is asked by many parts of one page: they share one answer for half a minute (per sign-in). A failed one is asked again. */
const CONFIG = '/app-config'; let config: { tok: string | null; at: number; p: Promise<unknown> } | null = null;
export function api<T = unknown>(path: string, opts: { method?: string; body?: unknown; onHeaders?: (h: Headers) => void; offered?: boolean } = {}, stepUp?: string, retried = false): Promise<T> {
  if (path !== CONFIG || opts.method || opts.onHeaders || stepUp || retried) return ask1<T>(path, opts, stepUp, retried);
  const tok = getToken(); if (config && config.tok === tok && Date.now() - config.at < 30_000) return config.p as Promise<T>;
  const p = ask1<T>(path); const mine = { tok, at: Date.now(), p }; config = mine; p.catch(() => { if (config === mine) config = null; }); return p;
}
async function ask1<T = unknown>(path: string, opts: { method?: string; body?: unknown; onHeaders?: (h: Headers) => void; offered?: boolean } = {}, stepUp?: string, retried = false): Promise<T> {
  const headers: Record<string, string> = {};
  const tok = getToken();
  if (tok) headers.Authorization = `Bearer ${tok}`;
  if (stepUp) headers['X-Step-Up'] = stepUp;
  if (path.startsWith('/business/')) headers['X-Platform'] = 'web';      // the admin opens small-shop ads for the app and this website separately
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  let res: Response;
  try {
    res = await fetch(API_URL + path, { method: opts.method ?? 'GET', headers, body: opts.body === undefined ? undefined : JSON.stringify(opts.body), cache: 'no-store', credentials: 'omit' });
  } catch {
    throw new ApiError('Can’t reach LoopVib. Check your connection and try again.', 0);
  }
  const text = await res.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const need = needOf(res.status, data);
    if (need) {
      if (stepUp) throw new ApiError(need.message ?? "Confirm it's you to continue", 401);
      return api<T>(path, opts, await confirmed(need, tok), retried);
    }
    const d = (data as { detail?: unknown } | null)?.detail;
    const msg = typeof d === 'string' ? d
      : Array.isArray(d) ? d.map((x: { msg?: string }) => x.msg ?? JSON.stringify(x)).join('; ')
      : d && typeof d === 'object' && 'message' in d ? String((d as { message: unknown }).message)
      : `Request failed (${res.status})`;
    const sw = res.headers.get('x-raji-switch');      // the person's own RAJI switch is off: offered in one press, then this goes on
    if (!opts.offered && mayOffer(opts.method ?? 'GET', path, res.status, sw)
      && await offerSwitch(sw, msg, askOwn, (p, body) => api(p, { method: 'PUT', body })) && (getToken() === tok || refresh.rotated.get(tok ?? '') === getToken())) return api<T>(path, { ...opts, offered: true }, stepUp, retried);
    const wrong = (data as { code?: string } | null)?.code === 'step_up_wrong';   // a wrong password in the sheet isn't a sign-out; an expired token is
    if (res.status === 401 && !wrong) {      // refresh once and send again, or sign out once (a late answer to an earlier sign-in ends nobody else's)
      const code = (d && typeof d === 'object' ? (d as { code?: unknown }).code : undefined);
      const next = await after401(refreshDeps, refresh, tok, retried, code, path);
      if ('retryWith' in next) return api<T>(path, opts, stepUp, true);
      if ('offline' in next) throw new ApiError('Can’t reach LoopVib. Check your connection and try again.', 0);   // still signed in
    }
    throw new ApiError(msg, res.status, d);
  }
  opts.onHeaders?.(res.headers);   // R113: paged lists carry the next cursor in X-Next-Cursor
  return data as T;
}

/** Download an authenticated text/CSV endpoint without putting the token in a URL. */
export async function download(path: string, filename: string, stepUp?: string): Promise<void> {
  const began = getToken(); let res: Response;
  try {
    res = await sendFresh(refreshDeps, refresh, path, tok => fetch(API_URL + path, { headers: { Authorization: `Bearer ${tok}`, ...(stepUp ? { 'X-Step-Up': stepUp } : {}) }, cache: 'no-store' }), d => !!needOf(401, d));
  } catch { throw new ApiError('Can’t reach LoopVib. Check your connection and try again.', 0); }
  if (!res.ok) {
    const data = await res.json().catch(() => null), need = needOf(res.status, data);
    if (need && !stepUp) return download(path, filename, await confirmed(need, began));
    throw new ApiError(need?.message ?? whyNoFile(res.status, data?.detail), res.status);
  }
  saveBlob(await res.blob(), filename);
}
export function saveBlob(b: Blob, filename: string) {
  const url = URL.createObjectURL(b); const a = document.createElement('a');
  a.href = url; a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------- shapes (as returned by backend/app/routes_advertisers.py, routes_ad_billing.py, routes_ad_creatives.py) ----------
export interface Advertiser { id: string; advertiserType?: 'normal' | 'professional'; needsBrand?: boolean; businessName: string; legalName: string; email: string; phone: string; category: string; website: string; address: string;
  taxId: string; representative: string; status: string; reviewNote: string | null; wallet: number; at: number;
  walletHistory?: { kind: string; amount: number; campaignId: string | null; orderId: string | null; note: string; at: number }[];
  /** what this person's workspace role may do (older servers: not sent) */ can?: string[];
  policy?: { minBudget: number; minTopup: number; cpmRate: number; placements: string[]; /** goals the admin switched off for new campaigns */ goalsOff?: string[]; radius?: { enabled?: boolean; minKm?: number; maxKm?: number; map?: { url: string; credit?: string } | null } } }
export interface Campaign { id: string; name: string; type: string; objective: string; postId: string | null; creative: Record<string, unknown>; pricing: string;
  budget: number; dailyCap: number | null; startAt: number; endAt: number; targeting: Record<string, unknown>; placements: string[]; status: string;
  reviewNote: string | null; spent: number; remaining: number; impressions: number | null; clicks: number | null; /** null: too few people to show */ ctr: number | null; cpmRate: number | null; at: number; /** shop_ads.state_of, while adsHold is on */ state?: { key: string; label: string; by?: string; until?: number; nextAt?: number; reason?: string; heldMs?: number };
  /** the state in one plain word (shop_ads.say) */ say?: Say; /** "Free ad" or "Gift from LoopVib" */ label?: string; free?: FreeOf }
export interface Report extends Campaign { reach: number | null; reachNote: string; refunded: number; metricsNote: string; invalid?: { total: number | null; byReason: Record<string, number> }; byDay: { day: string; impressions: number; clicks: number; spend: number }[] }
export interface Creative extends Words { id: string; campaignId?: string; format: string; title: string; body: string; cta: string; url: string; status: string; reviewNote?: string | null; media?: SavedVersion['media']; leadForm?: SavedVersion['leadForm']; style?: string | null; event?: SavedVersion['event']; group?: { id: string } | null; job?: { id: string } | null; shop?: SavedVersion['shop']; service?: { id: string } | null; /** the dates of this one version (ads_dates) */ showFrom?: number | null; showUntil?: number | null }
export interface Invoice { id: string; number: string; kind: string; month: string; fy: string; gross: number; taxable: number; cgst: number; sgst: number; igst: number; tax: number;
  taxInvoice: boolean; buyerGstin: string; placeOfSupply: string; dueAt: number | null; at: number;
  seller?: { legalName: string; gstin: string; stateCode: string; address: string }; buyer?: { name: string; address: string; gstin: string }; sac?: string;
  lines?: { description: string; taxable: number; rateBps: number }[] }
export interface Billing { gstin?: string; stateCode?: string; spendLimitMonth?: number | null; spendable: number; setAside?: number; freeForNew?: number; creditLimit?: number; creditTermsDays?: number; recharge: { on: boolean; below: number; amount: number }; gstOn: boolean; [k: string]: unknown }
export interface Lead { id: string; campaignId: string; creativeId: string; fields: Record<string, string>; at: number; stage?: string }   // stage: vibeloop5 23d605a16 (absent on older servers)

export const CATEGORIES = ['retail', 'food', 'education', 'entertainment', 'tech', 'services', 'travel', 'beauty', 'fitness', 'local', 'other'] as const;
export const FORMATS = ['image', 'video', 'carousel', 'blink', 'flick', 'click_to_chat', 'lead_form', 'audio', 'text', 'event', 'group_invite', 'banner_ad', 'job_ad', 'product_ad', 'service_ad', 'collection_ad'] as const;   // R90: the last three are OFF until LoopVib turns them on
/** Text-ad templates (server TEXT_STYLES). */
export const TEXT_STYLES = ['classic', 'bold', 'spotlight', 'minimal', 'announcement', 'offer', 'hiring', 'event'] as const;
export const CTAS = ['Learn more', 'Shop now', 'Sign up', 'Book now', 'Contact us', 'Message us', 'Download', 'Get offer', 'Apply now', 'Watch more', 'Join group', 'Order now', 'Install', 'See the job'] as const;
export { GOALS } from './goals';  // R90: the goals list lives in goals.ts (same as the server's ads_goals.OBJECTIVES)
export const PLACEMENTS = ['feed', 'explore', 'flicks', 'blinks', 'search', 'video_pre', 'video_post'] as const;
export const PLACE_LABEL: Record<string, string> = { feed: 'Home feed', explore: 'Explore', flicks: 'Between short videos', blinks: 'Between stories', search: 'Search results', video_pre: 'Before a video (skippable)', video_post: 'After a video' };  // Glow
// Owner decision 28 Nov: Hush placements exist behind separate admin switches (default OFF); never in threads, calls or Vault.
export const HUSH_PLACEMENTS = [['hush_inbox', 'Chat list row'], ['hush_moods', 'Between Moods'], ['hush_channels', 'Channels discovery'], ['hush_directory', 'Business directory']] as const;
/** Places in words, for a line that names them. */
export const placeNames = (ps: string[]) => ps.map(p => PLACE_LABEL[p] ?? HUSH_PLACEMENTS.find(h => h[0] === p)?.[1] ?? p).join(', ');

// ---------- formatting: INR from integer paise, dates in IST ----------
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
export const rupees = (paise: number | null | undefined) => paise == null ? '—' : inr.format(paise / 100);
const ist = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const istDay = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
export const when = (ms: number | null | undefined) => ms ? `${ist.format(ms)} IST` : '—';
export const day = (ms: number | null | undefined) => ms ? istDay.format(ms) : '—';
/** A server day ("2026-12-13", an India day) in words. */
export const dayOf = (d: string) => /^\d{4}-\d\d-\d\d$/.test(d) ? day(Date.parse(`${d}T00:00:00+05:30`)) : d;
export const num = (n: number | null | undefined) => n == null ? '—' : n.toLocaleString('en-IN');

/** "2026-12-01T09:00" local input in IST → epoch ms, and back. */
export const fromIstInput = (v: string) => Date.parse(`${v}:00+05:30`);
export const toIstInput = (ms: number) => new Date(ms + 5.5 * 3600_000).toISOString().slice(0, 16);
export { toCsv } from './csv';   // moved to a pure module (vibeloop5 follow-up), tested in test/csv.test.ts

/** Upload one image/video through the shared media pipeline (/media: type sniffing, size limits, safety scan, EXIF/GPS strip). */
export async function uploadMedia(file: File): Promise<{ id: string; url: string; kind: string }> {
  const fd = new FormData(); fd.append('file', file);
  let res: Response;
  try { res = await sendFresh(refreshDeps, refresh, '/media', tok => fetch(API_URL + '/media', { method: 'POST', headers: { Authorization: `Bearer ${tok}` }, body: fd })); }
  catch { throw new ApiError('Upload failed — check your connection and try again.', 0); }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(typeof data?.detail === 'string' ? data.detail : `Upload failed (${res.status})`, res.status);
  return data;
}
export const mediaSrc = (u?: string) => !u ? '' : u.startsWith('/') ? API_URL + u : u;
