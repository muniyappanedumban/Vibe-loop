import { useCallback, useEffect, useState, useSyncExternalStore, useContext, useMemo, useRef } from 'react';
import { ReadsCtx } from './pageReads';
import { refusal, SWITCHED_OFF } from './refusal';
import { noteClosed, noteOpen } from './switchedOff';
import { askLost, isLoss, lostCount, noteLost, onLost } from './lostReads';
export { SWITCHED_OFF };
import { CHANGED, keepTags, withWas } from './settingsTag';
import { LAYERS, REGISTRY, asksRegistry, changesOf, needs, withReason, type Needs } from './saveDoor';
import type { Change } from './settingsDiff';
import { EXPORT_EVENT, inBackground, type ExportJob } from './exportJobs';
import { shouldRefresh, singleFlight, mayRefresh, sameSignIn, refreshRefused } from './tokenRefresh';

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://localhost:8787';
const KEY = 'vibeloop.admin.token';
const UKEY = 'vibeloop.admin.user';
const RKEY = 'vibeloop.admin.refresh';   // rotating refresh token (security O1); same tab-only storage as the access token

export interface ApiUser { tag?: string; id: string; email: string; handle: string; name: string; role: string; suspended: boolean; mfaRequired: boolean; createdAt: number; avatar?: string | null; lastSeenAt?: number | null ; twoFactor?: boolean;
  verified?: boolean; lastSignInAt?: number | null; failed30?: number; state?: string | null; district?: string | null; kind?: string; phones?: string[]; phoneChecked?: boolean; emailChecked?: boolean; plan?: string | null; closing?: boolean }
export interface OverviewSpan { accounts: number; active: number; posts: number; reactions: number; reports: number; payments: number | null; paidPaise: number | null; failed?: number; adsPaise?: number; oursPaise?: number; before?: Omit<OverviewSpan, 'before'> }
/** What is waiting right now (backend money_now.py); null for staff who may not see finance. */
export interface MoneyNow { plansRunning: number; plansLate: number; plansEnded: number; paymentsWaiting: number; paymentsToCheck: number; refundsAsked?: number; refundsWaiting: number }
export interface Overview { offered?: { products?: number; stores?: number; kinds?: { name: string; n: number }[]; campaigns?: number }; work?: { key: string; name: string; page: string; n: number }[]; critical?: Record<string, number>; money?: MoneyNow | null; periods?: Record<'day' | 'week' | 'month', OverviewSpan>; users: number; creators: number; loops: number; reactions: number; posts: number; openReports: number; pendingPayouts: number | null; pendingPrivacy: number; gross: number | null; fees: number | null }
export interface Report { id: string; reporter: string; target: string; reason: string; reasonCode: string | null; status: string; at: number }
export interface ApiPayout { id: string; creator: string; creatorId?: string; amount: number; /** rupees held back and sent (payoutTax) */ tax?: number; net?: number; status: string; at: number; reviewedBy: string | null; hold?: { reason: string; by: string; at: number } | null }
export interface AuditMoreT { role?: string; ref?: string; before?: Record<string, unknown>; after?: Record<string, unknown>; approval?: string; request?: string }
export interface AuditRow { id: number; at: number; actor: string; action: string; detail: string; more?: AuditMoreT }
export interface PrivacyReq { id: string; user: string; kind: string; status: string; at: number; overdue?: boolean; undated?: boolean; deleteAt?: number | null; held?: boolean; moneySince?: number; heldSince?: number; first?: { action: string; by: string; until: number; reason?: string | null } | null }
export interface ApiAnnouncement { id: string; title: string; body: string; audience: string; by: string; at: number }
export interface SearchResult { users: ApiUser[]; shop?: { desk: string; id: string; title: string; sub: string; state: string }[]; posts: { id: string; text: string }[]; loops: { id: string; title: string }[]; audit: { id: number; action: string; detail: string }[];
  promos?: { id: string; title: string; active: boolean; placement: string[] }[]; uploads?: { id: string; name: string | null; kind: string; mime: string; size: number }[] }
export type KV<T = Record<string, unknown>> = Record<string, T>;

/** What a page shows when its data would not load. A bare "Not found" from the server means the part is switched off
 *  (switched-off parts answer exactly like a page that does not exist), so the page says that and where the switch is. */
