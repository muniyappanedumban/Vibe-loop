// Low-battery mode (owner decision 14, L1730; features.lowBatteryMode, OFF; expo-battery). When the battery is at or under
// limits.lowBatteryPct (admin, default 20) and not charging, or the phone's own power saver is on: videos don't start by
// themselves and animations go still (the low-end path). Unknown (web, no module) = not low, so nothing changes.
export function isLowFrom(level: number | null | undefined, charging: boolean, powerSaver: boolean, pct: number): boolean {
  if (powerSaver) return true;
  return !charging && typeof level === 'number' && level >= 0 && level * 100 <= pct;
}
let low = false, started = false; const subs = new Set<() => void>();
let level: number | null = null, charging = false, saver = false, pctNow = 20;
const set = () => { const v = isLowFrom(level, charging, saver, pctNow); if (v !== low) { low = v; subs.forEach(f => f()); } };
/** Starts reading the battery once (only after the switch is seen on). */
export function watchBattery(pct: number) {
  pctNow = pct; if (started) return set(); started = true;
  let B: any; try { B = require('expo-battery'); } catch { return; }
  const safe = (p: Promise<any> | undefined, f: (v: any) => void) => { p?.then(f, () => {}).then(set); };
  safe(B.getBatteryLevelAsync?.(), v => { level = v; }); safe(B.getBatteryStateAsync?.(), s => { charging = s === B.BatteryState?.CHARGING || s === B.BatteryState?.FULL; });
  safe(B.isLowPowerModeEnabledAsync?.(), v => { saver = !!v; });
  try { B.addBatteryLevelListener?.((e: any) => { level = e?.batteryLevel; set(); }); B.addBatteryStateListener?.((e: any) => { charging = e?.batteryState === B.BatteryState?.CHARGING || e?.batteryState === B.BatteryState?.FULL; set(); }); B.addLowPowerModeListener?.((e: any) => { saver = !!e?.lowPowerMode; set(); }); } catch {}
}
/** True only while the admin switch is on and the battery is low. */
/** The person's own choice (owner yes, 13 Dec; settings.lowBattery): 'auto' follows the battery as above, 'on' is always on, 'off' never. Only while the admin switch is on. */
export type LowBatteryPref = 'off' | 'on' | 'auto';
export const lowBatteryPrefOf = (v: unknown): LowBatteryPref => v === 'off' || v === 'on' ? v : 'auto';
let pref: LowBatteryPref = 'auto';
export function setLowBatteryPref(v: unknown) { const p = lowBatteryPrefOf(v); if (p !== pref) { pref = p; subs.forEach(f => f()); } }
export const lowWith = (on: boolean, p: LowBatteryPref, batteryLow: boolean): boolean => on && (p === 'on' || (p === 'auto' && batteryLow));
/** True only while the admin switch is on and (the battery is low, or the person keeps the mode on). */
export const lowBatteryNow = (cfg: any): boolean => { const on = cfg?.features?.lowBatteryMode === true; if (on) watchBattery(Number(cfg?.limits?.lowBatteryPct) || 20); return lowWith(on, pref, low); };
export const onBatteryChange = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
/** The battery by itself, for things that are costly on every phone (the moving chat wallpaper), whatever the low-battery mode says. */
export const batteryLow = () => low || pref === 'on';
