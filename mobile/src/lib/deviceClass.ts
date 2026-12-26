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
export const lowEndNow = (cfg: any): boolean => (cfg?.features?.skyline === true && isLowEnd()) || lowBatteryNow(cfg) || (cfg?.features?.handyFast === true && olderPhone());   // + low-battery mode (features.lowBatteryMode)
/** "Kind to old phones" (Handy answers, OFF): memory and age together say what the phone carries. The person can switch it off for themselves. */
function olderPhone(): boolean {
  if (process.env.EXPO_OS === 'web') return false;
  try { if (!require('../handy/store').handyOn('fast-kind-to-old-phones')) return false; const D = require('expo-device'), year = D.deviceYearClass; return D.totalMemory > 0 && year > 0 && require('../handy/lib/core').phoneFit(D.totalMemory / GB, year, 100) < 55; } catch { return false; }
}
import { lowBatteryNow } from './lowBattery';
