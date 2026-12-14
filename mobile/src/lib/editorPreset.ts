// R171 editor presets: "Use as template" (GET /posts/{pid}/template, tab vibeloop7) hands NewPost
// { sound?: {id}, speed?: 0.5|0.75|1|1.25|1.5|2, look?: {lensId?, filterId?, params?} } as route.params.preset.
// Pure: what of it the composer may take. Anything unknown, out of range or not offered here is left out, so a preset
// from an older or newer server never sets something this app can't show. The sound itself is set by the caller through
// the sound picker (useSoundPick), so only its id is checked here.
export const PRESET_SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2] as const;
export type Taken = { speed?: number; lens?: string; soundId?: string };

export function readPreset(p: unknown, lensKeys: readonly string[]): Taken {
  if (!p || typeof p !== 'object' || Array.isArray(p)) return {};
  const o = p as Record<string, any>; const out: Taken = {};
  if (typeof o.speed === 'number' && (PRESET_SPEEDS as readonly number[]).includes(o.speed)) out.speed = o.speed;
  const lens = o.look && typeof o.look === 'object' ? o.look.lensId : undefined;
  if (typeof lens === 'string' && lens !== 'none' && lensKeys.includes(lens)) out.lens = lens;
  const sid = o.sound && typeof o.sound === 'object' ? o.sound.id : undefined;
  if (typeof sid === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(sid)) out.soundId = sid;
  return out;
}

/** The speed a newly added clip starts at: the preset's for a video, otherwise normal speed. */
export const startSpeed = (t: Taken, kind?: string) => (kind === 'video' && t.speed ? t.speed : 1);
