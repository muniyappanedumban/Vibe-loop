import { Platform } from 'react-native';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { moveTo, same, scope } from './accountScope';
import { renewAnswer } from './renewAnswer';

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
type Session = { apiUrl: string; mode: 'none' | 'online' | 'demo'; module: 'social' | 'chat'; accounts: Account[]; activeId: string | null; email: string | null;
  token: string | null; lastSync: number | null; error: string | null;
  setApiUrl: (u: string) => void; setMode: (m: Session['mode']) => void; setModule: (m: Session['module']) => void };
export const useSession = create<Session>()(persist(set => ({
  apiUrl: DEFAULT_URL, mode: 'none', module: 'social', accounts: [], activeId: null, email: null, token: null, lastSync: null, error: null,
  // Runtime server switching is dev-only: a release build ignores it, so nobody can be talked into sending codes/tokens elsewhere.
  setApiUrl: apiUrl => { if (__DEV__) set({ apiUrl: apiUrl.replace(/\/$/, '') }); }, setMode: mode => set({ mode }), setModule: module => set({ module }),
}), { name: 'vibeloop-session', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ apiUrl: s.apiUrl, mode: s.mode, module: s.module, accounts: s.accounts, activeId: s.activeId, email: s.email, lastSync: s.lastSync }) as any,
  merge: (p: any, cur) => {
    // Someone signed in while the stored session was still being read: they stay active; the stored accounts are added to the list.
    if (cur.token && cur.activeId) return { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }), activeId: cur.activeId, token: cur.token, mode: cur.mode, email: cur.email, accounts: [...(p?.accounts ?? []).filter((a: Account) => !cur.accounts.some(c => c.id === a.id)), ...cur.accounts] };   // the limit is for adding: nobody is dropped here, with a token left behind
    let out = cur; moveTo(p?.activeId ?? cur.activeId, () => { out = { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }) }; }); return out; } }));

export const online = () => useSession.getState().mode === 'online' && !!useSession.getState().token;
/** Everything that reads or writes one account's sign-in and then acts on it runs alone for that account: nothing slips between a check and a delete. Not reentrant: nothing run
 *  inside may WAIT for another of these for the same account (leavers and the purge are not awaited, and must not be). */
const locks = new Map<string, Promise<unknown>>();
function alone<T>(id: string, fn: () => Promise<T>): Promise<T> {
  const p = (locks.get(id) ?? Promise.resolve()).then(fn, fn); const end = p.catch(() => {}); locks.set(id, end);
  end.then(() => { if (locks.get(id) === end) locks.delete(id); }); return p;
}
/** Load the active account's token from secure storage (tokens never go to AsyncStorage). */
export async function loadToken() { const id = useSession.getState().activeId; if (!id) return null; return alone(id, async () => { const t = await secure.get(id); if (useSession.getState().activeId === id) useSession.setState({ token: t }); return t; }); }
export async function saveAccountToken(acc: Account, t: string, refresh?: string | null) {
  return alone(acc.id, async () => {
  const before = useSession.getState();
  if (!before.accounts.some(a => a.id === acc.id) && before.accounts.length >= MAX_ACCOUNTS) throw new ApiError(0, `You can keep up to ${MAX_ACCOUNTS} accounts on this device. Remove one first.`);
  await secure.set('rt.' + acc.id, refresh || null);  // EM-20-006: one-time refresh token, kept with the access token; only once the account has a place. None: the one of the sign-in before isn't this one's
  await secure.set(acc.id, t);
  const s = useSession.getState(); const exists = s.accounts.some(a => a.id === acc.id);
  moveTo(acc.id, () => useSession.setState({ accounts: exists ? s.accounts.map(a => (a.id === acc.id ? acc : a)) : [...s.accounts, acc], activeId: acc.id, token: t, mode: 'online' }));
  });
}
export async function activateAccount(id: string) { return alone(id, async () => { const t = await secure.get(id); if (!t) throw new ApiError(401, 'Session expired for this account — sign in again'); moveTo(id, () => useSession.setState({ activeId: id, token: t, mode: 'online' })); }); }
/** Set by the outbox module (avoids an import cycle): drop a removed account's unsent items (message bodies, file uris) from the device. */
let purgeOutbox: ((account: string) => void) | undefined;
export const registerOutboxPurge = (fn: (account: string) => void) => { purgeOutbox = fn; };
export async function forgetAccount(id: string) { return alone(id, () => forget(id)); }
async function forget(id: string) {
  await secure.set(id, null); await secure.set('rt.' + id, null); purgeOutbox?.(id); const s = useSession.getState(); const rest = s.accounts.filter(a => a.id !== id);
  const out = () => useSession.setState({ accounts: rest, ...(s.activeId === id ? { activeId: null, token: null, mode: 'none' as const } : {}) });
  s.activeId === id ? moveTo(null, out) : out();
}
/** @deprecated single-account helper kept for the password path */
export async function saveToken(t: string | null) { useSession.setState({ token: t }); }

