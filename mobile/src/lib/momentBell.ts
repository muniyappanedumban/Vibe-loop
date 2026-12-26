// The daily moment rings from this phone (features.dailyMoment, OFF): the server names the next surprise minutes and nothing is pushed. Only for people who asked for the bell.
// Set again whenever the app opens or the page is opened; taken away when the account leaves, the bell is turned off or the admin switches the moment off.
import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onForgetAccount, useSession, call } from './api';
import { onEnter, onLeave, same, scope } from './accountScope';
import { t as $t, useConfig } from './config';
import { keep, kept } from './engineKept';
import { ownToken } from './push';
import { mark } from './pushOpen';
import { mayRing } from './myDayReminders';
const ROOT = 'vl.moment.'; let line: Promise<unknown> = Promise.resolve(), turn = 0;
async function clear() { if (Platform.OS === 'web') return; const all = await Notifications.getAllScheduledNotificationsAsync().catch(() => []); await Promise.all(all.filter(n => n.identifier.startsWith(ROOT)).map(n => Notifications.cancelScheduledNotificationAsync(n.identifier).catch(() => {}))); }
const gone = () => { turn++; line = line.then(clear, clear); };
async function set(next?: number[]) {
  const id = useSession.getState().activeId, { cfg, loadedAt } = useConfig.getState(), mine = scope(), n = ++turn, now = () => same(mine) && n === turn; if (Platform.OS === 'web' || !id || !loadedAt) return;
  if ((cfg.features as any).dailyMoment !== true || (await kept<boolean>('bell')) !== true) { if (now()) await clear(); return; }
  const list = next ?? (await call<{ next: number[] }>('GET', '/moment').then(r => r.next).catch(() => null)); if (!list || !now()) return;      // no answer: what is set stays set
  const token = await ownToken(); if (!now()) return; await clear();
  for (const at of list) { if (!now()) break; if (at > Date.now()) await Notifications.scheduleNotificationAsync({ identifier: ROOT + at, content: { title: 'LoopVib', body: $t('app.lib.momentBell.now', 'It’s the daily moment. Show your friends what you see right now.'), data: { route: 'Engines', params: { kind: 'dailyMoment' }, ...(token ? { for: mark(token, id) } : {}) } }, trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: at, channelId: 'messages' } as any }).catch(() => {}); }
  if (!same(mine)) await clear();
}
export const setBell = (next?: number[]) => { const go = () => set(next); line = line.then(go, go); return line.catch(() => {}); };
export const bellOn = async () => (await kept<boolean>('bell')) === true;
/** false: this phone doesn't let LoopVib ring. */
export async function turnBell(on: boolean, next?: number[]): Promise<boolean> { if (on && !(await mayRing())) return false; await keep('bell', on); await setBell(next); return true; }
/** Called once when the app opens. */
export function startMomentBell(): () => void {
  if (Platform.OS === 'web') return () => {}; const key = () => { const s = useConfig.getState(); return `${s.loadedAt !== null}${(s.cfg.features as any).dailyMoment === true}`; }; let was = key(); setBell();
  const offs = [onEnter(() => { setBell(); }), useConfig.subscribe(() => { const k = key(); if (k !== was) { was = k; setBell(); } }), useSession.subscribe((s, p) => { if (s.activeId !== p.activeId && s.activeId) setBell(); })]; return () => offs.forEach(f => f());
}
onLeave(gone); onForgetAccount(gone);
