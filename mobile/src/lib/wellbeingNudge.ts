// R4: acts on the person's own "take a break" and daily limit (Settings > Wellbeing). Gentle and dismissable, never blocks anything.
// Only with features.wellbeing exactly true; an answer that comes back after an account switch is dropped.
import { AppState } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, onForgetAccount, useSession } from './api';
import { onEnter, onLeave, same, scope } from './accountScope';
import { t, useConfig } from './config';
import { breakDue, keepBreakTimer, shownMap } from './wellbeingRules';

const KEY = 'vibeloop-wellbeing-limit-shown'; const on = () => !!useSession.getState().token && (useConfig.getState().cfg.features as any).wellbeing === true;
export const useWellbeingNudge = create<{ text: string | null; clear: () => void }>(set => ({ text: null, clear: () => set({ text: null }) }));
let from: number | null = null, away: number | null = null, every = 0, started = false;
const front = () => AppState.currentState === 'active';

export async function refresh() {
  if (!on()) { every = 0; return; } const who = scope();
  try {
    const st = await call<any>('GET', '/me/wellbeing/status?days=1'); if (!same(who)) return; every = Number(st?.breakReminderMin) || 0;
    if (!st?.limitReached || !who.account) return;
    const map = shownMap(await AsyncStorage.getItem(KEY).catch(() => null)); if (!same(who) || map[who.account] === st.today) return;
    await AsyncStorage.setItem(KEY, JSON.stringify({ ...map, [who.account]: st.today })).catch(() => {}); if (!same(who)) return;
    useWellbeingNudge.setState({ text: t('wellbeing.limit', 'You’ve reached the daily limit you set.') });
  } catch { /* offline: no reminder */ }
}
export function startWellbeingNudges() {
  if (started) return; started = true; if (front()) from = Date.now(); refresh();
  AppState.addEventListener('change', s => {
    if (s !== 'active') { if (away == null) away = Date.now(); return; }
    if (from == null || (away != null && !keepBreakTimer(Date.now() - away))) from = Date.now(); away = null; refresh();
  });
  setInterval(() => { if (front()) refresh(); }, 5 * 60_000);
  setInterval(() => { if (front() && on() && from != null && breakDue(Date.now() - from, every)) { from = Date.now(); useWellbeingNudge.setState({ text: t('wellbeing.break', 'You’ve been here {n} minutes. Time for a short break?').replace('{n}', String(every)) }); } }, 30_000);
}
onLeave(() => { every = 0; from = front() ? Date.now() : null; useWellbeingNudge.setState({ text: null }); });
onEnter(() => { refresh(); });
onForgetAccount(id => { AsyncStorage.getItem(KEY).then(r => { const m = shownMap(r); delete m[id]; return AsyncStorage.setItem(KEY, JSON.stringify(m)); }).catch(() => {}); });
