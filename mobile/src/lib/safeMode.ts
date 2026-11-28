// CAT10K M092.A05 safe mode (vibeloop4): if the app crashes twice in a row before it has run for 30 seconds, the next
// launch starts in safe mode — the server theme isn't applied and optional extras (Our apps, mindful pause) stay off —
// with a banner to leave it. A clean 30-second run resets the counter. Nothing is deleted; it only skips optional parts.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { catalogOn, itemId } from './catalog10k';

const KEY = 'vibeloop.crashStreak';
export const useSafeMode = create<{ on: boolean }>(() => ({ on: false }));
let checked = false;
export async function initSafeMode() {
  if (checked) return; checked = true;
  const n = Number(await AsyncStorage.getItem(KEY).catch(() => '0')) || 0;
  if (n >= 2 && catalogOn(itemId(92, 5, 1), 'glow')) useSafeMode.setState({ on: true });
  setTimeout(() => { AsyncStorage.setItem(KEY, '0').catch(() => {}); }, 30_000);   // survived 30 s → not a crash loop
}
export function noteFatalCrash() { AsyncStorage.getItem(KEY).then(v => AsyncStorage.setItem(KEY, String((Number(v) || 0) + 1))).catch(() => {}); }
export function leaveSafeMode() { AsyncStorage.setItem(KEY, '0').catch(() => {}); useSafeMode.setState({ on: false }); }
export const inSafeMode = () => useSafeMode.getState().on;
