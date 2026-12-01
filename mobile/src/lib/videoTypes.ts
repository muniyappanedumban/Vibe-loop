// Owner 30 Nov: video posting per type, each turned on/off and length-capped by admin (server: vibeloop2 360be1a5).
// app-config: defaults.glow.videoTypes (enabled list; missing = all on) and limits.<type>VideoMaxSec (5..600).
// No type picked = a plain Drop, capped by limits.postVideoMaxSec as before. The server checks again on upload and post.
export const VIDEO_TYPES = [
  { key: 'shorts', label: 'Short', fallback: 60 }, { key: 'story', label: 'Story', fallback: 60 }, { key: 'vlog', label: 'Vlog', fallback: 600 },
  { key: 'promotion', label: 'Promotion', fallback: 60 }, { key: 'job', label: 'Job', fallback: 120 }, { key: 'other', label: 'Other', fallback: 60 },
] as const;
export type VideoType = typeof VIDEO_TYPES[number]['key'];
/** Server default (vibeloop2): promotion and job are off until the owner decides; an older config without the list gets the same. */
export const DEFAULT_VIDEO_TYPES = ['shorts', 'story', 'vlog', 'other'];
export const enabledVideoTypes = (list: unknown) => { const on = Array.isArray(list) ? list : DEFAULT_VIDEO_TYPES; return VIDEO_TYPES.filter(t => on.includes(t.key)); };
export function videoMaxSec(type: VideoType | null, limits: Record<string, unknown> | undefined, postMax: number) {
  if (!type) return postMax;
  const v = Number(limits?.[`${type}VideoMaxSec`]);
  const fb = VIDEO_TYPES.find(t => t.key === type)?.fallback ?? postMax;
  return Number.isFinite(v) && v > 0 ? v : fb;
}
/** Too long for the cap, unless the trim already brings it under (same 0.5 s grace as before). */
export const tooLong = (dur: number | undefined, trimmed: number | undefined, max: number) => (dur ?? 0) > max + 0.5 && (trimmed ?? dur ?? 0) > max + 0.5;
/** Friendly length: seconds only under a minute ("45s"), whole minutes as "1 min" / "10 min", else "1 min 30s". */
export const fmtDur = (sec: number) => { const s = Number.isFinite(sec) ? Math.max(0, Math.round(sec)) : 0; if (s < 60) return `${s}s`; const m = Math.floor(s / 60), r = s % 60; return r ? `${m} min ${r}s` : `${m} min`; };
