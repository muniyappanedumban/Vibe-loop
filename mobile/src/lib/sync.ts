import { byPerson } from './storyRow';
import { botFields } from './botcheck';
// Server is the source of truth when signed in. Screens update local state optimistically, then `bg()` sends the
// change; any failure triggers a full re-sync from /bootstrap so the app never shows a state the server rejected.
import { useCallback } from 'react';
import { useFocusEffect } from '@react-navigation/native';
import { call, online, useSession, saveAccountToken, activateAccount, forgetAccount, useGate } from './api';
import { t as $t } from './config';
import { onLeave, same, scope } from './accountScope';
import { markPrefsLoaded } from './prefsLoaded';
import { useStore } from '../store/useStore';
import { useSocial } from '../store/useSocial';
import './outbox';
import { rememberTicket, forgetTicket, withTicket } from './signupTicket';  // registers the outbox purge used by forgetAccount
import { phoneKeys, keyFor, renewPhoneKey, dropPhoneKey } from './phoneKeys';
import './sectionsOpenStore';  // registers its forget hook at start-up, before any sign-out or expired refresh (vibeloop5)

let refreshing: Promise<void> | null = null; let turn = 0;
let bundledFor = '';   // the bundle rides only on an account's first /bootstrap, not on every refresh
onLeave(() => { refreshing = null; turn++; bundledFor = ''; require('./bootBundle').clear(); useStore.getState().reset(); useSocial.setState(useSocial.getInitialState(), true); });
export async function bootstrap() {
  const mine = scope(), t = ++turn;
  const BB = require('./bootBundle'); let bundled = false;
  try { bundled = require('./config').useConfig.getState().cfg?.features?.bootstrapBundle === true; } catch {}
  const acct = String(useSession.getState().activeId ?? ''); if (bundledFor === acct) bundled = false;
  const paths: string[] = bundled ? BB.bootPaths(await require('./device').deviceId(), require('react-native').Platform.OS === 'ios' ? 'ios' : require('react-native').Platform.OS === 'android' ? 'android' : 'web') : [];
  const path = bundled ? BB.withQuery(paths) : '/bootstrap';
  const req = call<any>('GET', path); if (bundled) BB.expect(paths, acct, req);
  const d = await req; if (!same(mine) || t !== turn) return;
  if (bundled) { bundledFor = acct; BB.fill(d?.bundle, acct); }   // another account's, or an older answer than one that started later
  // An older server may leave out lists this app reads; missing or wrong-typed lists become empty so no screen crashes.
  const L = (v: any) => (Array.isArray(v) ? v : []);
  const O = (v: any) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
  const u = O(d?.user);
  useStore.setState(s => ({
    ...s, onboarded: true, user: { name: u.name ?? '', handle: u.handle ?? '', role: u.role ?? 'fan' }, loops: L(d?.loops), txns: L(d?.txns), payouts: L(d?.payouts),
    notices: L(d?.notices), audit: L(d?.audit), assets: L(d?.assets), insights: L(d?.insights), published: L(d?.published), settings: { ...s.settings, ...O(d?.settings), ...(typeof d?.duetsAllowed === 'boolean' ? { allowDuets: d.duetsAllowed } : {}) },
  }));
  const so = O(d?.social);
  useSocial.setState(s => ({
    ...s, creators: L(so.creators), posts: L(so.posts), sparks: byPerson(L(so.sparks)), chats: L(so.chats), tribes: L(so.tribes), lives: L(so.lives), following: L(so.following), saved: L(so.saved),
    joined: L(so.joined), blocked: Array.isArray(so.blocked) ? so.blocked : s.blocked, restricted: Array.isArray(so.restricted) ? so.restricted : s.restricted, reminders: L(so.reminders), myReacts: O(so.myReacts),
    privacy: so.privacy ?? s.privacy, reactionPack: so.reactionPack ?? s.reactionPack, lessons: so.lessons ?? s.lessons, profileMood: so.profileMood ?? s.profileMood, bio: so.bio || s.bio,
  }));
  markPrefsLoaded(mine);
  useSession.setState({ lastSync: Date.now(), error: null });
  // Pending follow requests I sent (private accounts) → "Requested" state on follow buttons. 403 = feature off.
  call<any>('GET', '/follow/requests').then(r => same(mine) && useSocial.setState({ requested: (r.outgoing ?? []).map((x: any) => x.user?.id).filter(Boolean) })).catch(() => same(mine) && useSocial.setState({ requested: [] }));
}
/** Pull to refresh: unlike refresh() it rejects on failure, so the screen can say so instead of looking refreshed. */
export const pullSync = (): Promise<void> => (online() ? bootstrap() : Promise.resolve());
export function refresh() { if (!online()) return Promise.resolve(); if (refreshing) return refreshing; const mine = scope(); const p: Promise<void> = bootstrap().catch(e => { if (same(mine)) useSession.setState({ error: e.message }); }).finally(() => { if (refreshing === p) refreshing = null; }); return (refreshing = p); }

