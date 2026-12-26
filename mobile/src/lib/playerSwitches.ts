// R184 item 3 (owner list, vibeloop1): the presentation switches for every video player in one place. App-enforced by design:
// the server can't enforce autoplay or a speed chip (documented in the admin register, like adsManagerApp).
// Keys: playerSpeedChip (ON), playerAutoplay (ON), playerSoundOn (ON = sound on when a video starts, as today),
// playerCaptions (NEW, OFF: shows the existing caption tracks only; autoCaptions stays the generator).
import { useEffect, useState } from 'react';
import { useConfig } from './config';
import { lowBatteryNow, onBatteryChange } from './lowBattery';
import { onSignal, videosWait } from './lowSignal';
import { switchesFrom, type PlayerSwitches } from './playerSwitchesModel';

export type { PlayerSwitches };

export function usePlayerSwitches(): PlayerSwitches {
  const f = useConfig(s => s.cfg.features as any) as Record<string, unknown> | undefined;      // the stored object: no new object per render
  const low = useConfig(s => lowBatteryNow(s.cfg)); const weak = useConfig(s => videosWait(s.cfg)); const [, tick] = useState(0); useEffect(() => onBatteryChange(() => tick(n => n + 1)), []); useEffect(() => onSignal(() => tick(n => n + 1)), []);
  const sw = switchesFrom(f); return low || weak ? { ...sw, autoplay: false } : sw;      // low-battery mode and a weak signal: videos wait for a tap
}
