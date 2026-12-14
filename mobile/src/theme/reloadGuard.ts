/** The app restarts itself for a new look from the admin (theme, Skyline switch). Two answers that disagree could make it restart
 *  again and again. So: at most two such restarts in ten minutes; after that the new look is kept and shows at the next start. */
import AsyncStorage from '@react-native-async-storage/async-storage';
const KEY = 'vl.autoReloads'; export const WINDOW_MS = 10 * 60_000; export const MOST = 2;
/** The restarts still inside the window, and whether one more is allowed. Pure. */
export function allow(past: unknown, now: number): { ok: boolean; next: number[] } {
  const kept = (Array.isArray(past) ? past : []).filter((t): t is number => typeof t === 'number' && t <= now && now - t < WINDOW_MS);
  return kept.length >= MOST ? { ok: false, next: kept } : { ok: true, next: [...kept, now] };
}
/** Ask before an automatic restart. Notes the restart when it says yes. A storage fault says yes (as before this guard). */
export async function mayReload(now = Date.now()): Promise<boolean> {
  try { const raw = await AsyncStorage.getItem(KEY); const a = allow(raw ? JSON.parse(raw) : [], now); if (a.ok) await AsyncStorage.setItem(KEY, JSON.stringify(a.next)); return a.ok; } catch { return true; }
}