export const loadError = (e: Error | string | null | undefined): string => { const m = typeof e === 'string' ? e : String(e?.message ?? ''); return /^not (found|available)$/i.test(m.trim()) ? SWITCHED_OFF : m; };      // vl9 22 Dec: pages pass a string too (Joining fees crashed)
export class ApiError extends Error {
  status: number; retryAfter: number | null; off: string | null = null; code = '';   // the server's own code in the body, when it sends one
  constructor(message: string, status: number, retryAfter: number | null = null) { super(message); this.status = status; this.retryAfter = retryAfter; }
}

export const getToken = () => { try { return sessionStorage.getItem(KEY); } catch { return null; } };
const getRefresh = () => { try { return sessionStorage.getItem(RKEY); } catch { return null; } };
export const getUser = (): ApiUser | null => { try { return JSON.parse(sessionStorage.getItem(UKEY) ?? 'null'); } catch { return null; } };
export function setSession(token: string | null, user?: ApiUser, refreshToken?: string | null) {
  try {
    if (token) { sessionStorage.setItem(KEY, token); if (user) sessionStorage.setItem(UKEY, JSON.stringify(user)); if (refreshToken) sessionStorage.setItem(RKEY, refreshToken); }
    else { sessionStorage.removeItem(KEY); sessionStorage.removeItem(UKEY); sessionStorage.removeItem(RKEY); }
  } catch { /* storage unavailable */ }
  rotated.clear();   // a new sign-in (or a sign-out) starts a new chain: no late call of the old one is retried as this one
  dispatchEvent(new Event('vl-auth'));
}

/** Staff idle limit (tokenRefresh.mayRefresh): only a person's own input counts as activity, never background polling. */
let lastActivity = Date.now();
if (typeof window !== 'undefined') for (const ev of ['pointerdown', 'keydown', 'wheel', 'touchstart']) addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true });

/** One refresh for every request that found the token expired at the same time. Returns the new access token, or null
 *  (no refresh token, idle too long, or refused: the caller then signs out). The refresh token is rotated each time. */
