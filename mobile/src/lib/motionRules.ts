// Who decides whether something moves. Order: the phone's own Reduce Motion (no switch here may override it) -> admin
// master of the module -> admin "reduced" -> the person's own choice, only while admin lets people choose -> area -> place.
export type MotionMod = 'social' | 'chat';               // Glow | Hush
export type MotionPick = 'on' | 'reduced' | 'off';
export type MotionPicks = { social: MotionPick; chat: MotionPick };
export const MOTION_MODS: { key: MotionMod; label: string }[] = [{ key: 'social', label: 'Glow' }, { key: 'chat', label: 'Hush' }];
export type MotionRow = { key: string; area: string; default: boolean; heavy?: boolean };

/** Shared places (both.*, admin.* and others) follow the side the person is in now. */
export const modOf = (key: string, here: MotionMod = 'social'): MotionMod => (key.startsWith('hush.') ? 'chat' : key.startsWith('glow.') ? 'social' : here);
/** The person's row in Settings is shown only for a module where admin allows it and has not already switched motion off. */
export const pickShown = (cfg: any, mod: MotionMod) => cfg?.motion?.userControl?.[mod] === true && cfg?.theme?.[mod]?.motion?.enabled !== false;
export const cleanPicks = (v: any): MotionPicks => {
  // Nothing saved = on. Saved but unreadable = reduced: a choice can only lower.
  const bad = v !== null && v !== undefined && (typeof v !== 'object' || Array.isArray(v));
  const one = (x: any): MotionPick => (bad ? 'reduced' : x === undefined || x === 'on' ? 'on' : x === 'off' ? 'off' : 'reduced');
  return { social: one(v?.social), chat: one(v?.chat) };
};
/** off = nothing moves. reduced = a screen may still fade in softly; nothing travels, bounces, loops or bursts. full = as designed. */
export function motionLevel(cfg: any, mod: MotionMod, picks: MotionPicks, phone: boolean): 'full' | 'reduced' | 'off' {
  if (phone || cfg?.theme?.[mod]?.motion?.enabled === false) return 'off';
  const pick = pickShown(cfg, mod) ? picks[mod] : 'on';
  if (pick === 'off') return 'off';
  return cfg?.motion?.reduced?.[mod] === true || pick === 'reduced' ? 'reduced' : 'full';
}
/** Curated 044: what every helper without a catalogue key asks (press, fade-in, count-up, games…): the phone, the app-wide switch, admin
 *  "reduced" and the person's own choice for the side they are in. Nothing set = only the phone's setting counts, as before. */
export const allStill = (cfg: any, here: MotionMod, picks: MotionPicks, phone: boolean): boolean => phone || cfg?.motion?.master === false || motionLevel(cfg, here, picks, phone) !== 'full';
/** Shown before there is a side, or while the side changes: the stricter of the two, never a guess. */
export const BOTH_SIDES = new Set(['both.glow_hush_switch', 'both.launch_logo', 'both.sign_in_otp_boxes', 'both.otp_success', 'both.maintenance_screen', 'both.update_required']);
const sides = (key: string, here: MotionMod): MotionMod[] => (BOTH_SIDES.has(key) ? ['social', 'chat'] : [modOf(key, here)]);
/** The admin switch of the place itself, for something that is more than movement (a layout): Reduce Motion doesn't change it. */
export const placeOn = (cfg: any, row: MotionRow | undefined): boolean => { if (!row || cfg?.motion?.areas?.[row.area] === false) return false; const p = cfg?.motion?.places?.[row.key]; return typeof p === 'boolean' ? p : row.default; };
/** A place moves only at full. At reduced it stands still and the plain content is shown. */
export function placeMoves(cfg: any, row: MotionRow | undefined, picks: MotionPicks, phone: boolean, here: MotionMod = 'social'): boolean {
  if (!row || sides(row.key, here).some(m => motionLevel(cfg, m, picks, phone) !== 'full')) return false;
  if (cfg?.motion?.areas?.[row.area] === false) return false;
  const p = cfg?.motion?.places?.[row.key];
  return typeof p === 'boolean' ? p : row.default;
}

export const NO_PICKS: MotionPicks = { social: 'on', chat: 'on' };
export const cleanAll = (v: any): Record<string, MotionPicks> => (v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, cleanPicks(x)])) : {});
export const onlyOf = (by: Record<string, MotionPicks>, ids: string[]) => Object.fromEntries(Object.entries(by).filter(([k]) => ids.includes(k)));