/** Fire-and-forget server write (no-op while signed out). */
export function bg<T = any>(method: string, path: string, body?: any, apply?: (r: T) => void, send: (m: string, p: string, b?: any) => Promise<T> = call) {
  if (!online()) return;
  const mine = scope();
  send(method, path, body).then(r => { if (same(mine)) apply?.(r); }).catch(e => { if (!same(mine)) return; useSession.setState({ error: e.message }); try { require('./flash').flash($t('app.sync.not_saved', 'Not saved. It is back as it was.'), 'err'); } catch { /* no toast host yet */ } refresh(); });      // the row showed the change at once; the person is told it did not hold, and the refresh puts it back
}
/** Awaited server write for flows that must not be optimistic (publish, payout, reactions). */
export async function must<T = any>(method: string, path: string, body?: any): Promise<T> { return call<T>(method, path, body); }

export const replaceLoop = (l: any) => useStore.setState(s => ({ loops: s.loops.some(x => x.id === l.id) ? s.loops.map(x => (x.id === l.id ? l : x)) : [l, ...s.loops] }));
const watchers = new Set<(p: any) => void>();
/** A page with its own copy of a post (opened from a profile, a search or a link, so not in the feed's list) hears the server's new version of it. */
export const onPost = (id: string, f: (p: any) => void) => { const g = (p: any) => { if (p?.id === id) f(p); }; watchers.add(g); return () => { watchers.delete(g); }; };
export const replacePost = (p: any) => { useSocial.setState(s => ({ posts: s.posts.map(x => (x.id === p.id ? p : x)) })); watchers.forEach(f => f(p)); };
export const replaceChat = (c: any) => useSocial.setState(s => ({ chats: s.chats.map(x => (x.id === c.id ? c : x)) }));

