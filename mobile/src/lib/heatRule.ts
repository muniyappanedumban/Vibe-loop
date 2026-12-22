// The heat rule alone, with no app imports, so it can be tested: hot when Android says SEVERE or worse, or the battery is 45 °C or more.
export const HOT_LEVEL = 3;      // PowerManager.THERMAL_STATUS_SEVERE
export const HOT_C = 45;
export const isHot = (on: boolean, h: { level: number; batteryC: number } | null): boolean => on && !!h && (h.level >= HOT_LEVEL || h.batteryC >= HOT_C);