const rotated = new Map<string, string>();   // old access token -> the token a silent refresh turned it into (this tab, this sign-in)
const OFFLINE = 'offline' as const;   // the refresh couldn't reach the server: keep the session, report a network error
const refreshOnce = singleFlight(async (): Promise<string | null | typeof OFFLINE> => {
  const rt = getRefresh(); const was = getToken();
  if (!rt || !mayRefresh(lastActivity, Date.now())) return null;
  let res: Response;
  try { res = await fetch(API_URL + '/auth/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refreshToken: rt }) }); }
  catch { return OFFLINE; }
  if (!res.ok) return refreshRefused(res.status) ? null : OFFLINE;   // 5xx/429: the server's trouble, not a reason to sign staff out
  try {
    const d = await res.json() as { token?: string; refreshToken?: string };
    if (!d.token || !d.refreshToken || getToken() !== was) return null;   // signed out or in again meanwhile: don't bring this one back
    try { sessionStorage.setItem(KEY, d.token); sessionStorage.setItem(RKEY, d.refreshToken); } catch { return null; }
    if (was) rotated.set(was, d.token);
    return d.token;
  } catch { return null; }
});

/** Step-up (HGV2-05, #281): a sensitive admin route answers 401 {detail: {code: "step_up_required", scope, methods}}.
 *  The StepUp sheet registers a handler that asks the admin to confirm it's them and returns a short-lived token
 *  (POST /me/step-up); the request is then retried once with X-Step-Up. Cancelling keeps the session signed in. */
export type StepUpNeed = { scope: string; methods: string[]; message?: string };
let stepUpHandler: ((n: StepUpNeed) => Promise<string | null>) | null = null;
/** The last proof per kind, in memory only and only for the same sign-in: people are not asked again while the server still takes it. The server decides; a refused one is thrown away and asked anew. */
let proof: Record<string, { by: string | null; token: string }> = {};
let asking: Record<string, Promise<string | null> | undefined> = {};      // two requests at once: one question
async function prove(need: StepUpNeed, tok: string | null, used?: string): Promise<{ t: string | null; asked: boolean }> {
  const p = proof[need.scope]; if (p && p.by === tok && p.token !== used) return { t: p.token, asked: false };
  delete proof[need.scope];
  const q = asking[need.scope] ??= (stepUpHandler ? stepUpHandler(need) : Promise.resolve(null)).finally(() => { asking = { ...asking, [need.scope]: undefined }; });
  const t = await q; if (t && getToken() === tok) proof = { ...proof, [need.scope]: { by: tok, token: t } }; return { t, asked: true };
}
export const setStepUpHandler = (h: typeof stepUpHandler) => { stepUpHandler = h; };

/** UX 45: what a change about money, keys or staff rights is asked before it goes out (saveDoor.ts). The window is WhyDoor.tsx; null = cancelled, nothing is sent. */
export type WhyNeed = Needs & { changes: Change[] };
let whyHandler: ((n: WhyNeed) => Promise<string | null>) | null = null;
export const setWhyHandler = (h: typeof whyHandler) => { whyHandler = h; };
/** The newest answer of the admin addresses read on this visit: what stood there before a change. */
const answers = new Map<string, unknown>();
function noteRead(path: string, data: unknown) { if (!path.startsWith('/admin/') || path.includes('?')) return; answers.delete(path); answers.set(path, data); if (answers.size > 60) answers.delete(answers.keys().next().value!); }
async function whyNeed(path: string, o: Opts): Promise<WhyNeed | null> {
  if (asksRegistry(o.method, path)) for (const p of [REGISTRY, LAYERS]) if (!answers.has(p)) await api(p).catch(() => null);      // without them the server still decides who may
  const reg = answers.get(REGISTRY) as { key: string; sensitivity?: string }[] | undefined, layers = (answers.get(LAYERS) as { layers?: Record<string, unknown> } | undefined)?.layers;
  const n = needs(o.method, path, o.body, layers, k => Array.isArray(reg) ? reg.find(r => r.key === k)?.sensitivity : undefined);
  if (!n.why && !n.high.length) return null;
  const p = path.split('?')[0], layer = /^\/admin\/config\/([^/]+)$/.exec(p);
  return { ...n, changes: changesOf(layer ? layers?.[decodeURIComponent(layer[1])] : answers.get(p), o.body) };
}
/** A page never says "Loading…" for ever: a read without an answer ends here. Changes have no limit, so nobody presses twice for one that is still running. */
const READ_MS = 60_000;
/** Is the page that asked still the open one? An answer for a page that was left says nothing about this one. */
const onPage = (hash: string) => hash === location.hash.split('?')[0];

/** asked: the page put its own questions (the settings editor, the Switch desk). why: the typed reason, kept beside the change in the history. */
type Opts = { method?: string; body?: unknown; asked?: boolean; why?: string; /** useApi: this read asks again by itself */ asksAgain?: boolean };
export async function api<T = unknown>(path: string, opts: Opts = {}): Promise<T> {
  const write = (opts.method ?? 'GET') !== 'GET';
  if (write && whyHandler && !opts.asked && opts.why === undefined) {
    const n = await whyNeed(path, opts); const why = n ? await whyHandler(n) : '';
    if (why === null) throw new ApiError('Not changed: nothing was sent.', 400);
    opts = { ...opts, why, body: withReason(opts.body, why) };
  }
  net(write, 'start');
  try { const d = await send<T>(path, opts); net(write, 'done'); return d; } catch (e) { net(write, 'failed'); throw e; }
}
/** Said to the page for the forms that show what is changed and not saved yet (formWatch.ts). */
const net = (write: boolean, state: 'start' | 'done' | 'failed') => { if (typeof window !== 'undefined' && typeof CustomEvent === 'function') window.dispatchEvent?.(new CustomEvent('vl-net', { detail: { write, state } })); };
async function send<T>(path: string, opts: Opts, stepUp?: string, retried = false, fresh = false): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.why) headers['X-Reason'] = encodeURIComponent(opts.why);
  const tok = getToken();
  if (tok) headers.Authorization = `Bearer ${tok}`;
  if (stepUp) headers['X-Step-Up'] = stepUp;
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  let res: Response, text: string; const here = location.hash.split('?')[0], read = (opts.method ?? 'GET') === 'GET';
  try {
    res = await fetch(API_URL + withWas(path, opts.method, opts.body), { method: opts.method ?? 'GET', headers, body: opts.body === undefined ? undefined : JSON.stringify(opts.body), ...(read ? { signal: AbortSignal.timeout(READ_MS) } : {}) });
    text = await res.text();
  } catch (e) {
    if (read && onPage(here)) noteLost(path, true, opts.asksAgain);
    if ((e as Error)?.name === 'TimeoutError') throw new ApiError('LoopVib is taking too long to answer. Try again in a moment.', 0);
    throw new ApiError('LoopVib can’t be reached right now. Check your connection and try again.', 0);
  }
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  const reads = read, offKey = res.headers?.get('X-Switch-Off') ?? null;
  if (reads && onPage(here)) { noteLost(path, isLoss(res.status, (data as { detail?: unknown } | null)?.detail), opts.asksAgain); if (offKey && !path.startsWith('/admin/turn-on/')) noteClosed(path, offKey); else if (res.ok) noteOpen(path); }
  if (!res.ok) {
    const d = (data as { detail?: unknown } | null)?.detail;
    const need = res.status === 401 && d && typeof d === 'object' && (d as { code?: string }).code === 'step_up_required' ? d as StepUpNeed : null;
    if (need) {
      if (stepUpHandler && !fresh) {      // fresh: this try already carried a proof given just now
        const { t, asked } = await prove(need, tok, stepUp);
        if (getToken() !== tok) throw new ApiError('You were signed out meanwhile. Nothing was sent.', 401);   // a waiting action belongs to the sign-in it was started in
        if (t) return send<T>(path, opts, t, retried, asked);
      }
      throw new ApiError(need.message ?? "Confirm it's you to continue", 401);  // not a sign-out
    }
    const own = d && typeof d === 'object' ? d as { code?: string; message?: string; switches?: unknown } : null;
    if (res.status === 409 && own?.code === 'settings_changed') { dispatchEvent(new Event('vl-settings')); throw new ApiError(CHANGED, 409); }   // never sent again by itself
    if (own?.switches && own.message)      // money_switch, staff_security, protects_people: which settings, and who may change them
      throw new ApiError(own.message, res.status);
    const msg = refusal(d, res.status);
    const wrong = (data as { code?: string } | null)?.code === 'step_up_wrong';   // a wrong password in the sheet isn't a sign-out; an expired token is
    if (shouldRefresh(res.status, !!tok, retried, (data as { code?: unknown } | null)?.code ?? (d as { code?: unknown } | null)?.code, path)) {
      const cur = getToken();
      if (cur !== tok) {   // the token changed while this call was out
        if (sameSignIn(rotated, tok, cur)) return send<T>(path, opts, stepUp, true);   // a refresh of the SAME sign-in: use it, don't rotate again
        throw new ApiError('You were signed out meanwhile. Nothing was sent.', 401);  // another person's sign-in now: never retried as them
      }
      const t = await refreshOnce();
      if (t === OFFLINE) throw new ApiError('LoopVib isn’t answering right now. You are still signed in; try again.', 0);
      if (t) return send<T>(path, opts, stepUp, true);   // retried once with the new token; a second 401 is a real sign-out
    }
    if (res.status === 401 && tok && !wrong && getToken() === tok) setSession(null);   // a late answer to an earlier sign-in ends nobody else's
    const ra = Number(res.headers.get('Retry-After'));
    const err = new ApiError(msg, res.status, Number.isFinite(ra) && ra > 0 ? ra : null); err.code = String((data as { code?: unknown } | null)?.code ?? ""); err.off = offKey; throw err;
  }
  // Maker-checker: money actions above a threshold come back 202 {approvalRequired, request}. Surface it as a clear,
  // non-success outcome so no screen says "Done" for something that still needs a second approver.
  if (res.status === 202 && (data as { approvalRequired?: boolean } | null)?.approvalRequired) {
    const r = (data as { request?: { id?: string; summary?: string } }).request;
    throw new ApprovalPending(`Sent for approval — a second staff member must approve it in Approvals${r?.summary ? ` (${r.summary})` : ''}.`, r?.id ?? '');
  }
  keepTags(path, data); if (read) noteRead(path, data);
  return data as T;
}
/** Somebody else saved the settings first: load them again. */
export function useSettingsChanged(reload: () => void) {
  useEffect(() => { addEventListener('vl-settings', reload); return () => removeEventListener('vl-settings', reload); }, [reload]);
}
/** Thrown for HTTP 202 maker-checker responses (not a failure: the request is waiting in the Approvals inbox). */
export class ApprovalPending extends Error { requestId: string; constructor(msg: string, id: string) { super(msg); this.name = 'ApprovalPending'; this.requestId = id; } }

