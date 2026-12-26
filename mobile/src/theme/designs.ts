// Stage and Aura: the server sends only the designs the admin has on (backend/app/designs.py); with both on, and the choice allowed, the person picks one.
// Like the theme, a design is applied before the app's modules load (index.ts); a change reloads the app once. Nothing on = today's look.
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { ModTheme, Theme } from './applyTheme';

import { ELEVEN_NAMES, isEleven, type Eleven, type Part } from './eleven';
export type SixName = 'stage' | 'tiles' | 'aura' | 'saffron' | 'clean' | 'midnight';
export type DesignName = SixName | Eleven;   // owner 2 Dec: four designs = today's look ('current') + these three
export const DESIGN_NAMES: readonly DesignName[] = ['stage', 'tiles', 'aura', 'saffron', 'clean', 'midnight', ...ELEVEN_NAMES];
export type Designs = { default: DesignName | 'current'; userChoice: boolean; looks: Partial<Record<DesignName, { social: ModTheme; chat: ModTheme; parts?: Partial<Record<Part, string>> }>> };
const KEY = 'vl.design';
let choice: DesignName | 'current' | null = null; let current: DesignName | null = null; let parts: Partial<Record<Part, string>> = {};

const on = (d: Designs | null | undefined): DesignName[] => DESIGN_NAMES.filter(n => !!d?.looks?.[n]?.social && !!d.looks[n]!.chat);
/** The design to use: the person's, if the admin lets them choose and it is on; otherwise the admin's; otherwise none. Pure. */
export function pickDesign(d: Designs | null | undefined, mine: string | null): DesignName | null {
  const have = on(d); if (!d || !have.length) return null;
  if (d.userChoice && mine === 'current') return null;   // the person picked today's look
  if (d.userChoice && have.includes(mine as DesignName)) return mine as DesignName;
  if (d.default === 'current') return null;
  return have.includes(d.default) ? d.default : have[0];
}
/** The theme with the design's look in place of the presets'. Remembers which one, for screens that lay out differently. */
export function dressed<T extends Theme | null>(t: T): T {
  current = pickDesign(t?.designs, choice); const look = current ? t!.designs!.looks[current] : null;
  parts = look?.parts ?? {};
  return look ? { ...t!, social: look.social, chat: look.chat } as T : t;
}
export const design = () => current;
/** What the person chose themselves; null: nothing yet. */
export const chosenDesign = () => choice;
/** Which design draws one part of the screen. Staff can give a design another one's bar, feed, profile or chat list. */
export const partOf = (k: Part): DesignName | null => (isEleven(current) && isEleven(parts[k]) ? parts[k] as Eleven : current);
export async function loadDesign() { try { const v = await AsyncStorage.getItem(KEY); choice = v === 'current' || DESIGN_NAMES.includes(v as DesignName) ? v as DesignName | 'current' : null; } catch {} return choice; }
export async function setDesign(n: DesignName | 'current', restart = true) { if (n === (current ?? 'current')) return; await AsyncStorage.setItem(KEY, n); choice = n; if (restart) reload(); }
function reload() {
  const { Platform, DevSettings } = require('react-native');
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  (async () => { try { await require('../lib/resumeScreen').keepForLookChange(); } catch {} try { await require('expo-updates').reloadAsync(); } catch { try { DevSettings.reload(); } catch {} } })();
}

/** Safe fallback (owner, 8 Dec): when a screen crashes while a design is on, the next start uses the default look (today's). */
export async function fallbackToDefaultDesign(): Promise<boolean> {
  const cur = current as DesignName | 'current' | null;
  if (!cur || cur === 'current') return false;
  try { await AsyncStorage.setItem(KEY, 'current'); choice = 'current'; return true; } catch { return false; }
}
