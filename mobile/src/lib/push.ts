// Push notifications: registers this device with the server when the admin turns `push` on.
// Android standalone builds need Firebase (FCM) credentials in the app config; without them we say so instead of failing silently.
import { notify } from './dialog';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { call } from './api';
import { feature } from './config';
import { landing, tapped } from './pushOpen';
import AsyncStorage from '@react-native-async-storage/async-storage';

/** The address this phone gets its notifications at: kept on the phone only, to tell whose a tapped one is (restacked from 05777c3c for vibeloop5; server 05fce019 sends data.for). */
const OWN = 'vibeloop.pushToken';
export const ownToken = (): Promise<string | null> => AsyncStorage.getItem(OWN).catch(() => null);

export type PushState = { ok: boolean; message: string };
// Android channels = server push categories (backend/app/push.py CATEGORY); users can tune each one in system settings too.
const CHANNELS = [{ id: 'messages', name: 'Messages', high: true }, { id: 'calls', name: 'Calls', high: true }, { id: 'social', name: 'Glow activity' },
  { id: 'money', name: 'Earnings & payments' }, { id: 'location', name: 'Orbit Map' }, { id: 'account', name: 'Account & safety' }, { id: 'default', name: 'Other' }];
Notifications.setNotificationHandler({ handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true } as any) });
export async function registerPush(): Promise<PushState> {
  if (!feature('push')) return { ok: false, message: 'Push is switched off by VibeLoop' };
  if (Platform.OS === 'web') return { ok: false, message: 'Push works in the mobile app' };
  try {
    if (Platform.OS === 'android') for (const c of CHANNELS) await Notifications.setNotificationChannelAsync(c.id, { name: c.name, importance: c.high ? Notifications.AndroidImportance.HIGH : Notifications.AndroidImportance.DEFAULT, lightColor: '#2541B2' });
    const perm = await Notifications.requestPermissionsAsync(); if (!perm.granted) return { ok: false, message: 'Notifications are off for VibeLoop in system settings' };
    let token: string | null = null; let provider = 'expo';
    try { token = (await Notifications.getExpoPushTokenAsync()).data; } catch { try { token = (await Notifications.getDevicePushTokenAsync()).data as string; provider = 'fcm'; } catch {} }
    if (!token) return { ok: false, message: 'This build has no push credentials (Firebase/EAS project) yet — notifications will start once they are added' };
    await AsyncStorage.setItem(OWN, token).catch(() => {});
    await call('POST', '/push/token', { token, platform: Platform.OS, provider });
    return { ok: true, message: 'Push notifications are on' };
  } catch (e: any) { return { ok: false, message: e?.message ?? 'Could not register for push' }; }
}

let lastOk = 0;
/** Re-register quietly when the app comes to the foreground (at most every 6 h), so a reinstall, a new token or a
 *  permission granted later in system settings starts working without the user hunting for a button. */
export function startPushAuto(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  if (Platform.OS === 'web') return;
  const { AppState } = require('react-native');
  const { useSession } = require('./api');
  const tryReg = () => { if (!useSession.getState().token || Date.now() - lastOk < 6 * 3600_000) return; registerPush().then(r => { if (r.ok) lastOk = Date.now(); }).catch(() => {}); };
  AppState.addEventListener('change', (s: string) => { if (s === 'active') tryReg(); });
  setTimeout(tryReg, 4000);
  // Tap on a notification → open the screen it points to (data.route / data.params from the server).
  // …but only as the account it was sent to (data.for = the server's mark for this phone's token + that account).
  const tap = tapped({ token: ownToken, ready: () => { if (!(useSession as any).persist?.hasHydrated?.()) return false;   // cold start: the saved accounts aren't read yet (vibeloop5)
      const s = useSession.getState(); return !s.activeId || s.mode !== 'online' || !!s.token; },
    active: () => useSession.getState().activeId, here: () => useSession.getState().accounts.map((a: { id: string }) => a.id),
    switchTo: id => require('./sync').switchAccount(id), go: (r, p) => { const to = landing(r, (nav as any).getRootState?.()?.routeNames ?? []);
      if (to.tab) require('../components/ModuleSwitch').switchModule(nav, to.tab, { screen: to.screen, params: p }); else nav.navigate(to.screen, p); }, nav: () => nav.isReady(), after: f => setTimeout(f, 0),
    say: m => { notify(m); }, wait: ms => new Promise(res => setTimeout(res, ms)) });
  const open = (resp: any) => { tap(resp?.notification?.request?.identifier, resp?.notification?.request?.content?.data ?? {}); };
  Notifications.addNotificationResponseReceivedListener(open);
  Notifications.getLastNotificationResponseAsync().then(r => r && open(r)).catch(() => {});
}
