// L1776 Recovery (switch `recovery`, OFF): restore the last tab, safe mode after repeated failed starts, and a troubleshooting
// bundle for support. Nothing personal is kept: tab names, a start counter and app/config facts only.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import { isSafe } from './recoveryRules';
export { pickTab, isSafe, SAFE_AFTER, READY_MS } from './recoveryRules';

const K = { tab: 'vl.recovery.tab', boots: 'vl.recovery.boots' };

let tabs: Record<string, string> = {};
let pending = 0;
let on = () => false;

/** At boot, before the first screen: read what was kept and count this start as not yet good. */
export async function startRecovery(enabled: () => boolean): Promise<void> {
  on = enabled;
  try {
    const [t, b] = await Promise.all([AsyncStorage.getItem(K.tab), AsyncStorage.getItem(K.boots)]);
    tabs = t ? JSON.parse(t) : {}; pending = Number(b) || 0;
    await AsyncStorage.setItem(K.boots, String(pending + 1));
  } catch { /* storage unavailable: no recovery, the app still starts */ }
}
/** The app lived READY_MS: this start was good, the counter goes back to 0 (safe mode ends at the next start). */
export function bootOk(): void { AsyncStorage.setItem(K.boots, '0').catch(() => {}); }

export const safeMode = () => isSafe(pending, on());
export const restoredTab = (side: string) => (on() ? tabs[side] : undefined);
export function rememberTab(side: string, key: string): void {
  if (!on() || tabs[side] === key) return;
  tabs = { ...tabs, [side]: key }; AsyncStorage.setItem(K.tab, JSON.stringify(tabs)).catch(() => {});
}

/** Text a person can paste into a support ticket. App facts only: no account, messages or location. */
export function troubleshootBundle(f: { version?: string; configVersion?: string | number; lastSync?: number | null; online?: boolean }): string {
  return [
    `App ${f.version ?? '?'} · ${Platform.OS} ${String(Platform.Version)}`,
    `Config ${f.configVersion ?? '?'} · ${f.online === false ? 'offline' : 'online'}`,
    `Last sync ${f.lastSync ? new Date(f.lastSync).toISOString() : 'never'}`,
    `Safe mode ${safeMode() ? 'on' : 'off'} · failed starts ${pending}`,
  ].join('\n');
}
