import { Platform } from 'react-native';
import { readBody } from './bodyRead';
import { dropShared } from './sharedGet';
import { plainError, refusal, withRef } from './plainError';
const plainNames = (s: string): string => { try { return require('./config').plain(s); } catch { return s; } };   // config.ts imports this file, so it is asked for only when needed
import { create } from 'zustand';
import { reading } from './pulled';
import { noteViews } from './mediaView';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { searchKeys } from './settingsSearch';
import { moveTo, onLeave, same, scope } from './accountScope';
import { readBlocked, SUSPENDED_SIGN_IN, useBlocked } from './blockedPost';

// Default API: EXPO_PUBLIC_API_URL at build time, else emulator/localhost. Changeable at runtime on the sign-in screen.
const DEFAULT_URL = process.env.EXPO_PUBLIC_API_URL || (Platform.OS === 'android' ? 'http://10.0.2.2:8787' : 'http://localhost:8787');
export const MAX_ACCOUNTS = 5;
const tokenKey = (id: string) => `vibeloop.token.${id.replace(/[^\w.-]/g, '_')}`;
const secure = {
  get: async (id: string) => (Platform.OS === 'web' ? (globalThis as any).sessionStorage?.getItem(tokenKey(id)) ?? null : SecureStore.getItemAsync(tokenKey(id))),
  set: async (id: string, v: string | null) => {
    if (Platform.OS === 'web') { const ss = (globalThis as any).sessionStorage; v ? ss?.setItem(tokenKey(id), v) : ss?.removeItem(tokenKey(id)); return; }
    v ? await SecureStore.setItemAsync(tokenKey(id), v) : await SecureStore.deleteItemAsync(tokenKey(id));
  },
};
export type Account = { id: string; handle: string; name: string; hue: number };
type Session = { apiUrl: string; mode: 'none' | 'online'; module: 'social' | 'chat'; accounts: Account[]; activeId: string | null; email: string | null;
  token: string | null; lastSync: number | null; error: string | null;
  setApiUrl: (u: string) => void; setMode: (m: Session['mode']) => void; setModule: (m: Session['module']) => void };
export const useSession = create<Session>()(persist(set => ({
  apiUrl: DEFAULT_URL, mode: 'none', module: 'social', accounts: [], activeId: null, email: null, token: null, lastSync: null, error: null,
  // Runtime server switching is dev-only: a release build ignores it, so nobody can be talked into sending codes/tokens elsewhere.
  setApiUrl: apiUrl => { if (__DEV__) set({ apiUrl: apiUrl.replace(/\/$/, '') }); }, setMode: mode => set({ mode }), setModule: module => set({ module }),
}), { name: 'vibeloop-session', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ apiUrl: s.apiUrl, mode: s.mode, module: s.module, accounts: s.accounts, activeId: s.activeId, email: s.email, lastSync: s.lastSync }) as any,
  merge: (p: any, cur) => {
    if (p?.mode === 'demo') p = { ...p, mode: 'none' };   // R151: the offline demo is gone; a phone that was in it starts at the welcome screen
    // Someone signed in while the stored session was still being read: they stay active; the stored accounts are added to the list.
    if (cur.token && cur.activeId) return { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }), activeId: cur.activeId, token: cur.token, mode: cur.mode, email: cur.email, accounts: [...(p?.accounts ?? []).filter((a: Account) => !cur.accounts.some(c => c.id === a.id)), ...cur.accounts] };   // the limit is for adding: nobody is dropped here, with a token left behind
    let out = cur; moveTo(p?.activeId ?? cur.activeId, () => { out = { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }) }; }); return out; } }));

