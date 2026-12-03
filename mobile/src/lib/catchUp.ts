// Audit-A G9 catch-up mode: in the Circle feed (people you follow), a line "You're all caught up" where the Drops you
// haven't seen end and the ones from before your last visit start. OFF by default: admin switch features.catchUp, and the
// person can hide it for good from the line itself. The last visit is kept on this phone per account (no server change).
import AsyncStorage from '@react-native-async-storage/async-storage';

/** Index of the first Drop older than the last visit, when at least one newer Drop is above it; else -1. Pure, tested. */
export function catchUpIndex(list: { at?: number }[], since: number | null): number {
  if (!since) return -1;   // first visit: everything is new, no line
  const i = list.findIndex(p => typeof p.at === 'number' && p.at <= since);
  return i > 0 ? i : -1;
}
export const catchUpOn = (features: Record<string, unknown> | undefined | null, userOff: boolean) => features?.catchUp === true && !userOff;
const KEY = (acct: string) => `vl.catchup.${acct}`; const OFF = (acct: string) => `vl.catchup.off.${acct}`;
/** Reads the previous visit time and stores now as the next one. */
export async function takeLastVisit(acct: string, now = Date.now()): Promise<number | null> {
  const prev = Number(await AsyncStorage.getItem(KEY(acct)).catch(() => null)) || null;
  await AsyncStorage.setItem(KEY(acct), String(now)).catch(() => {});
  return prev;
}
export const catchUpUserOff = async (acct: string) => (await AsyncStorage.getItem(OFF(acct)).catch(() => null)) === '1';
export const hideCatchUp = (acct: string) => AsyncStorage.setItem(OFF(acct), '1').catch(() => {});