export class ApiError extends Error { constructor(public status: number, msg: string, public retryAfter?: number, public body?: any) { super(msg); } }
export const APP_VERSION = '1.0.0';
/** Stable random id for this install (sent as x-device-id so the server can list devices and spot new ones). */
let DEVICE_ID = '';
// HTTP header values must be plain ASCII (Android's OkHttp rejects anything else), so strip the rest.
const DEVICE_NAME = (Platform.OS === 'android' ? `${(Platform as any).constants?.Model ?? 'Android phone'} (Android ${Platform.Version})` : Platform.OS === 'ios' ? `iPhone (iOS ${Platform.Version})` : 'Web browser').replace(/[^\x20-\x7E]/g, '').slice(0, 120);
export async function loadDeviceId() {
  if (DEVICE_ID) return DEVICE_ID;
  try { DEVICE_ID = (await AsyncStorage.getItem('vibeloop.deviceId')) || ''; } catch {}
  if (!DEVICE_ID) { DEVICE_ID = 'dev-' + Array.from({ length: 24 }, () => Math.floor(Math.random() * 16).toString(16)).join(''); AsyncStorage.setItem('vibeloop.deviceId', DEVICE_ID).catch(() => {}); }
  return DEVICE_ID;
}
loadDeviceId();
/** Platform gates from the server: force-update (426) or maintenance (503). App root shows a blocking screen. */
export const useGate = create<{ kind: null | 'update' | 'maintenance' | 'suspended' | 'session' | 'region'; message: string }>(() => ({ kind: null, message: '' }));
/** EM-20-006 token rotation (dendo-01): on a 401, exchange the stored refresh token once (POST /auth/refresh) for a new
 *  access + refresh pair and retry. Concurrent 401s share one refresh (each refresh token works only once; replaying an
 *  old one ends the session on the server). A failed refresh signs the account out. Servers without /auth/refresh → no-op. */
/** found: not a new token, one that was already here. If it is refused too, that says nothing about the sign-in: later, the next request renews. */
export type Renewal = { token: string; found?: boolean } | 'refused' | 'later' | 'none';
const refreshing = new Map<string, Promise<Renewal>>();   // one per account, until it ends by itself: a refresh token works once
/** The account changed while the request was on its way: its answer belongs to nobody on screen. status 0, so nothing treats it as the server's no. */
export const ACCOUNT_CHANGED = 'account_changed', RENEW_LATER = 'renew_later';
const SIGNED_OUT = 'You were signed out — please sign in again.';
const changed = () => new ApiError(0, 'You switched accounts', undefined, { code: ACCOUNT_CHANGED });
/** 'refused': our server's own no, the account is signed out. 'later': nobody could answer that now, the sign-in and the unsent messages stay.
 *  'none': nothing to renew with: that sign-in came without a refresh token. */
async function renew(): Promise<Renewal> {
  const { apiUrl, activeId } = useSession.getState();
  if (!activeId) return 'none';
  const running = refreshing.get(activeId); if (running) return running;   // also after A → B → A; never another account's
  const p = (async (): Promise<Renewal> => {
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 20_000);   // a hung refresh would hang every caller
    try {
      const [rt, had] = await alone(activeId, async () => [await secure.get('rt.' + activeId), await secure.get(activeId)] as const); if (!rt || !had) return 'none';   // a code without an access token is a removal that was cut off: never bring that account back by itself
      const r = await fetch(apiUrl + '/auth/refresh', { method: 'POST', headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION }, body: JSON.stringify({ refreshToken: rt }), signal: ctl.signal });
      const got = renewAnswer(r.status, await r.json().catch(() => null));
      if (got === 'later') return got;
      return await alone(activeId, async (): Promise<Renewal> => {
      // Signed out, or signed in again, while this was on its way: its answer belongs to a session that is over here.
      // Also when that answer is a no: it is about the old one, and must not delete the new one and what it hasn't sent.
      const now = await secure.get(activeId);
      if ((await secure.get('rt.' + activeId)) !== rt || now !== had) {
        if (!now || now === had) return 'later';   // the token that has just been refused: the next try renews with the code that is here now
        if (useSession.getState().activeId === activeId) useSession.setState({ token: now });
        return { token: now, found: true };
      }
      if (got === 'refused') { await forget(activeId); return got; }
      // The new refresh token is stored BEFORE anything of the new pair is used: using it tells the server the old one is done. If it can't be
      // stored, the old one stays and the next try gets the same pair. An access token that can't be stored is renewed after the next start.
      if (got.refreshToken) await secure.set('rt.' + activeId, got.refreshToken);
      await secure.set(activeId, got.token).catch(() => {});
      if (useSession.getState().activeId === activeId) useSession.setState({ token: got.token });   // else it is only kept for when that account is active again
      return { token: got.token };
      });
    } catch { return 'later'; } finally { clearTimeout(timer); }
  })();
  refreshing.set(activeId, p);
  try { return await p; } finally { if (refreshing.get(activeId) === p) refreshing.delete(activeId); }
}
/** How long anyone waits for a renewal. The phone's secure storage can hang; the renewal itself is never stopped or started twice, they just stop waiting. */
export const RENEW_WAIT = { ms: 30_000 };
async function renewal(): Promise<Renewal> {
  let t: any; const late = new Promise<Renewal>(r => { t = setTimeout(() => r('later'), RENEW_WAIT.ms); });
  try { return await Promise.race([renew(), late]); } finally { clearTimeout(t); }
}
/** `sent`: the token that was refused. A newer one that is already here is used first. */
export async function refreshAccess(sent?: string | null): Promise<Renewal> { const t = useSession.getState().token; return sent && t && t !== sent ? { token: t, found: true } : renewal(); }

