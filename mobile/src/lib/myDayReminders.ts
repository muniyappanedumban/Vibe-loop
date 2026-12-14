// My Day reminders ring from this phone; nothing is sent. The notice never says what a medicine, visit or own reminder is about: a locked screen can be read by others.
// The list lives in the sealed phone store (myDayStore). Set again after every change, at start and when an account enters; taken away when it leaves, when the admin
// switches them off, and when the health data is deleted (the store says so through onMyDay).
import { permitted } from './pushTry';
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onAccountDeleting, onForgetAccount, useSession } from './api';
import { onEnter, onLeave, same, scope } from './accountScope';
import { t as $t, useConfig } from './config';
import { myDayLeaves, onMyDay, readMyDayList, sweepMyDay } from './myDayStore';
import { planned, type Reminder, type RemKind } from './myDayRules';
import { ownToken } from './push';
import { mark } from './pushOpen';

const ROOT = 'vl.myday.'; let turn = 0; let line: Promise<unknown> = Promise.resolve();
const body = (k: RemKind) => k === 'water' ? $t('app.lib.myDayReminders.water', 'Time for some water.') : k === 'move' ? $t('app.lib.myDayReminders.move', 'Time to get up and move a little.') : $t('app.lib.myDayReminders.other', 'You asked for a reminder now. Open to see it.');
async function clear() {
  if (Platform.OS === 'web') return; const all = await Notifications.getAllScheduledNotificationsAsync().catch(() => []);
  await Promise.all(all.filter(n => n.identifier.startsWith(ROOT)).map(n => Notifications.cancelScheduledNotificationAsync(n.identifier).catch(() => {})));
}
/** In the same line as sync(), so a clean-up for the account that left never takes away what the next one has just set. */
const gone = () => { turn++; line = line.then(clear, clear); };
/** Returns false when the phone couldn't set them (the screen says so). */
export function syncMyDayReminders(): Promise<boolean> { const p = line.then(sync, sync); line = p.catch(() => {}); return p.catch(() => false); }
async function sync(): Promise<boolean> {
  const id = useSession.getState().activeId, { cfg, loadedAt } = useConfig.getState(), f = cfg.features as any, mine = scope(), n = ++turn, now = () => same(mine) && n === turn;
  if (Platform.OS === 'web' || !id || !loadedAt) return false;      // settings not read yet: what is already set stays set
  if (f.myDay !== true || f.myDayReminders !== true) { await clear(); return false; }
  const list = planned(await readMyDayList<Reminder[]>('reminders', []), Date.now());      // first: if the store can't be read, the old ones stay
  const token = list.length ? await ownToken() : null; if (!now()) return false;
  await clear();
  for (const r of list) {
    if (!now()) { break; }
    const T = Notifications.SchedulableTriggerInputTypes;
    await Notifications.scheduleNotificationAsync({ identifier: ROOT + r.id, content: { title: 'LoopVib', body: body(r.kind), data: { route: 'MyDayReminders', ...(token ? { for: mark(token, id) } : {}) } },
      trigger: (r.date ? { type: T.DATE, date: r.date, channelId: 'messages' } : { type: T.DAILY, hour: r.hour, minute: r.minute, channelId: 'messages' }) as any });
  }
  if (!same(mine)) { await clear(); return false; }
  return n === turn;
}
/** Called once when the app opens. */
export function startMyDayReminders(): () => void {
  if (Platform.OS === 'web') return () => {};
  const key = () => { const s = useConfig.getState(), f = s.cfg.features as any; return `${s.loadedAt !== null}${f.myDay === true}${f.myDayReminders === true}`; }; let was = key();
  const go = () => { sweepMyDay().catch(() => {}); syncMyDayReminders(); }; go();
  const offs = [onEnter(go), useConfig.subscribe(() => { const k = key(); if (k !== was) { was = k; go(); } }), useSession.subscribe((s, p) => { if (s.activeId !== p.activeId && s.activeId) go(); }),
    onMyDay((uid, name) => { if (uid === useSession.getState().activeId && (name === null || name === 'l:reminders')) go(); })];
  return () => offs.forEach(f => f());
}
onLeave(gone); onForgetAccount(gone); onAccountDeleting((id, at) => myDayLeaves(id, at));      // deleted on another phone or by the team: the notes here go after that day too
/** May this phone show reminders? Asked when the first one is added. */
export const mayRing = async (): Promise<boolean> => Platform.OS !== 'web' && (await permitted(Notifications).catch(() => false));
