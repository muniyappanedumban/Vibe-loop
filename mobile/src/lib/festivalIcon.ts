// The festival icon on the phone's home screen is chosen by the person, for the festival only: afterwards the icon they had comes back.
// Android may close an app whose icon changes, so there it waits until the app is left; an iPhone allows it only while the app is open, and says so itself.
import AsyncStorage from '@react-native-async-storage/async-storage';
const KEY = 'vl.icon.back';
export type IconBack = { icon: string; was: string | null; until: number };
/** The icon to give back now, or undefined: nothing was borrowed, the festival still goes on, or they chose another icon meanwhile. Pure. */
export const backNow = (b: IconBack | null, cur: string | null, t: number): string | null | undefined => (b && t >= b.until && cur === b.icon ? b.was : undefined);
export const borrowIcon = (b: IconBack) => AsyncStorage.setItem(KEY, JSON.stringify(b)).catch(() => {});
export const keepIcon = () => AsyncStorage.removeItem(KEY).catch(() => {});
export async function returnIcon(state: 'active' | 'background') {
  const { Platform } = require('react-native'); if (Platform.OS === 'web' || (Platform.OS === 'ios') !== (state === 'active')) return;
  try { const b = JSON.parse((await AsyncStorage.getItem(KEY)) || 'null') as IconBack | null; if (!b) return; const M = require('expo-alternate-app-icons'); const to = backNow(b, M.getAppIconName?.() ?? null, Date.now()); if (Date.now() < b.until) return; await keepIcon(); if (to !== undefined) await M.setAlternateAppIcon(to); } catch {}
}
