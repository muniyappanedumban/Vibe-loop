// Push notifications: registers this device with the server when the admin turns `push` on.
// Android standalone builds need Firebase (FCM) credentials in the app config; without them we say so instead of failing silently.
import { confirm, notify } from './dialog';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { call } from './api';
import { onLeave } from './accountScope';
import { feature, t as $t } from './config';
import { landing, tapped } from './pushOpen';
import { makeChannels } from './pushChannels';
import { mayTry, permitted, type Try } from './pushTry';
import { offInSettings } from './permission';
import AsyncStorage from '@react-native-async-storage/async-storage';

/** The address this phone gets its notifications at: kept on the phone only, to tell whose a tapped one is (restacked from 05777c3c for vibeloop5; server 05fce019 sends data.for). */
const OWN = 'vibeloop.pushToken';
export const ownToken = (): Promise<string | null> => AsyncStorage.getItem(OWN).catch(() => null);

export type PushState = { ok: boolean; message: string };
Notifications.setNotificationHandler({ handleNotification: async n => { let later = false; try { later = require('../handy/live/later').waitsForCall(n?.request?.content?.data); } catch { /* then it comes as always */ } return { shouldShowBanner: !later, shouldShowList: true, shouldPlaySound: !later, shouldSetBadge: true } as any; } });      // later: RAJI waits for the end of a call (Handy answers, OFF)
/** The phone's own question can be asked once, so it never comes out of the blue: first our words say why (Get started, or once when the app is opened again later). */
const ASKED = 'vibeloop.pushAsked';
export const pushAnswered = (): void => { AsyncStorage.setItem(ASKED, '1').catch(() => {}); };
/** One permission question a day (first start, 14 Dec: two lay on top of each other). Whoever asks marks the time; the other waits a day. */
const LAST_ASK = 'vibeloop.lastPermissionAsk', DAY = 86_400_000;
export const askedToday = async (): Promise<boolean> => { const t = Number(await AsyncStorage.getItem(LAST_ASK).catch(() => null)) || 0; return Date.now() - t < DAY; };
export const markAsked = (): Promise<void> => AsyncStorage.setItem(LAST_ASK, String(Date.now())).catch(() => {});
async function mayAsk(): Promise<boolean> {
  const p = await Notifications.getPermissionsAsync(); if (p.granted) return true;
  const g = require('./guard'); const at = g.useRoute.getState().name;
  if (!p.canAskAgain || g.quiet() || at === 'GetStarted' || await AsyncStorage.getItem(ASKED)) return false;
  // Terms first: never over the Terms page, nor before we know whether it is still to come (14 Dec, first sign-up: this card lay on top of it). Asked the next time the app is opened.
  const terms = require('./consents').useConsents.getState(); const read = terms.c ?? await terms.load(); if (!read || read.needsConsent.length || g.useRoute.getState().overlay) return false;
  if (await askedToday()) return false;      // one question a day: the place question came first, this one waits
  pushAnswered(); await markAsked();
  return confirm({ title: $t('app.lib.push.why_title', 'Get told when it matters?'), message: $t('app.lib.push.why', 'Messages and calls from people you know, replies to your Drops, and sign-in alerts. You choose each type in Settings.'), ok: $t('app.lib.push.allow', 'Allow notifications'), cancel: $t('app.lib.comfortSync.not_now', 'Not now') });
}
/** By itself, without anybody asking for it: only when the phone already allows it. */
/** The button on a settings page: asks now. A phone that no longer asks shows the way to its own settings instead. */
export async function allowPush(): Promise<PushState> {
  pushAnswered(); const r = await registerPush();
  if (!r.ok && Platform.OS !== 'web' && feature('push') && !(await Notifications.getPermissionsAsync().catch(() => ({ granted: true }))).granted) await offInSettings('push');
  return r;
}
export async function registerPushQuietly(): Promise<void> { try { if (Platform.OS !== 'web' && (await Notifications.getPermissionsAsync()).granted) await registerPush(); } catch {} }
export async function registerPush(): Promise<PushState> {
  if (!feature('push')) return { ok: false, message: 'Push is switched off by LoopVib' };
  if (Platform.OS === 'web') return { ok: false, message: 'Push works in the mobile app' };
  try {
    const channels = Platform.OS === 'android' ? await makeChannels((id, c) => Notifications.setNotificationChannelAsync(id, c as any), { HIGH: Notifications.AndroidImportance.HIGH, DEFAULT: Notifications.AndroidImportance.DEFAULT, LOW: Notifications.AndroidImportance.LOW }, feature('handy') === true) : [];
    if (!await permitted(Notifications)) return { ok: false, message: 'Notifications are off for LoopVib in system settings' };
    let token: string | null = null; let provider = 'expo';
    try { token = (await Notifications.getExpoPushTokenAsync()).data; } catch { try { token = (await Notifications.getDevicePushTokenAsync()).data as string; provider = 'fcm'; } catch {} }
    if (!token) return { ok: false, message: 'Notifications can’t be turned on in this version of the app.' };
    await AsyncStorage.setItem(OWN, token).catch(() => {});
    await call('POST', '/push/token', { token, platform: Platform.OS, provider, ...(channels.length ? { channels } : {}) });
    return { ok: true, message: 'Push notifications are on' };
  } catch (e: any) { return { ok: false, message: e?.message ?? 'Could not register for push' }; }
}

