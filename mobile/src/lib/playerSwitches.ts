// R184 item 3 (owner list, vibeloop1): the presentation switches for every video player in one place. App-enforced by design:
// the server can't enforce autoplay or a speed chip (documented in the admin register, like adsManagerApp).
// Keys: playerSpeedChip (ON), playerAutoplay (ON), playerSoundOn (ON = sound on when a video starts, as today),
// playerCaptions (NEW, OFF: shows the existing caption tracks only; autoCaptions stays the generator).
import { useConfig } from './config';
import { switchesFrom, type PlayerSwitches } from './playerSwitchesModel';

export type { PlayerSwitches };

export function usePlayerSwitches(): PlayerSwitches {
  const f = useConfig(s => s.cfg.features as any) as Record<string, unknown> | undefined;      // the stored object: no new object per render
  return switchesFrom(f);
}
