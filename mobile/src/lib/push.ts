// Push notifications: registers this device with the server when the admin turns `push` on.
// Android standalone builds need Firebase (FCM) credentials in the app config; without them we say so instead of failing silently.
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { call } from './api';
import { feature } from './config';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { setOnWorked, useSession } from './api';
import NetInfo from '@react-native-community/netinfo';
import { pushOwner, type Rec } from './pushOwner';

const REC = 'vibeloop.pushOwner';
export const owner = pushOwner({ load: async () => { const v = await AsyncStorage.getItem(REC); return v ? JSON.parse(v) as Rec : null; }, save: r => (r ? AsyncStorage.setItem(REC, JSON.stringify(r)) : AsyncStorage.removeItem(REC)), account: () => (useSession.getState().token ? useSession.getState().activeId : null), now: Date.now,
  register: async ask => (await registerPush(ask)).token ?? null, remove: token => call('DELETE', '/push/token', { token }, 3000), wait: ms => new Promise(r => setTimeout(r, ms)) });

export type PushState = { ok: boolean; message: string; token?: string };
// Android channels = server push categories (backend/app/push.py CATEGORY); users can tune each one in system settings too.
const CHANNELS = [{ id: 'messages', name: 'Messages', high: true }, { id: 'calls', name: 'Calls', high: true }, { id: 'social', name: 'Glow activity' },
  { id: 'money', name: 'Earnings & payments' }, { id: 'location', name: 'Orbit Map' }, { id: 'account', name: 'Account & safety' }, { id: 'default', name: 'Other' }];
Notifications.setNotificationHandler({ handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true } as any) });
/** ask: false never shows the system's question, it only uses what was already allowed. */
export async function registerPush(ask = true): Promise<PushState> {
  if (!feature('push')) return { ok: false, message: 'Push is switched off by VibeLoop' };
  if (Platform.OS === 'web') return { ok: false, message: 'Push works in the mobile app' };
  try {
    if (Platform.OS === 'android') for (const c of CHANNELS) await Notifications.setNotificationChannelAsync(c.id, { name: c.name, importance: c.high ? Notifications.AndroidImportance.HIGH : Notifications.AndroidImportance.DEFAULT, lightColor: '#2541B2' });
    const perm = await (ask ? Notifications.requestPermissionsAsync() : Notifications.getPermissionsAsync()); if (!perm.granted) return { ok: false, message: 'Notifications are off for VibeLoop in system settings' };
    let token: string | null = null; let provider = 'expo';
    try { token = (await Notifications.getExpoPushTokenAsync()).data; } catch { try { token = (await Notifications.getDevicePushTokenAsync()).data as string; provider = 'fcm'; } catch {} }
    if (!token) return { ok: false, message: 'This build has no push credentials (Firebase/EAS project) yet — notifications will start once they are added' };
    const account = useSession.getState().activeId; if (!account) return { ok: false, message: 'Sign in first' };
    await owner.registering(token, account, () => call('POST', '/push/token', { token, platform: Platform.OS, provider }));   // every caller: sign-out and a switch must know this token
    return { ok: true, message: 'Push notifications are on', token };
  } catch (e: any) { return { ok: false, message: e?.message ?? 'Could not register for push' }; }
}

/** Re-register quietly when the app comes to the foreground (at most every 6 h), so a reinstall, a new token or a
 *  permission granted later in system settings starts working without the user hunting for a button. */
export function startPushAuto(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  if (Platform.OS === 'web') return;
  const { AppState } = require('react-native');
  const tryReg = (ask = true) => { owner.ensure(ask).catch(() => {}); };
  useSession.subscribe((st, prev) => { if (st.token && (st.activeId !== prev.activeId || (!prev.token && st.token))) tryReg(); });   // a switch or a sign-in: this phone is that account's now
  AppState.addEventListener('change', (s: string) => { if (s === 'active') tryReg(); });
  let last = 0; setOnWorked(() => { if (Date.now() - last < 600_000) return; last = Date.now(); tryReg(false); });   // the server may have dropped this phone (signed out elsewhere, then in again): an app that is used comes back after six hours
  setTimeout(tryReg, 4000);
  NetInfo.addEventListener(st => { if (st.isConnected && st.isInternetReachable !== false) tryReg(false); });   // a switch made without a connection is put right as soon as there is one
  // Tap on a notification → open the screen it points to (data.route / data.params from the server).
  const open = (resp: any) => {
    const d = resp?.notification?.request?.content?.data ?? {};
    if (!d.route) return;
    const go = () => (nav.isReady() ? nav.navigate(String(d.route), d.params ?? {}) : setTimeout(go, 300));
    go();
  };
  Notifications.addNotificationResponseReceivedListener(open);
  Notifications.getLastNotificationResponseAsync().then(r => r && open(r)).catch(() => {});
}