/** Staff roles the server accepts on admin routes (permissions per role come from /admin/me/permissions). */
export const STAFF = ['owner', 'super_admin', 'ops_admin', 'moderator', 'security_admin', 'finance_admin', 'marketing_admin', 'analyst', 'support', 'rights_reviewer', 'auditor', 'admin', 'custom', 'hush_admin', 'glow_admin', 'regional_admin', 'support_manager', 'ads_manager', 'brand_manager', 'verification_manager', 'creator_manager', 'config_manager', 'devops_admin', 'compliance_officer', 'translator', 'campaign_reviewer', 'read_only', 'finance_viewer', 'pricing_editor', 'finance_approver', 'refund_operator', 'payout_approver', 'ads_operator'];
/** Password sign-in. Returns { mfaTicket } when the account has two-factor on; finish with loginMfa. */
export async function login(email: string, password: string): Promise<{ mfaTicket?: string }> {
  const r = await api<{ token?: string; refreshToken?: string; user?: ApiUser; mfaRequired?: boolean; mfaTicket?: string }>('/auth/login', { method: 'POST', body: { email, password } });
  if (r.mfaRequired && r.mfaTicket) return { mfaTicket: r.mfaTicket };
  if (!STAFF.includes(r.user!.role)) throw new ApiError('This account is not staff.', 403);
  setSession(r.token!, r.user!, r.refreshToken);
  return {};
}
/** Staff sign-in with Google (features.staffGoogleSignIn, OFF): the server checks Google's answer, the allowed list and the staff role, and always asks the second step. */
export async function loginStaffGoogle(idToken: string): Promise<{ mfaTicket?: string }> {
  const r = await api<{ mfaRequired?: boolean; mfaTicket?: string }>('/auth/staff/google', { method: 'POST', body: { idToken } });
  if (r.mfaRequired && r.mfaTicket) return { mfaTicket: r.mfaTicket };
  throw new ApiError('Sign in with your password and the second step.', 403);      // never a session without the second step
}
/** #352: when password sign-in is paused (429, account under password guessing), staff sign in with an emailed code. */
export async function requestCode(email: string) {
  await api('/auth/otp/request', { method: 'POST', body: { identifier: email } });
}
export async function loginWithCode(email: string, code: string): Promise<{ mfaTicket?: string }> {
  const r = await api<{ token?: string; refreshToken?: string; user?: ApiUser; mfaRequired?: boolean; mfaTicket?: string }>('/auth/otp/verify', { method: 'POST', body: { identifier: email, code: code.trim() } });
  if (r.mfaRequired && r.mfaTicket) return { mfaTicket: r.mfaTicket };
  if (!STAFF.includes(r.user!.role)) throw new ApiError('This account is not staff.', 403);
  setSession(r.token!, r.user!, r.refreshToken);
  return {};
}
export async function loginMfa(ticket: string, code: string) {
  const r = await api<{ token: string; refreshToken?: string; user: ApiUser & { role: string } }>('/auth/mfa/verify', { method: 'POST', body: { ticket, code: code.trim() } });
  if (!STAFF.includes(r.user.role)) throw new ApiError('This account is not staff.', 403);
  setSession(r.token, r.user, r.refreshToken);
}

