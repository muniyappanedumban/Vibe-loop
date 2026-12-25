// Medicine reminders of Elder Mode ring from this phone, also without a network (ideas26 #7, elderCare, OFF). The notice never names a medicine: a locked screen can be
// read by others. Set again after every change and when the page opens; taken away when the switch goes off, the account leaves or the last medicine goes.
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onForgetAccount, useSession } from './api';
import { onLeave } from './accountScope';
import { t as $t } from './config';
import { ownToken } from './push';
import { mark } from './pushOpen';
import { permitted } from './pushTry';

const ROOT = 'vl.eldermed.'; let line: Promise<unknown> = Promise.resolve();
/** The hours of the day, each once. Pure (test/ideas26.test.ts). */
export const hoursOf = (meds: { times: string[] }[]): { hour: number; minute: number; id: string }[] =>
  [...new Set(meds.flatMap(m => m.times))].filter(x => /^([01]\d|2[0-3]):[0-5]\d$/.test(x)).sort().map(x => ({ hour: Number(x.slice(0, 2)), minute: Number(x.slice(3)), id: x.replace(':', '') }));

async function clear() {
  if (Platform.OS === 'web') return; const all = await Notifications.getAllScheduledNotificationsAsync().catch(() => []);
  await Promise.all(all.filter(n => n.identifier.startsWith(ROOT)).map(n => Notifications.cancelScheduledNotificationAsync(n.identifier).catch(() => {})));
}
/** false: the phone may not ring, and the page says so. */
export function setElderReminders(meds: { times: string[] }[]): Promise<boolean> {
  const go = async () => {
    await clear(); const list = hoursOf(meds), id = useSession.getState().activeId; if (Platform.OS === 'web' || !list.length || !id) return !list.length;
    if (!(await permitted(Notifications).catch(() => false))) return false; const token = await ownToken(); if (useSession.getState().activeId !== id) return false;
    for (const h of list) await Notifications.scheduleNotificationAsync({ identifier: ROOT + h.id, content: { title: 'LoopVib', body: $t('app.lib.elderReminders.now', 'You asked for a reminder now.'), data: { route: 'ElderCare', ...(token ? { for: mark(token, id) } : {}) } },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour: h.hour, minute: h.minute, channelId: 'messages' } as any });
    return true; };
  const p = line.then(go, go); line = p.catch(() => {}); return p.catch(() => false);
}
const gone = () => { line = line.then(clear, clear); };
onLeave(gone); onForgetAccount(gone);