export const online = () => useSession.getState().mode === 'online' && !!useSession.getState().token;
/** Load the active account's token from secure storage (tokens never go to AsyncStorage). */
export async function loadToken() { const id = useSession.getState().activeId; const t = id ? await secure.get(id) : null; if (useSession.getState().activeId === id) useSession.setState({ token: t }); return t; }
export async function saveAccountToken(acc: Account, t: string, refresh?: string | null) {
  if (refresh) await secure.set('rt.' + acc.id, refresh);  // EM-20-006: one-time refresh token, kept with the access token
  const s = useSession.getState(); const exists = s.accounts.some(a => a.id === acc.id);
  if (!exists && s.accounts.length >= MAX_ACCOUNTS) throw new ApiError(0, `You can keep up to ${MAX_ACCOUNTS} accounts on this device. Remove one first.`);
  await secure.set(acc.id, t);
  moveTo(acc.id, () => useSession.setState({ accounts: exists ? s.accounts.map(a => (a.id === acc.id ? acc : a)) : [...s.accounts, acc], activeId: acc.id, token: t, mode: 'online' }));
}
/** A name changed on a profile page also goes to the accounts kept on this phone (the switcher, the games and the ID card read it there): it was written at sign-in only. */
export const keepName = (r?: { id?: string; name?: string | null } | null) => { if (r?.name) useSession.setState(s => { const who = r.id ?? s.activeId; return { accounts: s.accounts.map(a => (a.id === who && a.name !== r.name ? { ...a, name: r.name! } : a)) }; }); };
export async function activateAccount(id: string) { const t = await secure.get(id); if (!t) throw new ApiError(401, 'Session expired for this account — sign in again'); moveTo(id, () => useSession.setState({ activeId: id, token: t, mode: 'online' })); }
/** Set by the outbox module (avoids an import cycle): drop a removed account's unsent items (message bodies, file uris) from the device. */
let purgeOutbox: ((account: string) => void) | undefined;
export const registerOutboxPurge = (fn: (account: string) => void) => { purgeOutbox = fn; };
/** Other per-account local state registers its clean-up here (no import cycle: the store imports api, not the other way). */
const forgetHooks: ((account: string) => void)[] = [];
export const onForgetAccount = (fn: (account: string) => void) => { if (!forgetHooks.includes(fn)) forgetHooks.push(fn); };
/** keep: the server ended the sign-in, not the person. What wasn't sent yet waits for this account to sign in again (lib/outbox KEEP_MS). */
export async function forgetAccount(id: string, keep = false) {
  await secure.set(id, null); await secure.set('rt.' + id, null); if (!keep) purgeOutbox?.(id);
  { const k = searchKeys(id); await AsyncStorage.multiRemove([k.favs, k.recent]).catch(() => {}); }
  for (const f of forgetHooks) { try { f(id); } catch { /* one failing clean-up never stops the others */ } }      // settings-search lists of this account (every way out: sign-out, everywhere, remove, expired)
  const s = useSession.getState(); const rest = s.accounts.filter(a => a.id !== id);
  const out = () => useSession.setState({ accounts: rest, ...(s.activeId === id ? { activeId: null, token: null, mode: 'none' as const } : {}) });
  s.activeId === id ? moveTo(null, out) : out();
}
/** @deprecated single-account helper kept for the password path */
export async function saveToken(t: string | null) { useSession.setState({ token: t }); }