/** Which admin addresses the open page shows right now, filters included: the header offers these reports as files (pages/ReportFiles.tsx). */
const shown = new Map<string, number>(); const seers = new Set<() => void>(); let shownNow: string[] = [];
const count = (path: string, by: 1 | -1) => { const n = (shown.get(path) ?? 0) + by; if (n > 0) shown.set(path, n); else shown.delete(path); shownNow = [...shown.keys()]; seers.forEach(f => f()); };
export const useShownPaths = () => useSyncExternalStore(f => { seers.add(f); return () => { seers.delete(f); }; }, () => shownNow);
/** For a page that asks with api() itself; useApi does it on its own. null: nothing is shown. */
export function useShows(path: string | null) { useEffect(() => { if (!path?.startsWith('/admin/')) return; count(path, 1); return () => count(path, -1); }, [path]); }

/** Fetch a GET endpoint; `reload` refetches. `path` null skips fetching. */
/** The reads that failed because of the connection or the server, on the page that is open. One "Try again" asks for all of them, and so does the connection when it
 *  comes back. Before 26 Dec every card had to be pressed by itself. */
const failed = new Set<() => void>();
/** One press asks for everything the page did not get: useApi by itself, a page that reads with api() by opening it again ('vl-read-again', the frame in App.tsx). */
export function tryAllAgain(): void { askLost(() => { const all = [...failed]; failed.clear(); for (const again of all) again(); }, () => window.dispatchEvent(new Event('vl-read-again', { cancelable: true }))); }
export const useLost = () => useSyncExternalStore(onLost, lostCount);
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') window.addEventListener('online', tryAllAgain);

