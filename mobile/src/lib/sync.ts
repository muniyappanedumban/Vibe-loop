import { botFields } from './botcheck';
// Server is the source of truth when signed in. Screens update local state optimistically, then `bg()` sends the
// change; any failure triggers a full re-sync from /bootstrap so the app never shows a state the server rejected.
import { useCallback } from 'react';
import { Alert, Platform } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { call, online, useSession, saveAccountToken, activateAccount, forgetAccount, signInOf, isAccountChanged } from './api';
import { onLeave, same, scope } from './accountScope';
import { closeScreens, signingOut, switching } from './switching';
import { useStore } from '../store/useStore';
import { useSocial } from '../store/useSocial';
import './outbox';  // registers the outbox purge used by forgetAccount

let refreshing: Promise<void> | null = null; let turn = 0;
onLeave(() => { refreshing = null; turn++; useStore.getState().reset(); useSocial.setState(useSocial.getInitialState(), true); });
export async function bootstrap() {
  const mine = scope(), t = ++turn;
  const d = await call<any>('GET', '/bootstrap'); if (!same(mine) || t !== turn) return;   // another account's, or an older answer than one that started later
  useStore.setState(s => ({
    ...s, onboarded: true, user: { name: d.user.name, handle: d.user.handle, role: d.user.role }, loops: d.loops, txns: d.txns, payouts: d.payouts,
    notices: d.notices, audit: d.audit, assets: d.assets, insights: d.insights, published: d.published, settings: { ...s.settings, ...d.settings },
  }));
  const so = d.social;
  useSocial.setState(s => ({
    ...s, creators: so.creators, posts: so.posts, sparks: so.sparks, chats: so.chats, tribes: so.tribes, lives: so.lives, following: so.following, saved: so.saved,
    joined: so.joined, blocked: so.blocked, restricted: so.restricted, reminders: so.reminders, myReacts: so.myReacts,
    privacy: so.privacy ?? s.privacy, reactionPack: so.reactionPack ?? s.reactionPack, lessons: so.lessons ?? s.lessons, profileMood: so.profileMood ?? s.profileMood, bio: so.bio || s.bio,
  }));
  useSession.setState({ lastSync: Date.now(), error: null });
  // Pending follow requests I sent (private accounts) → "Requested" state on follow buttons. 403 = feature off.
  call<any>('GET', '/follow/requests').then(r => same(mine) && useSocial.setState({ requested: (r.outgoing ?? []).map((x: any) => x.user?.id).filter(Boolean) })).catch(() => same(mine) && useSocial.setState({ requested: [] }));
}
export function refresh() { if (!online()) return Promise.resolve(); if (refreshing) return refreshing; const mine = scope(); const p: Promise<void> = bootstrap().catch(e => { if (same(mine)) useSession.setState({ error: e.message }); }).finally(() => { if (refreshing === p) refreshing = null; }); return (refreshing = p); }

/** Fire-and-forget server write (no-op in offline demo mode). */
export function bg<T = any>(method: string, path: string, body?: any, apply?: (r: T) => void) {
  if (!online()) return;
  const mine = scope();
  call<T>(method, path, body).then(r => { if (same(mine)) apply?.(r); }).catch(e => { if (!same(mine)) return; useSession.setState({ error: e.message }); refresh(); });
}
/** Awaited server write for flows that must not be optimistic (publish, payout, reactions). */
export async function must<T = any>(method: string, path: string, body?: any): Promise<T> { return call<T>(method, path, body); }

export const replaceLoop = (l: any) => useStore.setState(s => ({ loops: s.loops.some(x => x.id === l.id) ? s.loops.map(x => (x.id === l.id ? l : x)) : [l, ...s.loops] }));
export const replacePost = (p: any) => useSocial.setState(s => ({ posts: s.posts.map(x => (x.id === p.id ? p : x)) }));
export const replaceChat = (c: any) => useSocial.setState(s => ({ chats: s.chats.map(x => (x.id === c.id ? c : x)) }));