import { badPath } from './pathGuard';
export class ApiError extends Error { constructor(public status: number, msg: string, public retryAfter?: number, public body?: any) { super(msg); } }
/** Goes up with every release, also in app.json and package.json (test/appVersion.test.ts): the server asks people to update, and limits a feature to newer apps, by it. */
export const APP_VERSION = '1.1.0';
/** Stable random id for this install (sent as x-device-id so the server can list devices and spot new ones). */
let DEVICE_ID = '';
// HTTP header values must be plain ASCII (Android's OkHttp rejects anything else), so strip the rest.
const DEVICE_NAME = (Platform.OS === 'android' ? `${(Platform as any).constants?.Model ?? 'Android phone'} (Android ${(Platform as any).constants?.Release ?? Platform.Version})` : Platform.OS === 'ios' ? `iPhone (iOS ${Platform.Version})` : 'Web browser').replace(/[^\x20-\x7E]/g, '').slice(0, 120);
export async function loadDeviceId() {
  if (DEVICE_ID) return DEVICE_ID;
  try { DEVICE_ID = (await AsyncStorage.getItem('vibeloop.deviceId')) || ''; } catch {}
  if (!DEVICE_ID) { DEVICE_ID = 'dev-' + Array.from({ length: 24 }, () => Math.floor(Math.random() * 16).toString(16)).join(''); AsyncStorage.setItem('vibeloop.deviceId', DEVICE_ID).catch(() => {}); }
  return DEVICE_ID;
}
loadDeviceId();
/** Platform gates from the server: force-update (426) or maintenance (503). App root shows a blocking screen. */
import { busyWait } from './busyWait';
import { shouldRefresh, singleFlight, switchedSince, gateAfterRefresh, refreshPause, refreshRefused, deletingAt, keepRenewed, renewsSession, type RefreshOutcome } from './tokenRefresh';
export const useGate = create<{ kind: null | 'update' | 'maintenance' | 'suspended' | 'session' | 'region' | 'id_pending' | 'join_fee'; message: string }>(() => ({ kind: null, message: '' }));
/** CAT10K M028: short-lived private-chat unlock token (memory only, never stored). Sent as X-Private-Unlock. */
export const usePrivateUnlock = create<{ token: string | null; until: number }>(() => ({ token: null, until: 0 }));
onLeave(() => usePrivateUnlock.setState({ token: null, until: 0 }));   // one account's unlock is never sent as another's
/** EM-20-006 token rotation (server lane): on a 401, exchange the stored refresh token once (POST /auth/refresh) for a new
 *  access + refresh pair and retry. Concurrent 401s share one refresh (each refresh token works only once; replaying an
 *  old one ends the session on the server). A refused refresh signs the account out; a busy or broken server doesn't. Servers without /auth/refresh → no-op. */
const deletingHooks = new Set<(id: string, deleteAt: number) => unknown>();
/** The account is set to be deleted (asked on another phone, or done by the team): until when it may come back. What lives only on this phone goes after that day. */
export const onAccountDeleting = (f: (id: string, deleteAt: number) => unknown): (() => void) => { deletingHooks.add(f); return () => { deletingHooks.delete(f); }; };
const notBefore = new Map<string, number>();   // account → no renewal before this time
const renewals = new Map<string, Promise<RefreshOutcome>>();   // one at a time per account, whoever asks
const renew = (id: string) => { let p = renewals.get(id); if (!p) { p = renewNow(id).finally(() => { renewals.delete(id); }); renewals.set(id, p); } return p; };
export const refreshOutcome = singleFlight(async (): Promise<RefreshOutcome> => { const id = useSession.getState().activeId; return id ? renew(id) : { why: 'none' }; }, () => useSession.getState().activeId);   // per account: B never shares A's renewal
async function renewNow(activeId: string): Promise<RefreshOutcome> {
    const { apiUrl } = useSession.getState();
    const wait = (notBefore.get(activeId) ?? 0) - Date.now(); if (wait > 0 && wait <= 300_000) return { why: 'offline' };   // a clock set back doesn't hold it up for longer
    const rt = await secure.get('rt.' + activeId); if (!rt) return { why: 'none' };
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 20_000);   // a hung refresh would hang every caller
    try {
      const r = await fetch(apiUrl + '/auth/refresh', { method: 'POST', headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION }, body: JSON.stringify({ refreshToken: rt }), signal: ctl.signal });
      if (r.status === 404) return { why: 'none' };
      const d = await r.json().catch(() => ({}));
      if (refreshRefused(r.status, d)) { const until = deletingAt(d); if (until !== null) for (const f of deletingHooks) { try { await f(activeId, until); } catch { /* the sign-out goes on */ } } await forgetAccount(activeId); return { why: 'refused' }; }
      if (!r.ok || !d.token) { notBefore.set(activeId, Date.now() + refreshPause(r.status, r.headers.get('retry-after'))); return { why: 'offline' }; }
      notBefore.delete(activeId);
      await secure.set(activeId, d.token); if (d.refreshToken) await secure.set('rt.' + activeId, d.refreshToken);
      if (switchedSince(activeId, useSession.getState().activeId)) return { why: 'switched' };   // vibeloop3 M1: kept for the old account only; the new one is untouched
      useSession.setState({ token: d.token }); return { token: d.token as string };
    } catch { return { why: 'offline' }; } finally { clearTimeout(timer); }   // unreachable: keep the account, no sign-out
}
/** The new access token, or null (uploads use this). */
export const refreshAccess = (): Promise<string | null> => refreshOutcome().then(o => ('token' in o ? o.token : null));
/** A POST for any account on this phone, active or not. The answer's status; 0 = no answer; 401 = that account's sign-in is over. */
export async function postAs(id: string, path: string, body: unknown): Promise<number> {
  for (let again = false; ; again = true) {
    const token = await secure.get(id); if (!token) return 401;
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 12_000);
    try {
      const r = await fetch(useSession.getState().apiUrl + path, { method: 'POST', signal: ctl.signal, headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION, 'x-device-id': await loadDeviceId(), authorization: `Bearer ${token}` }, body: JSON.stringify(body) });
      if (r.status !== 401 || again) return r.status;
    } catch { return 0; } finally { clearTimeout(timer); }
    const o = await renew(id); if ('why' in o && o.why === 'offline') return 0; if ('why' in o && o.why !== 'switched') return 401;   // switched: renewed, for an account that isn't the active one
  }
}
/** The account changed while the request was on its way: its answer belongs to nobody on screen. status 0, so nothing treats it as the server's no. */
export const ACCOUNT_CHANGED = 'account_changed';
const changed = () => new ApiError(0, 'You switched accounts', undefined, { code: ACCOUNT_CHANGED });