export async function call<T = any>(method: string, path: string, body?: any, timeoutMs = 12000, stepUp?: string, retried: false | 'renewed' | 'newer' = false): Promise<T> {
  const { apiUrl, token } = useSession.getState(); const mine = scope(); const gone = () => !!token && !same(mine);   // a sign-in (no token yet) is what changes the account
  const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), timeoutMs); const t0 = Date.now();
  try {
    const r = await fetch(apiUrl + path, { method, signal: ctl.signal, headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION, 'x-device-id': DEVICE_ID || (await loadDeviceId()), 'x-device-name': DEVICE_NAME, ...(stepUp ? { 'x-step-up': stepUp } : {}), ...(token ? { authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
    try { require('../components/SystemStates').reportLatency(Date.now() - t0); } catch {}
    const data = await r.json().catch(() => ({})); if (gone()) throw changed();
    if (r.status === 426) useGate.setState({ kind: 'update', message: String(data.detail ?? 'Please update VibeLoop') });
    else if (r.status === 503 && (r.headers.get('retry-after') || /maint/i.test(String(data.detail ?? '')))) useGate.setState({ kind: 'maintenance', message: String(data.detail ?? 'Down for maintenance') });
    else if (r.status === 403 && data.detail === 'Account suspended') useGate.setState({ kind: 'suspended', message: '' });
    // EM-17-145 region unavailable: the server refuses this area (451 Unavailable For Legal Reasons)
    else if (r.status === 451) useGate.setState({ kind: 'region', message: String(data.detail ?? "VibeLoop isn't available in your region yet.") });
    else if (r.ok && useGate.getState().kind && useGate.getState().kind !== 'suspended') useGate.setState({ kind: null, message: '' });
    if (!r.ok && r.status === 403 && typeof data?.detail === 'string' && /guardian/i.test(data.detail)) { try { require('../../App').navRef?.navigate?.('GuardianConsent'); } catch { /* not mounted yet */ } }
    const ours = r.status === 401 && token && data?.detail?.code !== 'step_up_required';
    const later = () => new ApiError(0, 'Your sign-in could not be renewed right now. It is tried again by itself.', undefined, { code: RENEW_LATER });   // not a sign-out: what was being sent stays queued
    if (ours && retried === 'newer') throw later();   // that one is over too: the next request renews it
    if (ours && !retried && !path.startsWith('/auth/')) {
      const newer = useSession.getState().token; if (newer && newer !== token) return call<T>(method, path, body, timeoutMs, stepUp, 'newer');   // renewed while this was on its way
      const was = useSession.getState().activeId; const got = await renewal();
      if (got === 'refused' && !useSession.getState().activeId && was) { useGate.setState({ kind: 'session', message: SIGNED_OUT }); throw new ApiError(401, SIGNED_OUT); }   // nobody else took over meanwhile
      if (gone()) throw changed();
      if (typeof got !== 'string') return call<T>(method, path, body, timeoutMs, stepUp, got.found ? 'newer' : 'renewed');
      if (got === 'later') throw later();
    }
    // EM-17-140 session expired: a signed-in call answered 401 (not a step-up, not the sign-in endpoints themselves) and it can't be renewed
    if (ours && !/^\/(auth|login|otp)/.test(path)) useGate.setState({ kind: 'session', message: SIGNED_OUT });
    if (r.status === 401 && data?.detail?.code === 'step_up_required' && !stepUp) {  // #281: confirm it's you, then retry once
      const { requestStepUp } = require('../components/StepUpHost');
      const tok = await requestStepUp(String(data.detail.scope), Array.isArray(data.detail.methods) ? data.detail.methods : ['password']);
      if (gone()) throw changed(); if (tok) return call<T>(method, path, body, timeoutMs, tok);
      throw new ApiError(401, String(data.detail.message ?? "Confirm it's you to continue"), undefined, data);
    }
    if (!r.ok) { const ra = parseInt(r.headers.get('retry-after') ?? '', 10); throw new ApiError(r.status, typeof data.detail === 'string' ? data.detail : `Request failed (${r.status})`, isFinite(ra) ? ra : undefined, data); }
    return data as T;
  } catch (e: any) {
    if (e instanceof ApiError) throw e; if (gone()) throw changed();
    throw new ApiError(0, e?.name === 'AbortError' ? 'Server did not respond' : `Can't reach server at ${apiUrl}`);
  } finally { clearTimeout(timer); }
}
