import { Platform } from 'react-native';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { safeStorage } from './safeStorage';
import { drop, noteIn, noteOut, settle, taken, withJournal } from './sessionJournal';
import { endUnused, markNewcomer } from './newcomer';
import { closeScreens } from './switching';
import { inTime } from './safeStorage';
import { moveTo, onLeave, outOfScope, same, scope } from './accountScope';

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
/** Everything that reads or writes one account's sign-in and then acts on it runs alone for that account: nothing slips between a check and a write. Not reentrant: nothing run
 *  inside may WAIT for another of these for the same account (leavers and the purge are not awaited, and must not be). */
const locks = new Map<string, Promise<unknown>>();
function alone<T>(id: string, fn: () => Promise<T>): Promise<T> {
  const p = (locks.get(id) ?? Promise.resolve()).then(fn, fn); const end = p.catch(() => {}); locks.set(id, end);
  end.then(() => { if (locks.get(id) === end) locks.delete(id); }); return p;
}
export type Account = { id: string; handle: string; name: string; hue: number };
type Session = { apiUrl: string; mode: 'none' | 'online' | 'demo'; module: 'social' | 'chat'; accounts: Account[]; activeId: string | null; email: string | null;
  token: string | null; lastSync: number | null; error: string | null;
  setApiUrl: (u: string) => void; setMode: (m: Session['mode']) => void; setModule: (m: Session['module']) => void };
/** The account list on disk is never replaced before it has been read. */
export const sessionDisk = safeStorage('vibeloop-session', raw => withJournal(raw, { alone, token: secure.get, clear: id => secure.set('rt.' + id, null), forget: async id => { await secure.set(id, null); await secure.set('rt.' + id, null); purgeOutbox?.(id); } }, () => sessionDisk.write()));
const sessionRaw = { ...sessionDisk.raw, setItem: async (k: string, v: string) => { const written = taken(); if (await sessionDisk.raw.setItem(k, v) && (!outboxIdle || await outboxIdle())) await written(); } };   // a sign-out is over only when its unsent messages are gone from the disk, too
const goneHere = new Set<string>();   // signed out before the list was read: not taken back from it
export const useSession = create<Session>()(persist(set => ({
  apiUrl: DEFAULT_URL, mode: 'none', module: 'social', accounts: [], activeId: null, email: null, token: null, lastSync: null, error: null,
  // Runtime server switching is dev-only: a release build ignores it, so nobody can be talked into sending codes/tokens elsewhere.
  setApiUrl: apiUrl => { if (__DEV__) set({ apiUrl: apiUrl.replace(/\/$/, '') }); }, setMode: mode => set({ mode }), setModule: module => set({ module }),
}), { name: 'vibeloop-session', storage: createJSONStorage<any>(() => sessionRaw), onRehydrateStorage: sessionDisk.onRehydrate, partialize: s => ({ apiUrl: s.apiUrl, mode: s.mode, module: s.module, accounts: s.accounts, activeId: s.activeId, email: s.email, lastSync: s.lastSync }) as any,
  merge: (p0: any, cur) => {
    const p = p0 && goneHere.size ? { ...p0, accounts: (p0.accounts ?? []).filter((a: Account) => !goneHere.has(a.id)), ...(goneHere.has(p0.activeId) ? { activeId: null, mode: 'none' } : {}) } : p0;
    // Someone signed in while the stored session was still being read: they stay active; the stored accounts are added to the list.
    if (cur.token && cur.activeId) return { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }), activeId: cur.activeId, token: cur.token, mode: cur.mode, email: cur.email, accounts: [...(p?.accounts ?? []).filter((a: Account) => !cur.accounts.some(c => c.id === a.id)), ...cur.accounts] };   // the limit is for adding: nobody is dropped here, with a token left behind
    let out = cur; moveTo(p?.activeId ?? cur.activeId, () => { out = { ...cur, ...(p ?? {}), ...(__DEV__ ? {} : { apiUrl: DEFAULT_URL }) }; }); return out; } }));
