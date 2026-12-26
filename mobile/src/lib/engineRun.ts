// How one of the social engines runs now: the admin's choice for it (Admin, Social engines: full speed, power saver or frozen), the wish for less motion on this phone, and a low battery.
import { useEffect, useMemo, useState } from 'react';
import { useConfig } from './config';
import { paceOf, runOf } from './engineValues';
import { batteryLow, onBatteryChange } from './lowBattery';
import { useStillFor } from './motion';
import type { LiveKey } from './liveEngines';
import type { EngineName } from './socialEngines.data';
/** still: nothing moves by itself. save: nothing moves for ever, and what is drawn again and again is drawn about ten times a second (`gap`). What a finger starts still answers. */
export function useEngineRun(key: EngineName | LiveKey): { still: boolean; save: boolean; /** the battery is low */ low: boolean; gap: (ms: number) => number } {
  const less = useStillFor('glow.filter_swipe'), run = useConfig(c => runOf(key, (c.cfg.defaults as any)?.social)); const [low, setLow] = useState(batteryLow);
  useEffect(() => onBatteryChange(() => setLow(batteryLow())), []);
  const still = less || run === 'still', save = !still && (low || run === 'save');
  return useMemo(() => ({ still, save, low, gap: (ms: number) => paceOf(save, ms) }), [still, save, low]);
}
