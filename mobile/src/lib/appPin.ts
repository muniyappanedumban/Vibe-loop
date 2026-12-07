// App PIN (features.duressPin, OFF): app lock with a PIN of its own instead of the phone's unlock, and a second PIN that opens the app without the chats
// that have Vibe Lock. The PINs never leave the phone. With the second PIN: 1. it is noted on the phone, 2. the saved chats are removed from the phone
// (the server has them), 3. nothing of the account is loaded until the server hides those chats from this session (api.cover). So it holds without internet too.
import { AppState, Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';
import nacl from 'tweetnacl';
import { decodeBase64, encodeBase64 } from 'tweetnacl-util';
import { create } from 'zustand';
import { ApiError, call, cover, postAs, useSession } from './api';
import { count, NONE, pass, readTries, say, type Tries } from './pinLimit';
import { changed, lockedIn, readPins, waitsFor, which, type As, type Pins } from './appPinRules';

const PINS = 'vl.appPin', TRIES = 'vl.appPin.tries', HOLD = 'vl.appPin.hold'; const web = Platform.OS === 'web';
export const useAppPin = create<{ ready: boolean; pins: Pins | null }>(() => ({ ready: web, pins: null }));
let held: string[] = [], at = 0, tries: Tries = NONE;
const saveHold = () => (held.length ? SecureStore.setItemAsync(HOLD, JSON.stringify({ held })) : SecureStore.deleteItemAsync(HOLD));
const parse = (t: string | null) => { try { return JSON.parse(t ?? 'null'); } catch { return undefined; } };
let reading: Promise<void> | null = null;
/** The phone's secure storage, read once. It can refuse (a phone that is still locked): the app stays closed and it is read again. Never "no PIN". */
export const ensure = (): Promise<void> => (useAppPin.getState().ready ? Promise.resolve() : (reading ??= (async () => {
  const [p, t, h] = await Promise.all([PINS, TRIES, HOLD].map(k => SecureStore.getItemAsync(k)));
  const v = parse(h); held = v === null ? [] : Array.isArray(v?.held) ? v.held : useSession.getState().accounts.map(a => a.id);
  tries = t === null ? NONE : readTries(parse(t) ?? {}); at = performance.now(); useAppPin.setState({ ready: true, pins: readPins(p) }); hideAll();
})().finally(() => { reading = null; })));
if (!web) { ensure().catch(() => {}); AppState.addEventListener('change', s => { if (s === 'active') ensure().catch(() => {}); }); }

const sending = new Map<string, Promise<number>>();   // by account: one account's answer says nothing about another
cover.holds = id => !useAppPin.getState().ready || (!!id && held.includes(id));
cover.clear = async id => {
  await ensure().catch(() => { throw new ApiError(0, "This phone's secure storage can't be read right now. Try again."); });
  if (!id || !held.includes(id)) return;
  let p = sending.get(id); if (!p) { p = postAs(id, '/me/duress', { here: true }).finally(() => { sending.delete(id); }); sending.set(id, p); }
  const st = await p; if (st === 200 || st === 401) return letGo(id);      // 401: that sign-in is over, and the next call says so
  throw st === 409 ? new ApiError(409, 'Sign in again') : new ApiError(0, "Can't reach the server right now. Try again in a moment.");
};
let later: ReturnType<typeof setTimeout> | undefined;
/** Every account on the phone, not only the active one: notifications come for all of them. Again every 15 seconds until the server has answered for each;
 *  only when all that are left must sign in again (409, asking changes nothing) every 5 minutes. Without internet it stays at 15 seconds. */
function hideAll() {
  clearTimeout(later); if (!held.length) return;
  const next = (ms: number) => { clearTimeout(later); later = setTimeout(hideAll, ms); };
  next(15_000); const mine = later;      // an older round's answer changes nothing
  Promise.all(held.map(id => cover.clear(id).then(() => true, e => e?.status === 409))).then(a => { if (later === mine && held.length && a.every(Boolean)) next(300_000); }).catch(() => {});
}
async function letGo(id?: string) { held = id ? held.filter(x => x !== id) : []; await saveHold(); }
/** A full sign-in is a new session: it shows everything again. */
export const signedInAgain = async (id: string) => { await ensure().catch(() => {}); if (held.includes(id)) await letGo(id); };

const hash = async (pin: string, p: { salt: string; rounds: number }) => encodeBase64(await require('../chat/backup').deriveKey(pin, decodeBase64(p.salt), p.rounds));
const now = () => { const n = performance.now(); tries = pass(tries, n - at); at = n; return tries; };
const saveTries = () => SecureStore.setItemAsync(TRIES, JSON.stringify(tries));
/** Which PIN is it? Counted before the check, so closing the app saves nothing; a right one is taken off the count again. */
export async function check(pin: string): Promise<{ as: As } | { error: string }> {
  const p = useAppPin.getState().pins; if (!p) return { as: 'own' };
  if (now().wait > 0) return { error: `Too many wrong PINs. Try again in ${say(tries.wait)}.` };
  const before = tries; tries = count(tries); await saveTries();
  const as = which(p, await hash(pin, p)); if (!as) return { error: tries.wait > 0 ? `Wrong PIN. Try again in ${say(now().wait)}.` : 'Wrong PIN' };
  now(); tries = { ...before, run: tries.run }; await saveTries(); return { as };
}
export async function save(old: As, pin: string, second: string, out: boolean) {
  const was = useAppPin.getState().pins; out = out && !!second;
  if (out || was?.signOut) await call('PUT', '/me/duress-pin', { signOutOthers: out });   // only this choice is kept on the server; choosing it needs a sign-in of the last 10 minutes
  const k = old === 'second' && was ? was : { salt: encodeBase64(nacl.randomBytes(16)), rounds: await require('../chat/vault').rounds() };
  const n = changed(was, old, { salt: k.salt, rounds: k.rounds, pin: await hash(pin, k), ...(second ? { second: await hash(second, k), signOut: out } : {}) });
  await SecureStore.setItemAsync(PINS, JSON.stringify(n)); useAppPin.setState({ pins: n });
}
export async function remove() {
  if (useAppPin.getState().pins?.signOut) await call('PUT', '/me/duress-pin', { signOutOthers: false });
  await wipe();
}
async function wipe() { await SecureStore.deleteItemAsync(PINS); await SecureStore.deleteItemAsync(TRIES); tries = NONE; useAppPin.setState({ pins: null }); }

/** Before the lock opens. */
export async function opened(as: As) {
  if (as === 'own') { if (held.length) await letGo(); return; }
  const ids = useSession.getState().accounts.map(a => a.id); held = ids; await saveHold(); cover.no++;   // answers still on their way count no more
  require('./realtime').disconnectRealtime(); hideAll();
  const { chat, useChat, cacheKey } = require('../chat/useChat'); const { useOutbox, discard } = require('./outbox');
  const saved: (string | null)[] = []; for (const id of ids) saved.push(await AsyncStorage.getItem(cacheKey(id)));
  const locked = [...saved.flatMap(lockedIn), ...useChat.getState().convs.filter((c: any) => c.locked).map((c: any) => c.id)];
  chat.reset(); await AsyncStorage.multiRemove(ids.map(cacheKey));
  for (const i of [...useOutbox.getState().items]) if (waitsFor(i.path, locked)) discard(i.id);
  require('../store/useStore').useStore.setState({ notices: [] }); require('../store/useSocial').useSocial.setState({ chats: [] });
  await Notifications.dismissAllNotificationsAsync().catch(() => {});
  const { navRef } = require('../../App'); if (navRef.isReady()) navRef.reset({ index: 0, routes: [{ name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' }] });
  setTimeout(() => { require('./sync').refresh(); chat.loadAll().catch(() => {}); }, 0);
}
/** Forgotten: every account on this phone is signed out, then the PIN goes. */
export async function forgot() {
  if (useAppPin.getState().pins?.signOut) await call('PUT', '/me/duress-pin', { signOutOthers: false }).catch(() => {});
  const { signOut: out } = require('./sync'); for (let i = 0; i < 10 && useSession.getState().activeId; i++) await out();
  if (useSession.getState().activeId) throw new Error("Couldn't sign out. Try again.");
  await wipe(); await letGo(); useAppPin.setState({ ready: true }); const { navRef } = require('../../App'); if (navRef.isReady()) navRef.reset({ index: 0, routes: [{ name: 'SignIn' }] });
}
