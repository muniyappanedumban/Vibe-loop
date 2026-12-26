// Reminders a person sets on the pages of the engines (the night of shooting stars, once a month to make space). They are set in this phone and say nothing about the person. Gone when the account leaves.
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onLeave, same, scope } from '../lib/accountScope';
import { onForgetAccount, useSession } from '../lib/api';
import { ownToken } from '../lib/push';
import { mark } from '../lib/pushOpen';

const TAGS = ['stars', 'space'] as const; type Tag = typeof TAGS[number];
const clear = (t: Tag) => (Platform.OS === 'web' ? Promise.resolve() : Notifications.cancelScheduledNotificationAsync(`vl.eng.${t}`).catch(() => {})), clearAll = () => { for (const t of TAGS) void clear(t); };
/** `when`: a moment, or a day of each month (1–28) or of each week (1 = Sunday) and an hour. False when the phone can't (no permission, a browser, or that moment is over). */
export async function remind(tag: Tag, on: boolean, body: string, route: string, when: number | { day: number; hour: number } | { weekday: number; hour: number }): Promise<boolean> {
  const id = useSession.getState().activeId, mine = scope(); await clear(tag); if (!on || !id || Platform.OS === 'web') return !on; if (typeof when === 'number' && when < Date.now() + 60_000) return false;
  if ((await Notifications.requestPermissionsAsync().catch(() => null))?.granted !== true) return false; const T = Notifications.SchedulableTriggerInputTypes;
  try { const token = await ownToken(); if (!same(mine)) return false; await Notifications.scheduleNotificationAsync({ identifier: `vl.eng.${tag}`, content: { title: 'LoopVib', body, data: { route, ...(token ? { for: mark(token, id) } : {}) } }, trigger: (typeof when === 'number' ? { type: T.DATE, date: new Date(when), channelId: 'messages' } : 'weekday' in when ? { type: T.WEEKLY, weekday: when.weekday, hour: when.hour, minute: 0, channelId: 'messages' } : { type: T.MONTHLY, day: when.day, hour: when.hour, minute: 0, channelId: 'messages' }) as any }); } catch { return false; }
  if (!same(mine)) { await clear(tag); return false; } return true;
}
onLeave(clearAll); onForgetAccount(clearAll);