let last: Try = null;   // whose notifications this phone gets, and how the last try went
/** Re-register quietly when the app comes to the foreground (at most every 6 h, half an hour after a failure), so a reinstall, a new token or a
 *  permission granted later in system settings starts working without the user hunting for a button. */
/** The last tapped notification's data.why ("Source:category:kind", notify_look), so RAJI can explain it. Kept in memory only, for 30 minutes. */
let lastWhy: { why: string; at: number } | null = null;
onLeave(() => { lastWhy = null; });      // a shared phone: the next account is never told about this one's notification
export function keepWhy(d: any) { const w = typeof d?.why === 'string' ? d.why.slice(0, 60) : ''; if (w.split(':').length === 3) lastWhy = { why: w, at: Date.now() }; }
export function recentWhy(): string | null { return lastWhy && Date.now() - lastWhy.at < 30 * 60_000 ? lastWhy.why : null; }

export function startPushAuto(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  if (Platform.OS === 'web') return;
  const { AppState } = require('react-native');
  const { useSession } = require('./api');
  const tryReg = () => { const of = useSession.getState().activeId; if (!useSession.getState().token || !feature('push') || !mayTry(last, of, Date.now())) return;
    const mine: Try = last = { of, at: Date.now(), state: 'busy' };
    mayAsk().then(yes => (yes ? registerPush() : null)).then(r => { if (last === mine) last = { of, at: Date.now(), state: r?.ok ? 'ok' : 'failed' }; }).catch(() => {}); };
  AppState.addEventListener('change', (s: string) => { if (s === 'active') tryReg(); });
  setTimeout(tryReg, 4000);
  useSession.subscribe((s: any, p: any) => { if (s.activeId && s.activeId !== p.activeId) setTimeout(tryReg, 1500); });   // a switch or a sign-in: this phone is that account's now, not in six hours
  // Tap on a notification → open the screen it points to (data.route / data.params from the server).
  // …but only as the account it was sent to (data.for = the server's mark for this phone's token + that account).
  const tap = tapped({ token: ownToken, ready: () => { if (!(useSession as any).persist?.hasHydrated?.()) return false;   // cold start: the saved accounts aren't read yet (vibeloop5)
      const s = useSession.getState(); return !s.activeId || s.mode !== 'online' || !!s.token; },
    active: () => useSession.getState().activeId, here: () => useSession.getState().accounts.map((a: { id: string }) => a.id),
    switchTo: id => require('./sync').switchAccount(id), go: (r, p) => { const to = landing(r, (nav as any).getRootState?.()?.routeNames ?? [], p);
      if (to.tab) require('../components/ModuleSwitch').switchModule(nav, to.tab, { screen: to.screen, params: p }); else nav.navigate(to.screen, p); }, nav: () => nav.isReady(), after: f => setTimeout(f, 0),
    say: m => { notify(m); }, wait: ms => new Promise(res => setTimeout(res, ms)) });
  const { actionCall, ACTIONS, CHAT_CATEGORY } = require('./pushActions');
  if (feature('notifyLook')) (Notifications as any).setNotificationCategoryAsync?.(CHAT_CATEGORY, ACTIONS)?.catch?.(() => {});
  const open = (resp: any) => { keepWhy(resp?.notification?.request?.content?.data); require('../handy/store').noticeOpened(String(resp?.notification?.request?.content?.data?.why ?? '').split(':')[2]);
    const job = actionCall(resp?.actionIdentifier, resp?.notification?.request?.content?.data, resp?.userText);
    if (job) { call('POST', job.path, job.body).catch(() => notify('Couldn’t send from the notification. Open the chat and try again.')); return; }
    tap(resp?.notification?.request?.identifier, resp?.notification?.request?.content?.data ?? {}); };
  Notifications.addNotificationResponseReceivedListener(open);
  Notifications.getLastNotificationResponseAsync().then(r => r && open(r)).catch(() => {});
}
