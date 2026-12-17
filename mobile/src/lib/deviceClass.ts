// R190 low-end phones (expo-device, owner approved 11 Dec): under 3 GB of memory, or a year class before 2018. Read once per launch.
// Unknown (no module, web, a value the phone doesn't give) = not low-end, so motion is exactly as before.
const GB = 1024 ** 3;
export function isLowEndFrom(totalMemory: number | null | undefined, yearClass: number | null | undefined): boolean {
  return (typeof totalMemory === 'number' && totalMemory > 0 && totalMemory < 3 * GB) || (typeof yearClass === 'number' && yearClass > 0 && yearClass < 2018);
}
let cached: boolean | null = null;
export function isLowEnd(): boolean {
  if (cached !== null) return cached;
  try { const D = process.env.EXPO_OS === 'web' ? { totalMemory: ((globalThis as any).navigator?.deviceMemory ?? 0) * GB, deviceYearClass: null } : require('expo-device');      // what expo-device reads in a browser, without its list of phones
    cached = isLowEndFrom(D?.totalMemory, D?.deviceYearClass); } catch { cached = false; }
  return cached;
}
/** Low-end matters only while the Skyline design is on (features.skyline). */
export const lowEndNow = (cfg: any): boolean => (cfg?.features?.skyline === true && isLowEnd()) || lowBatteryNow(cfg);   // + low-battery mode (features.lowBatteryMode)
import { lowBatteryNow } from './lowBattery';