const toAccount = (u: any): import('./api').Account => ({ id: u.id, handle: u.handle, name: u.name, hue: u.hue ?? 280 });
async function finishLogin(r: any) {
  forgetTicket();   // signed in: the sign-up ticket has done its job
  useStore.getState().reset(); useSocial.setState(useSocial.getInitialState?.() ?? {});
  await saveAccountToken(toAccount(r.user), r.token, r.refreshToken); await require('./appPin').signedInAgain(r.user.id); await require('./signSkip').signedInAgain(require('./keptPlain').kept, r.user.id); await bootstrap(); void renewPhoneKey(); return r.user;
}
export type OtpTicket = { sent: boolean; channel: string; to: string; expiresIn: number; demoCode?: string; resendIn?: number };
export const requestOtp = (identifier: string) => call<OtpTicket>('POST', '/auth/otp/request', { identifier: identifier.trim() });
export const register = async (handle: string, name: string, email: string, birthDate?: string, phone?: string) => { forgetTicket(); const r = await call<OtpTicket & { email?: OtpTicket; phone?: OtpTicket }>('POST', '/auth/register', { handle: handle.trim(), name: name.trim(), email: email.trim(), ...(birthDate ? { birthDate } : {}), ...(phone ? { phone } : {}), ...(await botFields()) }); rememberTicket(r); return r; };
/** #137 sign-up: verify the email code and/or the SMS code; when both are done the account is active and signed in. */
export async function verifySignup(email: string, codes: { emailCode?: string; phoneCode?: string }): Promise<LoginStep | { done: false; emailVerified: boolean; phoneVerified: boolean }> {
  const r = await call<any>('POST', '/auth/register/verify', withTicket({ email: email.trim(), ...codes }));
  return r.done === false ? r : loginStep(r);
}
/** Device sign-in (server lane server, stacked on #137): a code shown on a signed-in device, or approve-by-push. */
export async function deviceCodeLogin(handle: string, code: string) { return loginStep(await call<any>('POST', '/auth/device-code', { handle: handle.trim(), code })); }
export const startDeviceApprove = (handle: string) => call<{ requestId: string; secret: string; expiresIn: number; pollAfter: number }>('POST', '/auth/device-approve', { handle: handle.trim() });
export async function pollDeviceApprove(requestId: string, secret: string): Promise<{ status: 'pending' | 'denied' | 'expired' | 'code' } | LoginStep> {
  const r = await call<any>('POST', '/auth/device-approve/poll', { requestId, secret });
  return r.status === 'approved' ? loginStep(r) : r;
}
/** Owner 12 Dec (e): sign this web app in by scanning its QR with your signed-in phone (server device_qr_pair.py, features.qrPair, OFF). */
export const startQrPair = () => call<{ requestId: string; secret: string; qr: string; expiresIn: number; pollAfter: number }>('POST', '/auth/qr-pair');
export async function pollQrPair(requestId: string, secret: string): Promise<{ status: 'pending' | 'denied' | 'expired' } | LoginStep> {
  const r = await call<any>('POST', '/auth/qr-pair/poll', { requestId, secret });
  return r.status === 'approved' ? loginStep(r) : r;
}
/** Owner 15 Dec (qrPairCode): after the scan the phone shows 6 numbers; the computer types them here. */
export async function enterQrCode(requestId: string, secret: string, code: string): Promise<LoginStep> {
  return loginStep(await call<any>('POST', '/auth/qr-pair/code', { requestId, secret, code }));
}
export const resendSignupCode = (email: string, channel: 'email' | 'sms') => call<OtpTicket>('POST', '/auth/otp/resend', { email: email.trim(), channel });
/** Result of a sign-in step: signed in, or the account has two-factor on and needs a second code. */
export type LoginStep = { user: any; mfaTicket?: undefined; needsPhone?: boolean; requirePhone?: boolean } | { user?: undefined; mfaTicket: string };
async function loginStep(r: any): Promise<LoginStep> { return r.mfaRequired ? { mfaTicket: r.mfaTicket } : { user: await finishLogin(r), needsPhone: !!r.needsPhone, requirePhone: !!r.requirePhone }; }
export async function verifyOtp(identifier: string, code: string): Promise<LoginStep | { user?: undefined; mfaTicket?: undefined; phoneTicket: string }> {
  const r = await call<any>('POST', '/auth/otp/verify', withTicket({ identifier: identifier.trim(), code })); return r.chooseAccount ? { phoneTicket: r.phoneTicket } : loginStep(r);
}
/** Owner 12 Dec, phone first (features.phoneFirstSignup, OFF): one door for sign-in and sign-up. A number with an account is signed in; a new one gets a proof to register with. */
export const phoneFirstStart = async (phone: string) => call<OtpTicket>('POST', '/auth/phone/start', { phone, ...(await botFields()) });
export type PhoneFirstStep = LoginStep | { user?: undefined; mfaTicket?: undefined; phoneTicket: string } | { user?: undefined; mfaTicket?: undefined; phoneTicket?: undefined; signup: true; phoneProof: string; emailRequired: boolean };
export async function phoneFirstVerify(phone: string, code: string): Promise<PhoneFirstStep> {
  const r = await call<any>('POST', '/auth/phone/verify', { phone, code });
  if (r.signup) return { signup: true, phoneProof: r.phoneProof, emailRequired: r.emailRequired !== false };
  return r.chooseAccount ? { phoneTicket: r.phoneTicket } : loginStep(r);
}
/** The details after the proved number, the @ID last. Signed in at once when the admin switched the e-mail step off; else the e-mail code is still to come (verifySignup). */
export async function registerPhoneFirst(d: { handle: string; name: string; birthDate: string; phone: string; phoneProof: string; email?: string }): Promise<{ user: any; addEmail: boolean; olderAccount?: boolean } | { user?: undefined; ticket: OtpTicket }> {
  forgetTicket();
  const r = await call<any>('POST', '/auth/register', { handle: d.handle.trim(), name: d.name.trim(), birthDate: d.birthDate, phone: d.phone, phoneProof: d.phoneProof, ...(d.email ? { email: d.email.trim() } : {}), ...(await botFields()) });
  if (r.done) return { user: await finishLogin(r), addEmail: !!r.addEmail, olderAccount: r.olderAccount === true };
  rememberTicket(r); return { ticket: r };
}
/** R153: the number has several accounts (phone_accounts.py). The ticket from the SMS code opens one of them. */
export type PhoneKnown = { id: string; handle: string; name: string; hue: number };
export const phoneKnown = async (ticket: string): Promise<PhoneKnown[]> => { const keys = await phoneKeys(); return keys.length ? (await call<{ accounts: PhoneKnown[] }>('POST', '/auth/phone/known', { ticket, keys })).accounts : []; };
export const phoneOpen = async (ticket: string, id: string) => loginStep(await call<any>('POST', '/auth/phone/open', { ticket, key: await keyFor(id) }));
export const phoneAsk = (ticket: string, account: string) => call<{ message: string; demoCode?: string }>('POST', '/auth/phone/ask', { ticket, account: account.trim() });
export const phoneProve = async (ticket: string, account: string, code: string) => loginStep(await call<any>('POST', '/auth/phone/prove', { ticket, account: account.trim(), code: code.trim() }));
/** Second step for accounts with two-factor: authenticator code or a recovery code. */
export async function verifyMfa(ticket: string, code: string) { return finishLogin(await call<any>('POST', '/auth/mfa/verify', { ticket, code: code.trim() })); }
/** Password login (staff / seeded test users). */
export async function signIn(email: string, password: string) { return loginStep(await call<any>('POST', '/auth/login', { email, password })); }
/** Passkey (features.passkeys; browser only: lib/passkeys). */
export async function signInPasskey() { return loginStep(await require('./passkeys').passkeyAnswer()); }
export async function switchAccount(id: string) {
  await activateAccount(id); useStore.getState().reset(); useSocial.setState(useSocial.getInitialState?.() ?? {}); await bootstrap();
}
/** Sign out of the active account only; other accounts on the device stay signed in. */
export async function signOut() { const id = useSession.getState().activeId; await call('POST', '/auth/logout').catch(() => {}); await leave(id); }   // ends this device's session on the server
/** Invalidate every session of the active account on all devices (server bumps token_version). */
export async function signOutEverywhere() { const id = useSession.getState().activeId; await call('POST', '/auth/logout-all'); await leave(id); }
/** `id`: the account they asked for. Somebody may have switched while the server was asked: the account on screen then stays as it is. */
async function leave(id: string | null) {
  if (id) { await dropPhoneKey(id); await forgetAccount(id); }      // forgetAccount drops the account's local lists too
  if (useSession.getState().activeId) return;
  if (useGate.getState().kind === 'session') useGate.setState({ kind: null, message: '' });      // they asked to sign out: no "You were signed out" over the next account
  // Wipe the signed-out account's chats, blocks and privacy settings (persisted as vibeloop-social-v1) along with useStore.
  useStore.getState().reset(); useSocial.setState(useSocial.getInitialState(), true); const next = useSession.getState().accounts[0]; if (next) await switchAccount(next.id).catch(() => {});
}

