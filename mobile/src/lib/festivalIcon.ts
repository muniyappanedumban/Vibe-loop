// The festival icon on the phone's home screen is chosen by the person, for the festival only: afterwards the icon they had comes back.
// Android may close an app whose icon changes, so there it waits until the app is left; an iPhone allows it only while the app is open, and says so itself.
import AsyncStorage from '@react-native-async-storage/async-storage';
const KEY = 'vl.icon.back';
export type IconBack = { icon: string; was: string | null; until: number };
/** The icon to give back now, or undefined: nothing was borrowed, the festival still goes on, or they chose another icon meanwhile. Pure. */
export const backNow = (b: IconBack | null, cur: string | null, t: number): string | null | undefined => (b && t >= b.until && cur === b.icon ? b.was : undefined);
/** The note to keep when a festival's icon is taken: while one is borrowed already, the person's own icon is the one from the first note. Pure. */
export const loan = (old: IconBack | null, cur: string | null, icon: string, until: number): IconBack => ({ icon, was: old && cur === old.icon ? old.was : cur === icon ? null : cur, until });
const read = async (): Promise<IconBack | null> => { try { return JSON.parse((await AsyncStorage.getItem(KEY)) || 'null'); } catch { return null; } };
/** Takes a festival's icon: the note is kept before the icon changes, so it always finds its way back; if the change fails the note is as before. */
export async function borrowIcon(icon: string, until: number, M: any) {
  const old = await read(); await AsyncStorage.setItem(KEY, JSON.stringify(loan(old, M.getAppIconName?.() ?? null, icon, until)));
  try { await M.setAlternateAppIcon(icon); } catch (e) { await (old ? AsyncStorage.setItem(KEY, JSON.stringify(old)) : AsyncStorage.removeItem(KEY)).catch(() => {}); throw e; }
}
export const keepIcon = () => AsyncStorage.removeItem(KEY).catch(() => {});
export async function giveBack(b: IconBack, M: any) { const to = backNow(b, M.getAppIconName?.() ?? null, Date.now()); if (to !== undefined) await M.setAlternateAppIcon(to); await keepIcon(); }
export async function returnIcon(state: 'active' | 'background') {
  const { Platform } = require('react-native'); if (Platform.OS === 'web' || (Platform.OS === 'ios') !== (state === 'active')) return;
  try { const b = await read(); if (!b || Date.now() < b.until) return; const M = require('expo-alternate-app-icons'); await giveBack(b, M); } catch {}      // it failed (a phone just waking): the note stays and the next time tries again
}
