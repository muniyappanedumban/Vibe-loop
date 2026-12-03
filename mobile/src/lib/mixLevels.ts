// RA2: how loud each sound of a joined video is, in percent, and whether the music fades. Pure (tested). The server mixes them (cutroom.py).
export type Levels = { clips: number; music: number; voice: number; fade: boolean };
export const LEVELS: Levels = { clips: 100, music: 50, voice: 100, fade: false };
export const FADE_SEC = 2;
const pct = (v: unknown, d: number, min: number) => (typeof v === 'number' && Number.isFinite(v) ? Math.min(100, Math.max(min, Math.round(v))) : d);
/** The server takes music and voice from 5% up; the clips' own sound may be off. */
export const readLevels = (v: any): Levels => ({ clips: pct(v?.clips, LEVELS.clips, 0), music: pct(v?.music, LEVELS.music, 5), voice: pct(v?.voice, LEVELS.voice, 5), fade: v?.fade === true });
export function mixBody(l: Levels, keepOriginal: boolean, musicId: string | null, voiceUrl: string | null) {
  if (!musicId && !voiceUrl) return null;
  return { ...(musicId ? { music: { soundId: musicId, volume: l.music / 100, ...(l.fade ? { fadeSec: FADE_SEC } : {}) } } : {}), ...(voiceUrl ? { voiceOver: { mediaUrl: voiceUrl, volume: l.voice / 100 } } : {}),
    keepOriginal, duck: true, originalVolume: l.clips / 100 };
}
/** Where a finger at `x` on a bar `w` wide puts the level: steps of 5. */
export const levelAt = (x: number, w: number, min: number) => Math.max(min, Math.min(100, Math.round((x / Math.max(1, w)) * 20) * 5));