/** What the signed-in person may do is asked by many cards of one page. The last answer stands until the new one is there, so nothing jumps and nothing disappears when the connection does. */
const MINE = '/admin/me/permissions'; let mine: { tok: string | null; d: unknown } | null = null;

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(() => path === MINE && mine && mine.tok === getToken() ? mine.d as T : null);
  const [error, setError] = useState<string | null>(null); const [off, setOff] = useState<string | null>(null);      // off: the switch that closed it
  const [loading, setLoading] = useState(!!path);
  const [n, setN] = useState(0); const [at, setAt] = useState<number | null>(null);      // at: when it last loaded (UX 55, "Updated N min ago")
  const again = useCallback(() => { setError(null); setN(x => x + 1); }, []);      // the old message goes at once, so a press is seen to do something
  useEffect(() => {
    if (!path) { setLoading(false); return; }
    let live = true; setLoading(true);
    api<T>(path, { asksAgain: true }).then(d => { if (path === MINE) mine = { tok: getToken(), d }; if (live) { setData(d); setError(null); setOff(null); setAt(Date.now()); } }, e => { if (live) { const s = (e as ApiError).status; if (s === 0 || s >= 500) failed.add(again); setError(loadError(e as Error)); setOff((e as ApiError).off ?? null); } }).finally(() => live && setLoading(false));
    return () => { live = false; failed.delete(again); };
  }, [path, n, again]);
  useShows(data !== null && !error ? path : null);
  const reload = useCallback(() => { if (failed.has(again)) tryAllAgain(); else again(); }, [again]);
  useSettingsChanged(useCallback(() => { if (path === '/admin/config/layers') reload(); }, [path, reload]));
  const page = useContext(ReadsCtx), me = useRef({});      // UX 55: the page's own "Updated N min ago" counts this read
  useEffect(() => { if (!page || !path) return; page.put(me.current, { at, loading, reload }); const who = me.current; return () => page.drop(who); }, [page, path, at, loading, reload]);
  return { data, error, off, loading, reload, at };
}

/** A long list: the server gives at most `step` rows at a time. The first part loads like useApi; `more` adds the next one under it. A reload starts at the first part again. */
export function useMore<T extends { id: string | number }>(path: string, step = 100) {
  const r = useApi<T[]>(path); const [rest, setRest] = useState<T[]>([]), [end, setEnd] = useState(false), [busy, setBusy] = useState(false), [fault, setFault] = useState('');
  const first = useRef(r.data); if (first.current !== r.data) { first.current = r.data; if (rest.length) setRest([]); if (end) setEnd(false); if (fault) setFault(''); }
  const rows = useMemo(() => r.data && [...r.data, ...rest], [r.data, rest]); const n = rows?.length ?? 0;
  const more = async () => {
    const of = r.data; setBusy(true); setFault('');
    try { const next = await api<T[]>(`${path}${path.includes('?') ? '&' : '?'}offset=${n}`); if (first.current !== of) return; const have = new Set(rows!.map(x => x.id)); setRest(x => [...x, ...next.filter(y => !have.has(y.id))]); setEnd(next.length < step); }
    catch (e) { setFault((e as Error).message); } finally { setBusy(false); }
  };
  return { ...r, data: rows, more, busy, fault, full: !end && (r.data?.length ?? 0) >= step };
}