sessionDisk.attach(useSession as any);

export const online = () => useSession.getState().mode === 'online' && !!useSession.getState().token;
/** Load the active account's token from secure storage (tokens never go to AsyncStorage). */
export async function loadToken() { const id = useSession.getState().activeId; if (!id) return null; return alone(id, async () => { const t = await secure.get(id); if (useSession.getState().activeId === id) useSession.setState({ token: t }); return t; }); }
/** How often this account was signed in on this phone since the app started: a sign-out that was started before a new sign-in must not end that one. */
const signIns = new Map<string, number>();
export const SIGN_IN_MS = { ms: 5_000 };
export const signInOf = (id: string) => signIns.get(id) ?? 0;
/** What the vault's own keys are read with (not `secure`, that is for tokens). */
const readSecure = async (k: string): Promise<string | null> => (Platform.OS === 'web' ? (globalThis as any).localStorage?.getItem(k) ?? null : SecureStore.getItemAsync(k));
export const saveAccountToken = (acc: Account, t: string, refresh?: string | null): Promise<void> => alone(acc.id, async () => {
  const before = useSession.getState();
  if (!before.accounts.some(a => a.id === acc.id) && before.accounts.length >= MAX_ACCOUNTS) throw new ApiError(0, `You can keep up to ${MAX_ACCOUNTS} accounts on this device. Remove one first.`);
  let rec: string;
  try {
    if (!before.accounts.some(a => a.id === acc.id)) await inTime(markNewcomer(AsyncStorage, readSecure, acc.id), SIGN_IN_MS.ms);   // before anything of the sign-in is stored; never removed
    rec = await noteIn(acc);
  } catch (e: any) {
    endUnused(before.apiUrl, t);
    throw new ApiError(0, /^This phone/.test(e?.message ?? '') ? e.message : 'Your phone’s storage isn’t answering. Please restart the app and try again.');
  }
  goneHere.delete(acc.id);
  try {
    await secure.set('rt.' + acc.id, refresh || null);  // EM-20-006: one-time refresh token, kept with the access token; only once the account has a place. None: the one of the sign-in before isn't this one's
    await secure.set(acc.id, t);
  } catch (e) { drop(rec); endUnused(before.apiUrl, t); throw e; }
  const on = useSession.getState().activeId; if (on && on !== acc.id) await closeScreens('add');
  signIns.set(acc.id, signInOf(acc.id) + 1);
  const s = useSession.getState(); const exists = s.accounts.some(a => a.id === acc.id);
  settle(rec);
  moveTo(acc.id, () => useSession.setState({ accounts: exists ? s.accounts.map(a => (a.id === acc.id ? acc : a)) : [...s.accounts, acc], activeId: acc.id, token: t, mode: 'online' }));
});
export const activateAccount = (id: string): Promise<void> => alone(id, async () => {
  const read = async () => { const t = await secure.get(id); if (!t) throw new ApiError(401, 'Session expired for this account — sign in again'); return t; };
  await read();   // before anything is closed: a switch that can't work changes nothing
  const on = useSession.getState().activeId; if (on && on !== id) await closeScreens('home');
  const t = await read(); moveTo(id, () => useSession.setState({ activeId: id, token: t, mode: 'online' }));
});
let outboxIdle: (() => Promise<boolean>) | undefined;
export const registerOutboxIdle = (fn: () => Promise<boolean>) => { outboxIdle = fn; };
/** Set by the outbox module (avoids an import cycle): drop a removed account's unsent items (message bodies, file uris) from the device. */
let purgeOutbox: ((account: string) => void) | undefined;
export const registerOutboxPurge = (fn: (account: string) => void) => { purgeOutbox = fn; };
/** signIn: only when it is still that sign-in (asked inside the lock: a new sign-in that was under way is not ended by an older sign-out). */
export const forgetAccount = (id: string, signIn?: number): Promise<void> => alone(id, async () => { if (signIn === undefined || signInOf(id) === signIn) await forget(id); });
async function forget(id: string) {
  if (useSession.getState().activeId === id) await closeScreens('out');
  if (!sessionDisk.ready()) goneHere.add(id);
  const rec = await secure.get(id).then(t => noteOut(id, t)).catch(() => null);   // can't be written: signed out all the same
  await secure.set(id, null); await secure.set('rt.' + id, null); purgeOutbox?.(id); const s = useSession.getState(); const rest = s.accounts.filter(a => a.id !== id);
  settle(rec);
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
const refreshing = new Map<string, Promise<string | null>>();   // one per sign-in, until it ends by itself
/** The account changed while the request was on its way: its answer belongs to nobody on screen. status 0, so nothing treats it as the server's no. */
export const ACCOUNT_CHANGED = 'account_changed';
/** done: the server had answered yes. */
export const accountChanged = (done = false) => new ApiError(0, 'You switched accounts', undefined, { code: ACCOUNT_CHANGED, done });
export const isAccountChanged = (e: any): boolean => e instanceof ApiError && e.body?.code === ACCOUNT_CHANGED;
onLeave(() => { if (useGate.getState().kind === 'suspended') useGate.setState({ kind: null, message: '' }); });   // that account's, not the next one's
export async function refreshAccess(): Promise<string | null> {
  const { apiUrl, activeId } = useSession.getState();
  if (!activeId) return null;
  const of = `${signInOf(activeId)}.${activeId}`; const running = refreshing.get(of); if (running) return running;   // never another account's, or another sign-in's
  const p = (async () => {
    const [rt, had] = await alone(activeId, async () => [await secure.get('rt.' + activeId), await secure.get(activeId)] as const); if (!rt || !had) return null;   // a code without an access token is a removal that was cut off
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 20_000);   // a hung refresh would hang every caller
    try {
      const r = await fetch(apiUrl + '/auth/refresh', { method: 'POST', headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION }, body: JSON.stringify({ refreshToken: rt }), signal: ctl.signal });
      if (r.status === 404) return null;
      const d = await r.json().catch(() => ({}));
      return await alone(activeId, async () => {
        // Signed out, or in again, while this was on its way: a yes isn't stored and a no ends nothing, both are about a sign-in that is over here.
        const now = await secure.get(activeId);
        if (now !== had || (await secure.get('rt.' + activeId)) !== rt) { if (!now && r.ok && typeof d.token === 'string') endUnused(apiUrl, d.token); return now === had ? null : now; }   // nobody holds it: ended on the server, one try (a sign-out may not have reached it)
        if (!r.ok || !d.token) { await forget(activeId); return null; }
        if (d.refreshToken) await secure.set('rt.' + activeId, d.refreshToken);   // first: using the new pair tells the server the old code is done
        await secure.set(activeId, d.token);
        if (useSession.getState().activeId === activeId) useSession.setState({ token: d.token });   // else it is only kept for when that account is active again
        return d.token as string;
      });
    } catch { return null; } finally { clearTimeout(timer); }
  })();
  refreshing.set(of, p);
  try { return await p; } finally { if (refreshing.get(of) === p) refreshing.delete(of); }
}

