// My Style, once a week (the person asks for it on the page; the admin sets the day and hour or switches it off): this phone says a new dress plan is ready.
// Nothing is sent and the notice says nothing about the person. Gone when the account leaves, or when the admin switches My Style off.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onForgetAccount, useSession } from './api';
import { onEnter, onLeave, same, scope } from './accountScope';
import { t as $t, useConfig } from './config';
import { mark } from './pushOpen';
import { ownToken } from './push';
import { loadStyle } from './styleSaved';

const ID = 'vl.mystyle.weekly'; const KEY = (id: string) => `vibeloop.myStyleWeekly.${id}`; let turn = 0;
const clear = () => (Platform.OS === 'web' ? Promise.resolve() : Notifications.cancelScheduledNotificationAsync(ID).catch(() => {}));
export const weeklyOn = async (): Promise<boolean> => { const id = useSession.getState().activeId; return !!id && (await AsyncStorage.getItem(KEY(id)).catch(() => null)) === '1'; };
/** False when the phone couldn't set it (no permission, or a browser). */
export async function setWeekly(on: boolean): Promise<boolean> {
  const id = useSession.getState().activeId; if (!id || Platform.OS === 'web') return false;
  if (!on) { await AsyncStorage.removeItem(KEY(id)).catch(() => {}); await clear(); return true; }
  if ((await Notifications.requestPermissionsAsync().catch(() => null))?.granted !== true) return false;
  await AsyncStorage.setItem(KEY(id), '1'); return syncWeekly();
}
export async function syncWeekly(): Promise<boolean> {
  const id = useSession.getState().activeId, { cfg, loadedAt } = useConfig.getState(), mine = scope(), n = ++turn, now = () => same(mine) && n === turn; if (Platform.OS === 'web' || !id || !loadedAt) return false;
  const w = (await loadStyle()).info?.weekly; const go = (cfg.features as any).myStyle === true && !!w?.on && (await weeklyOn()); if (!now()) return false;
  if (!go) { await clear(); return false; }
  try { const token = await ownToken(); if (!now()) return false;
    await Notifications.scheduleNotificationAsync({ identifier: ID, content: { title: 'LoopVib', body: $t('app.lib.styleWeekly.body', 'Your new dress plan for the week is ready.'), data: { route: 'MyStyle', ...(token ? { for: mark(token, id) } : {}) } },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.WEEKLY, weekday: ((w!.day + 1) % 7) + 1, hour: w!.hour, minute: 0, channelId: 'messages' } as any });      // the phone counts from Sunday = 1, we from Monday = 0
  } catch { return false; }
  if (!same(mine)) { await clear(); return false; } return true;
}
/** Called once when the app opens. */
export function startStyleWeekly(): () => void {
  if (Platform.OS === 'web') return () => {};
  const key = () => { const s = useConfig.getState(); return `${s.loadedAt !== null}${(s.cfg.features as any).myStyle === true}`; }; let was = key(); const go = () => { syncWeekly().catch(() => {}); }; go();
  const offs = [onEnter(go), useConfig.subscribe(() => { const k = key(); if (k !== was) { was = k; go(); } })]; return () => offs.forEach(f => f());
}
const gone = () => { turn++; clear(); }; onLeave(gone); onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); gone(); });