/** Publish through the server: get a one-time signed approval token, then spend it. */
export async function publishOnline(loopId: string, visibility: string, rights: Record<string, boolean>) {
  const { token } = await must<any>('POST', '/approvals', { action: 'publish', payload: `${loopId}:${visibility}` });
  const r = await must<any>('POST', `/loops/${loopId}/publish`, { visibility, approvalToken: token, rights });
  replaceLoop(r.loop); useStore.setState(s => ({ published: [r.publish, ...s.published] })); return r.publish;
}
/** tax: paise held back that the person saw before signing (lib/payoutTax.ts); the server says no when it is another amount by now. */
export async function payoutOnline(amount: number, tax?: number) {
  const { token } = await must<any>('POST', '/approvals', { action: 'payout', payload: `${amount}` });
  const p = await must<any>('POST', '/payouts', { amount, approvalToken: token, ...(tax === undefined ? {} : { tax }) }); useStore.setState(s => ({ payouts: [p, ...s.payouts] })); return p;
}

/** Glow screens call this so the feed / pings / Blinks re-pull from the server when focused (at most every 15 s). */
export function useLiveSync() {
  useFocusEffect(useCallback(() => { if (online() && Date.now() - (useSession.getState().lastSync ?? 0) > 15_000) refresh(); }, []));
}