const toAccount = (u: any): import('./api').Account => ({ id: u.id, handle: u.handle, name: u.name, hue: u.hue ?? 280 });
/** Outside every screen: the sign-in screen leaves at once. */
const tell = (text: string) => { if (Platform.OS === 'web') (globalThis as any).alert?.(text); else Alert.alert?.(text); };
async function finishLogin(r: any) {
  const m = await switching(() => saveAccountToken(toAccount(r.user), r.token, r.refreshToken));   // refused (no place): nothing changed, nothing emptied
  useStore.getState().reset(); useSocial.setState(useSocial.getInitialState?.() ?? {}); await bootstrap();
  if (m === 'unmarked') tell('Your phone’s storage is full, so you may not stay signed in.');
  return r.user;
}
export type OtpTicket = { sent: boolean; channel: string; to: string; expiresIn: number; demoCode?: string; resendIn?: number };
export const requestOtp = (identifier: string) => call<OtpTicket>('POST', '/auth/otp/request', { identifier: identifier.trim() });
export const register = async (handle: string, name: string, email: string, birthDate?: string, phone?: string) => call<OtpTicket & { email?: OtpTicket; phone?: OtpTicket }>('POST', '/auth/register', { handle: handle.trim(), name: name.trim(), email: email.trim(), ...(birthDate ? { birthDate } : {}), ...(phone ? { phone } : {}), ...(await botFields()) });
/** #137 sign-up: verify the email code and/or the SMS code; when both are done the account is active and signed in. */
export async function verifySignup(email: string, codes: { emailCode?: string; phoneCode?: string }): Promise<LoginStep | { done: false; emailVerified: boolean; phoneVerified: boolean }> {
  const r = await call<any>('POST', '/auth/register/verify', { email: email.trim(), ...codes });
  return r.done === false ? r : loginStep(r);
}
/** Device sign-in (dendo-ea server, stacked on #137): a code shown on a signed-in device, or approve-by-push. */
export async function deviceCodeLogin(handle: string, code: string) { return loginStep(await call<any>('POST', '/auth/device-code', { handle: handle.trim(), code })); }
export const startDeviceApprove = (handle: string) => call<{ requestId: string; secret: string; expiresIn: number; pollAfter: number }>('POST', '/auth/device-approve', { handle: handle.trim() });
export async function pollDeviceApprove(requestId: string, secret: string): Promise<{ status: 'pending' | 'denied' | 'expired' } | LoginStep> {
  const r = await call<any>('POST', '/auth/device-approve/poll', { requestId, secret });
  return r.status === 'approved' ? loginStep(r) : r;
}
export const resendSignupCode = (email: string, channel: 'email' | 'sms') => call<OtpTicket>('POST', '/auth/otp/resend', { email: email.trim(), channel });
/** Result of a sign-in step: signed in, or the account has two-factor on and needs a second code. */
export type LoginStep = { user: any; mfaTicket?: undefined; needsPhone?: boolean; requirePhone?: boolean } | { user?: undefined; mfaTicket: string };
async function loginStep(r: any): Promise<LoginStep> { return r.mfaRequired ? { mfaTicket: r.mfaTicket } : { user: await finishLogin(r), needsPhone: !!r.needsPhone, requirePhone: !!r.requirePhone }; }
export async function verifyOtp(identifier: string, code: string) { return loginStep(await call<any>('POST', '/auth/otp/verify', { identifier: identifier.trim(), code })); }
/** Second step for accounts with two-factor: authenticator code or a recovery code. */
export async function verifyMfa(ticket: string, code: string) { return finishLogin(await call<any>('POST', '/auth/mfa/verify', { ticket, code: code.trim() })); }
/** Password login (staff / seeded test users). */
export async function signIn(email: string, password: string) { return loginStep(await call<any>('POST', '/auth/login', { email, password })); }
export async function switchAccount(id: string) { return switching(() => move(id)); }
async function move(id: string) {
  await activateAccount(id); useStore.getState().reset(); useSocial.setState(useSocial.getInitialState?.() ?? {}); await bootstrap();
}
/** Sign out of the active account only; other accounts on the device stay signed in. */
export async function signOut() { const id = useSession.getState().activeId; await end(id, id ? signInOf(id) : 0, true); }
/** Everything here acts on `id` only: by the time the server has answered, someone else may be active, or `id` may have signed in again. */
async function end(id: string | null, signIn: number, tell: boolean) {
  signingOut();
  if (tell) await call('POST', '/auth/logout').catch(() => {});  // end this device's session on the server
  if (id && signInOf(id) === signIn) await forgetAccount(id);
  if (useSession.getState().activeId) return;   // someone else is active now: nothing of theirs is emptied, and nobody is switched
  // Wipe the signed-out account's chats, blocks and privacy settings (persisted as vibeloop-social-v1) along with useStore.
  useStore.getState().reset(); useSocial.setState(useSocial.getInitialState(), true); const next = useSession.getState().accounts[0]; if (next) { await closeScreens('home'); await switchAccount(next.id).catch(() => {}); }
}
/** Invalidate every session of the active account on all devices (server bumps token_version). */
export async function signOutEverywhere() {
  const id = useSession.getState().activeId, n = id ? signInOf(id) : 0, mine = scope();
  try { await call('POST', '/auth/logout-all'); } catch (e: any) { if (!isAccountChanged(e) || !e.body?.done) throw e; }   // only the server's yes ends it, also when that came after a switch
  await end(id, n, same(mine));   // never tell the server to sign out whoever is active now
}

/** Publish through the server: get a one-time signed approval token, then spend it. */
export async function publishOnline(loopId: string, visibility: string, rights: Record<string, boolean>) {
  const { token } = await must<any>('POST', '/approvals', { action: 'publish', payload: `${loopId}:${visibility}` });
  const r = await must<any>('POST', `/loops/${loopId}/publish`, { visibility, approvalToken: token, rights });
  replaceLoop(r.loop); useStore.setState(s => ({ published: [r.publish, ...s.published] })); return r.publish;
}
export async function payoutOnline(amount: number) {
  const { token } = await must<any>('POST', '/approvals', { action: 'payout', payload: `${amount}` });
  const p = await must<any>('POST', '/payouts', { amount, approvalToken: token }); useStore.setState(s => ({ payouts: [p, ...s.payouts] })); return p;
}

/** Glow screens call this so the feed / pings / Blinks re-pull from the server when focused (at most every 15 s). */
export function useLiveSync() {
  useFocusEffect(useCallback(() => { if (online() && Date.now() - (useSession.getState().lastSync ?? 0) > 15_000) refresh(); }, []));
}
