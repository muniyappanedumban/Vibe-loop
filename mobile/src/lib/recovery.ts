// L1776 Recovery (switch `recovery`, OFF): restore the last tab, safe mode after repeated failed starts, and a troubleshooting
// bundle for support. Nothing personal is kept: tab names, a start counter and app/config facts only.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import { useEffect, useRef, useState } from 'react';
import { isSafe, changedView, keptKey, keptState, readKept, toKeepView, type Kept, type KeptVal } from './recoveryRules';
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

// ---- UX lane 1 kept place (switch keptPlace, OFF): coming back to Notifications, Search or a shop list finds its filters, sort,
// search words and scroll as they were. Per person (signed in only), on this phone; an account leaving the phone takes its places.
// config and api are read lazily: lib/motion imports this file early in the start.
const keptOn = () => { try { return (require('./config').useConfig.getState().cfg.features as any)?.keptPlace === true; } catch { return false; } };
const keptWho = (): string | null => { try { const s = require('./api').useSession.getState(); return s.mode === 'online' ? s.activeId ?? null : null; } catch { return null; } };
let kept: { who: string; map: Record<string, Kept> } | null = null; let keptWait: Promise<void> | null = null; let keptT: any = null; let keptForget = false;
const mine = () => { const w = keptWho(); return w && kept?.who === w ? kept : null; };
/** Reads this person's kept places once; later visits are answered at once. */
export function loadKept(): Promise<void> {
  const who = keptWho(); if (!keptOn() || !who || kept?.who === who) return Promise.resolve();
  if (!keptForget) { keptForget = true; try { require('./api').onForgetAccount((id: string) => { AsyncStorage.removeItem(keptKey(id)).catch(() => {}); if (kept?.who === id) kept = null; }); } catch { /* nothing kept for a leaving account */ } }
  return keptWait ??= AsyncStorage.getItem(keptKey(who)).catch(() => null)
    .then(raw => { if (keptWho() === who) kept = { who, map: readKept(raw, Date.now()) }; }).finally(() => { keptWait = null; });
}
const writeKept = () => { const k = kept; clearTimeout(keptT); keptT = setTimeout(() => { if (k) AsyncStorage.setItem(keptKey(k.who), JSON.stringify(k.map)).catch(() => {}); }, 400); };
export const keptView = (screen: string): Kept | undefined => (keptOn() ? mine()?.map[screen] : undefined);
export function keepView(screen: string, part: { v?: Record<string, KeptVal>; y?: number }) {
  const k = mine(); if (!keptOn() || !k || !screen) return;
  k.map = { ...k.map, [screen]: { ...k.map[screen], ...part, at: Date.now() } }; writeKept();
}
export function forgetView(screen: string) { const k = mine(); if (!k || !k.map[screen]) return; const rest = { ...k.map }; delete rest[screen]; k.map = rest; writeKept(); }

/** A screen's kept view: filters, sort and search words as one small object. `screen` null = nothing kept (a link that asked for
 *  something). set(part, false): shown but never written down (a private search). With the switch off this is plain state. */
export function useKept<T extends Record<string, KeptVal>>(screen: string | null, start: T) {
  const on = require('./config').useConfig((s: any) => s.cfg.features?.keptPlace === true) === true && !!screen;
  const first = useRef(start).current; const touched = useRef(false); const notKept = useRef<string[]>([]);
  const [view, setView] = useState<T>(() => (on ? keptState(first, keptView(screen!)) : first)); const cur = useRef(view); cur.current = view;
  useEffect(() => { if (!on) return; let live = true; loadKept().then(() => { if (live && !touched.current) setView(keptState(first, keptView(screen!))); }); return () => { live = false; }; }, [on, screen]);
  const set = (part: Partial<T>, keep = true) => {
    touched.current = true; const next = { ...cur.current, ...part } as T; cur.current = next; setView(next);
    const ks = Object.keys(part); notKept.current = keep ? notKept.current.filter(k => !ks.includes(k)) : [...new Set([...notKept.current, ...ks])];
    if (on) keepView(screen!, { v: toKeepView(first, next, notKept.current) });
  };
  const reset = () => { touched.current = true; notKept.current = []; cur.current = first; setView(first); if (screen) forgetView(screen); };
  return { view, set, reset, changed: on && changedView(first, view) };
}
