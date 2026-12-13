// The one switch every motion asks, pure (no catalogue import), so the Reduce Motion sweep can test the whole catalogue
// (test/reduceMotionAll.test.ts). lib/motion.tsx supplies the catalogue row; motionAllowed() there is the only caller in the app.
import { motionLevel, NO_PICKS, type MotionPicks } from './motionRules';
export type Row = { key: string; area: string; default: boolean; upload?: boolean; heavy?: boolean };
/** lowEnd: this phone is a low-end one (lib/deviceClass). A place marked heavy stays still there unless the admin allows heavy motion on
 *  low-end phones (motion.heavyLowEnd, R190; default OFF). Unknown device class = not low-end = today's answer. */
export function placeAllowed(r: Row | undefined, cfg: any, key: string, reduced: boolean, picks: MotionPicks = NO_PICKS, lowEnd = false): boolean {
  if (!r || reduced) return false;
  if (cfg?.motion?.master === false) return false;   // R124 (vibeloop5 5fb0019c3): the app-wide kill switch, games included
  if (lowEnd && r.heavy && cfg?.motion?.heavyLowEnd !== true) return false;   // R190: heavy motion stays still on low-end phones
  const mod = key.startsWith('hush.') ? 'chat' : 'social';
  if (cfg?.theme?.[mod]?.motion?.enabled === false) return false;
  // R114 port (motionRules): admin "reduced" and the person's own choice (only while admin lets people choose). A place moves only at
  // 'full'; with cfg.motion.reduced and userControl off (the default) this is exactly today's answer.
  if (motionLevel(cfg, mod, picks, reduced) !== 'full') return false;
  const m = cfg?.motion ?? {};
  if (m.areas?.[r.area] === false) return false;
  const p = m.places?.[key];
  return typeof p === 'boolean' ? p : r.default;
}

/** R165: the admin turned this place off by its own key. No entry = false = today's behaviour. */
export const adminStill = (cfg: any, key: string): boolean => cfg?.motion?.places?.[key] === false;