/** Set by lib/appPin. While it holds an account, the server must first hide that person's locked chats from this session; nothing else is asked until it has. no: goes up then, and answers asked for before count no more. */
export const cover = { no: 0, holds: (_: string | null): boolean => false, clear: async (_: string | null): Promise<void> => {} };
/** Set by handy/live/speed (OFF). heard: a page reads this address. again: the line broke while reading; after how many milliseconds it is asked once more, or null. */
export const quick = { heard: (() => {}) as (path: string) => void, again: (() => null) as (asked: number) => number | null };
/** A read whose line broke (no answer at all, not a refusal) is asked once more after a short wait while the device says it is online: a train tunnel or a
 *  switch from Wi-Fi to mobile data should not leave a page empty when the next second works (27 Dec). The speed part (quick.again, OFF) may ask for more. */
export const ONCE_MORE_MS = 800;
export function onceMore(asked: number, online: boolean | undefined): number | null { return asked === 0 && online !== false ? ONCE_MORE_MS : null; }
/** vl1 13 Dec: a module's calls carry X-Module (ads: the server can refuse them while adsManagerApp is off). Never overrides the app's own headers. */
export const moduleCall = (mod: string) => <T = any>(method: string, path: string, body?: any, timeoutMs = 12000): Promise<T> => call<T>(method, path, body, timeoutMs, undefined, false, { 'x-module': mod });
export function call<T = any>(method: string, path: string, body?: any, timeoutMs = 12000, stepUp?: string, retried = false, extra?: Record<string, string>): Promise<T> {
  if (badPath(path)) return Promise.reject(new ApiError(404, 'This was not found. It may have been removed.'));   // an address built from a missing id never leaves the phone (it would reach a list, or another address)
  if (method !== 'GET') dropShared();   // any write clears the short shared-GET cache, so a screen never shows the old value after a change (vl8 13 Dec)
  const BB = require('./bootBundle'), acct = String(useSession.getState().activeId ?? '');   // bootstrapBundle (OFF): nothing held or awaited then
  if (method === 'GET') quick.heard(path); else BB.dropEarly();      // a write may change what was read ahead
  if (method === 'GET' && BB.wants(path, acct)) return reading(BB.takeAsync(path, acct).then((b: any) => (b.hit ? (b.v as T) : send<T>(method, path, body, timeoutMs, stepUp, retried, extra))));
  const p = send<T>(method, path, body, timeoutMs, stepUp, retried, extra); return method === 'GET' ? reading(p) : p;
}
async function send<T>(method: string, path: string, body?: any, timeoutMs = 12000, stepUp?: string, retried = false, extra?: Record<string, string>, asked = 0): Promise<T> {
  { const st = useSession.getState(); if (st.token && !/^\/(auth\/|app-config|me\/duress$)/.test(path) && cover.holds(st.activeId)) await cover.clear(st.activeId); }
  const { apiUrl, token, activeId: callerId } = useSession.getState(); const mine = scope(), part = cover.no; const gone = () => !!token && (!same(mine) || part !== cover.no);   // a sign-in (no token yet) is what changes the account
  const pu = usePrivateUnlock.getState(); const unlock = pu.token && pu.until > Date.now() ? pu.token : null;
  const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), timeoutMs); const t0 = Date.now();
  try {
    const r = await fetch(apiUrl + path, { method, signal: ctl.signal, headers: { ...(extra ?? {}), ...(process.env.EXPO_PUBLIC_STORE === 'play' ? { 'x-app-channel': 'play' } : {}), 'content-type': 'application/json', 'x-app-version': APP_VERSION, ...(Platform.OS !== 'web' || path.startsWith('/learn-route') ? { 'x-platform': Platform.OS } : {}) /* Learn Route opens for the app and the web apart, and asks which */, 'x-device-id': DEVICE_ID || (await loadDeviceId()), 'x-device-name': DEVICE_NAME, ...(stepUp ? { 'x-step-up': stepUp } : {}), ...(unlock ? { 'x-private-unlock': unlock } : {}), ...(token ? { authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
    try { require('../components/SystemStates').reportLatency(Date.now() - t0); require('./lowSignal').noteAnswer(Date.now() - t0, true); } catch {}
    const data = await readBody(r, method);
    if (r.ok && renewsSession(method, path)) await keepRenewed({ has: id => useSession.getState().accounts.some(a => a.id === id), active: () => useSession.getState().activeId, set: secure.set, use: t => useSession.setState({ token: t }) }, callerId, data);
    if (gone()) throw changed();
    if (r.ok) try { noteViews(data, callerId); } catch { /* never in the way of the answer */ }
    try { require('./configFresh').noteConfigVersion(r.headers.get('x-config-version'), path); } catch { /* never in the way of the answer */ }
    if (r.status === 423) { try { require('../../App').navRef?.navigate?.('PrivateUnlock'); } catch { /* not mounted yet */ } }  // locked private chat
    if (r.status === 426) useGate.setState({ kind: 'update', message: String(data.detail ?? 'Please update LoopVib') });
    else if (r.status === 503 && (r.headers.get('retry-after') || /maint/i.test(String(data.detail ?? '')))) useGate.setState({ kind: 'maintenance', message: String(data.detail ?? 'Down for maintenance') });
    // a sign-in refused for a suspended account says so on the sign-in screen: the account active on this phone may be another one
    else if (r.status === 403 && data.detail === 'Account suspended' && path.startsWith('/auth/')) data.detail = SUSPENDED_SIGN_IN;
    else if (r.status === 403 && data.detail === 'Account suspended') useGate.setState({ kind: 'suspended', message: '' });
    else if (r.status === 402 && data?.detail?.code === 'ads_plan') { try { require('../../App').navRef?.navigate?.('AdsPlan'); } catch { /* the Ads Manager app has no such page: the words say it */ } }
    else if (r.status === 403 && data?.code === 'id_pending') useGate.setState({ kind: 'id_pending', message: '' });   // R193: the account opens after its ID proof
    else if (r.status === 403 && data?.code === 'join_fee') useGate.setState({ kind: 'join_fee', message: '' });   // the account opens after its joining fee (JoinFee asks the server for the state)
    // EM-17-140 session expired: a signed-in call answered 401 (not a step-up, not the sign-in endpoints themselves)
    else if (r.status === 401 && token && data?.detail?.code !== 'step_up_required' && !/^\/(auth|login|otp)/.test(path) && retried) useGate.setState({ kind: 'session', message: 'You were signed out — please sign in again.' });
    // EM-17-145 region unavailable: the server refuses this area (451 Unavailable For Legal Reasons)
    else if (r.status === 451) useGate.setState({ kind: 'region', message: String(data.detail ?? "LoopVib isn't available in your region yet.") });
    else if (r.ok && useGate.getState().kind && useGate.getState().kind !== 'suspended') useGate.setState({ kind: null, message: '' });
    const no = readBlocked(r.status, data?.detail); if (no) useBlocked.setState({ b: no });   // R132 screen 60
    { const sw = r.status === 403 && asked < 9 ? r.headers?.get?.('x-raji-switch') : null, RS = sw ? require('./rajiSwitch') : null;      // the person's own RAJI switch is off: offered in one tap, then this goes on
      if (RS?.mayOffer({ method, path, status: 403, sw, who: callerId })) { clearTimeout(timer); const on = await RS.offer(sw, plainNames(plainError(String(data?.detail ?? ''))), callerId, require('./dialog').confirm, call, require('./config').t); if (gone()) throw changed(); if (on) return send<T>(method, path, body, timeoutMs, stepUp, retried, extra, 9); } }
    if (!r.ok && r.status === 403 && typeof data?.detail === 'string' && /guardian/i.test(data.detail)) { try { require('../../App').navRef?.navigate?.('GuardianConsent'); } catch { /* not mounted yet */ } }
    { const w = busyWait(method, r.status, data, asked); if (w !== null) { clearTimeout(timer); await new Promise(f => setTimeout(f, w)); if (gone()) throw changed(); return send<T>(method, path, body, timeoutMs, stepUp, retried, extra, asked + 1); } }   // the server is full for a moment
    if (shouldRefresh(r.status, !!token, retried, data?.detail?.code, path)) {
      const o = await refreshOutcome(); if ('token' in o) return call<T>(method, path, body, timeoutMs, stepUp, true, extra);
      if (gateAfterRefresh(o, callerId, useSession.getState().activeId)) useGate.setState({ kind: 'session', message: 'You were signed out — please sign in again.' });   // refresh failed; never over an account switched to meanwhile
      if (gone()) throw changed();   // the account changed meanwhile: this answer belongs to nobody on screen
      if ('why' in o && o.why === 'offline') throw new ApiError(0, "Can't reach the server right now. Try again in a moment.");   // like no connection: what waits to be sent keeps waiting
    }
    if (r.status === 401 && data?.detail?.code === 'step_up_required' && !stepUp) {  // #281: confirm it's you, then retry once
      const { requestStepUp } = require('../components/StepUpHost');
      const ways = Array.isArray(data.detail.methods) ? data.detail.methods : ['password'];      // none: nothing to ask, the server's message says what helps
      const tok = ways.length ? await requestStepUp(String(data.detail.scope), ways) : null;
      if (gone()) throw changed(); if (tok) return call<T>(method, path, body, timeoutMs, tok, false, extra);
      throw new ApiError(401, String(data.detail.message ?? "Confirm it's you to continue"), undefined, data);
    }
    if (!r.ok) { const ra = parseInt(r.headers.get('retry-after') ?? '', 10); throw new ApiError(r.status, withRef(r.status, plainNames(refusal(r.status, data.detail)), r.headers.get('x-request-id')), isFinite(ra) ? ra : (data.detail?.retryAfterSec ?? undefined), data); }
    // Paid to the company's own UPI ID (backend pay_direct): there is no payment page to open, so every way of buying ends on the one page with the QR and the UPI apps.
    const own = data?.payUrl === null ? data : data?.pay?.payUrl === null ? data.pay : null;      // a shop order and a lift carry the payment inside their own answer
    if (method === 'POST' && typeof own?.orderId === 'string' && !path.startsWith('/me/orders/') && !path.startsWith('/me/join/')) { try { require('./payResult').openPaymentResult(own.orderId); } catch { /* not mounted yet */ } }
    return data as T;
  } catch (e: any) {
    if (e instanceof ApiError) throw e; if (gone()) throw changed(); try { require('./lowSignal').noteAnswer(Date.now() - t0, false); } catch { /* never in the way of the answer */ }
    const w = method === 'GET' && e?.name !== 'AbortError' ? (quick.again(asked) ?? onceMore(asked, (globalThis as any).navigator?.onLine)) : null; if (w !== null) { clearTimeout(timer); await new Promise(f => setTimeout(f, w)); if (gone()) throw changed(); return send<T>(method, path, body, timeoutMs, stepUp, retried, extra, asked + 1); }
    throw new ApiError(0, e?.name === 'AbortError' ? 'Server did not respond' : "Can't reach LoopVib. Check your internet and try again.");
  } finally { clearTimeout(timer); }
}