export type Uploaded = { url: string; kind: string; mime: string; size: number; name: string };
/** Resumable upload through /uploads (5 MB chunks, resumes from the server's `received` on 409). */
export async function uploadFile(file: File, onProgress?: (pct: number) => void): Promise<Uploaded> {
  const start = await api<{ uploadId: string; chunkSize: number }>('/uploads', { method: 'POST', body: { filename: file.name, size: file.size, mime: file.type } });
  let off = 0; const began = getToken();
  while (off < file.size) {
    if (getToken() !== began) throw new ApiError('You were signed out meanwhile. The upload stopped.', 401);
    const res = await fetch(`${API_URL}/uploads/${start.uploadId}/chunk?offset=${off}`, { method: 'PUT', headers: { Authorization: `Bearer ${getToken()}`, 'Content-Type': 'application/octet-stream' }, body: file.slice(off, off + start.chunkSize) });
    const j = await res.json().catch(() => ({}));
    if (res.status === 409 && typeof j.received === 'number') { off = j.received; continue; }
    if (!res.ok) throw new ApiError(typeof j.detail === 'string' ? j.detail : `Upload failed (${res.status})`, res.status);
    off = j.received; onProgress?.(Math.round((off / file.size) * 100));
  }
  return api<Uploaded>(`/uploads/${start.uploadId}/complete`, { method: 'POST' });
}

const saveBlob = async (res: Response, filename: string) => { const url = URL.createObjectURL(await res.blob()); const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); };
/** Straight from the address (token in the header, never in the URL); asks "Confirm it's you" like api(). */
async function straight(path: string, filename: string, stepUp?: string): Promise<void> {
  const res = await fetch(API_URL + path, { headers: { Authorization: `Bearer ${getToken() ?? ''}`, ...(stepUp ? { 'X-Step-Up': stepUp } : {}) }, cache: 'no-store' });
  if (res.ok) return saveBlob(res, filename);
  const d = (await res.json().catch(() => null))?.detail;
  if (res.status === 401 && d?.code === 'step_up_required' && !stepUp && stepUpHandler) { const { t } = await prove(d, getToken()); if (t) return straight(path, filename, t); }
  throw new ApiError(typeof d === 'string' ? d : d?.message ?? `Export failed (${res.status})`, res.status);
}
/** Every admin file is made in the background (UX 52, pages/ExportTray.tsx), so a big one never holds the page. One that is ready within a few seconds is saved at once;
 *  a slower one waits under "Files" at the bottom ('later'), and one that failed says why there, with "Try again". */
export async function downloadCsv(path: string, filename: string): Promise<'saved' | 'later'> {
  if (!path.startsWith('/admin/') || path.startsWith('/admin/exports/')) { await straight(path, filename); return 'saved'; }
  return inBackground({
    start: async () => (await api<{ id: string }>('/admin/exports', { method: 'POST', body: { path, name: filename } })).id, look: async id => (await api<ExportJob[]>('/admin/exports')).find(x => x.id === id),
    save: id => straight(`/admin/exports/${id}/file`, filename), gone: id => api(`/admin/exports/${id}`, { method: 'DELETE' }).catch(() => null), straight: () => straight(path, filename),
    show: () => { dispatchEvent(new Event(EXPORT_EVENT)); }, wait: ms => new Promise(r => setTimeout(r, ms)), now: Date.now });
}

/** POST JSON and save the binary answer (R123 ID files): token and reason in the request, never the URL; step-up asked like api(). */
export async function postDownload(path: string, body: unknown, filename: string, stepUp?: string): Promise<void> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Authorization: `Bearer ${getToken() ?? ''}` };
  if (stepUp) headers['X-Step-Up'] = stepUp;
  const res = await fetch(API_URL + path, { method: 'POST', headers, body: JSON.stringify(body), cache: 'no-store' });
  if (!res.ok) {
    const j = await res.json().catch(() => ({})); const d = j?.detail;
    if (res.status === 401 && d?.code === 'step_up_required' && !stepUp && stepUpHandler) { const { t } = await prove(d, getToken()); if (t) return postDownload(path, body, filename, t); }
    throw new ApiError(refusal(d, res.status), res.status);
  }
  await saveBlob(res, filename);
}