/** The server has ended every sign-in of this account and gave this phone a new one. The answer came after a switch: it is kept for that account, else the
 *  person would be signed out of it. Only when what is stored is still the one that asked;
 *  else (signed out or in again here meanwhile) nothing is stored and the new session is ended, so none stays open that no phone holds. */
const NEW_SIGN_IN = '/me/email/change/confirm';
async function keepSignIn(apiUrl: string, id: string | null, asked: string | null, d: any) {
  if (!id || typeof d?.token !== 'string') return;
  await alone(id, async () => {
  if ((await secure.get(id)) !== asked) return endUnused(apiUrl, d.token);
  if (d.refreshToken) await secure.set('rt.' + id, d.refreshToken);
  await secure.set(id, d.token); if (useSession.getState().activeId === id) useSession.setState({ token: d.token });
  });
}

export async function call<T = any>(method: string, path: string, body?: any, timeoutMs = 12000, stepUp?: string, retried = false): Promise<T> {
  if (outOfScope()) throw accountChanged();
  const { apiUrl, token } = useSession.getState(); const mine = scope(); const gone = () => !!token && !same(mine);   // a sign-in (no token yet) is what changes the account
  const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), timeoutMs); const t0 = Date.now();
  try {
    const r = await fetch(apiUrl + path, { method, signal: ctl.signal, headers: { 'content-type': 'application/json', 'x-app-version': APP_VERSION, 'x-device-id': DEVICE_ID || (await loadDeviceId()), 'x-device-name': DEVICE_NAME, ...(stepUp ? { 'x-step-up': stepUp } : {}), ...(token ? { authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
    try { require('../components/SystemStates').reportLatency(Date.now() - t0); } catch {}
    const data = await r.json().catch(() => ({})); if (gone()) { if (r.ok && path === NEW_SIGN_IN) await keepSignIn(apiUrl, mine.account, token, data); throw accountChanged(r.ok); }
    if (r.status === 426) useGate.setState({ kind: 'update', message: String(data.detail ?? 'Please update VibeLoop') });
    else if (r.status === 503 && (r.headers.get('retry-after') || /maint/i.test(String(data.detail ?? '')))) useGate.setState({ kind: 'maintenance', message: String(data.detail ?? 'Down for maintenance') });
    else if (r.status === 403 && data.detail === 'Account suspended') useGate.setState({ kind: 'suspended', message: '' });
    // EM-17-140 session expired: a signed-in call answered 401 (not a step-up, not the sign-in endpoints themselves)
    else if (r.status === 401 && token && data?.detail?.code !== 'step_up_required' && !/^\/(auth|login|otp)/.test(path)) useGate.setState({ kind: 'session', message: 'You were signed out — please sign in again.' });
    // EM-17-145 region unavailable: the server refuses this area (451 Unavailable For Legal Reasons)
    else if (r.status === 451) useGate.setState({ kind: 'region', message: String(data.detail ?? "VibeLoop isn't available in your region yet.") });
    else if (r.ok && useGate.getState().kind && useGate.getState().kind !== 'suspended') useGate.setState({ kind: null, message: '' });
    if (!r.ok && r.status === 403 && typeof data?.detail === 'string' && /guardian/i.test(data.detail)) { try { require('../../App').navRef?.navigate?.('GuardianConsent'); } catch { /* not mounted yet */ } }
    if (r.status === 401 && token && !retried && data?.detail?.code !== 'step_up_required' && !path.startsWith('/auth/')) {
      const fresh = await refreshAccess(); if (gone()) throw accountChanged(); if (fresh) return call<T>(method, path, body, timeoutMs, stepUp, true);
    }
    if (r.status === 401 && data?.detail?.code === 'step_up_required' && !stepUp) {  // #281: confirm it's you, then retry once
      const { requestStepUp } = require('../components/StepUpHost');
      const tok = await requestStepUp(String(data.detail.scope), Array.isArray(data.detail.methods) ? data.detail.methods : ['password']);
      if (gone()) throw accountChanged(); if (tok) return call<T>(method, path, body, timeoutMs, tok);
      throw new ApiError(401, String(data.detail.message ?? "Confirm it's you to continue"), undefined, data);
    }
    if (!r.ok) { const ra = parseInt(r.headers.get('retry-after') ?? '', 10); throw new ApiError(r.status, typeof data.detail === 'string' ? data.detail : `Request failed (${r.status})`, isFinite(ra) ? ra : undefined, data); }
    return data as T;
  } catch (e: any) {
    if (e instanceof ApiError) throw e; if (gone()) throw accountChanged();
    throw new ApiError(0, e?.name === 'AbortError' ? 'Server did not respond' : `Can't reach server at ${apiUrl}`);
  } finally { clearTimeout(timer); }
}
