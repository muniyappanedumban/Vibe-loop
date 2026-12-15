// Clear sound and picture (owner approved 13 Dec; backend clear_sound.py). Pure rules: no screen, no network, tested without React.
// /app-config → sound is null while the main switch is off: then everything here answers as today's app does.
export type SoundRange = { volumeMax: number; headphonesMax: number; volumeStep: number; volumeStart: number; pictureMax: number; pictureStep: number };
export type SoundCfg = { calls: boolean; modes: boolean; boost: boolean; edit: boolean; picture: boolean; rji: boolean; compare?: boolean; notes?: boolean; watch?: boolean; headset?: boolean; strong?: boolean; place?: boolean; range: SoundRange };
export type Mode = 'normal' | 'headphones' | 'travel';
export type Clean = 'off' | 'normal' | 'strong';
export type Picture = 'auto' | 'clear' | 'save';
export type Tone = 'flat' | 'bass' | 'speech' | 'theatre' | 'night' | 'own';
/** Noise control: how loud it is around the person, chosen by them. An app can't cancel outside noise (only a headset can), so voices are lifted over it. */
export type Place = 'quiet' | 'busy' | 'loud';
export type Headset = 'none' | 'wired' | 'bluetooth';
/** auto: switch to the Headset mode while one is connected. notes: clean my voice notes. tone/own/watchVolume: while watching. */
export type SoundPrefs = { mode: Mode; clean: Clean; volume: number | null; picture: Picture; rji: boolean; auto: boolean; notes: boolean; tone: Tone; own: number[]; watchVolume: number | null; place: Place; /** Videos: the volume bar stands beside the speaker (features.videosSideVolume) */ bar: boolean };
export const PREFS: SoundPrefs = { mode: 'normal', clean: 'normal', volume: null, picture: 'auto', rji: false, auto: true, notes: true, tone: 'flat', own: [0, 0, 0, 0, 0], watchVolume: null, place: 'quiet', bar: true };   // volume null = the admin's starting volume

const one = <T extends string>(v: unknown, of: readonly T[], or: T): T => of.includes(v as T) ? v as T : or;
const pct = (v: unknown) => typeof v === 'number' && Number.isFinite(v) ? Math.max(0, Math.min(200, Math.round(v))) : null;
/** Whatever was saved on the phone, or sent by RAJI, as valid choices. */
export function cleanPrefs(v: any): SoundPrefs {
  return { mode: one(v?.mode, ['normal', 'headphones', 'travel'] as const, 'normal'), clean: one(v?.clean, ['off', 'normal', 'strong'] as const, 'normal'),
    volume: pct(v?.volume), watchVolume: pct(v?.watchVolume), auto: v?.auto !== false, notes: v?.notes !== false, tone: one(v?.tone, ['flat', 'bass', 'speech', 'theatre', 'night', 'own'] as const, 'flat'), place: one(v?.place, ['quiet', 'busy', 'loud'] as const, 'quiet'),
    own: Array.isArray(v?.own) && v.own.length === 5 && v.own.every((g: unknown) => Number.isInteger(g)) ? v.own.map((g: number) => Math.max(-8, Math.min(8, g))) : [0, 0, 0, 0, 0],
    picture: one(v?.picture, ['auto', 'clear', 'save'] as const, 'auto'), rji: v?.rji === true, bar: v?.bar !== false };
}
export const MIN_VOLUME = 50;
/** speaker: the sound really comes from the loudspeaker. At the ear, with a headset, or when we can't tell, the lower limit holds. */
export const volumeLimit = (r: SoundRange, speaker: boolean) => speaker ? r.volumeMax : Math.min(r.headphonesMax, r.volumeMax);
/** How much louder the chosen place makes the sound (percent); the admin's limits still hold. */
export const placeLift = (c: SoundCfg, p: SoundPrefs) => !c.place ? 0 : p.place === 'loud' ? 60 : p.place === 'busy' ? 30 : 0;
export const volumeNow = (c: SoundCfg, p: SoundPrefs, speaker: boolean) => c.boost ? Math.max(MIN_VOLUME, Math.min(volumeLimit(c.range, speaker), p.volume ?? c.range.volumeStart + placeLift(c, p))) : 100;
export const stepVolume = (c: SoundCfg, p: SoundPrefs, speaker: boolean, by: 1 | -1) => Math.max(MIN_VOLUME, Math.min(volumeLimit(c.range, speaker), volumeNow(c, p, speaker) + by * c.range.volumeStep));
/** The mode that counts now: a connected headset chooses its mode while the person left it at Normal. */
export const modeNow = (c: SoundCfg, p: SoundPrefs, h: Headset): Mode => !c.modes ? 'normal' : c.headset && p.auto && h !== 'none' && p.mode === 'normal' ? 'headphones' : p.mode;
/** While watching: five bands (dB) and the volume (%), inside the admin's limits. All at zero and 100 = as it was made. speaker false = a headset, or we can't tell. */
export function watchTune(c: SoundCfg | null, p: SoundPrefs, h: Headset): { eq: number[]; volume: number } {
  if (!c?.watch) return { eq: flat(), volume: 100 };
  const m = modeNow(c, p, h); const lift = placeLift(c, p);
  const eq = p.tone === 'own' ? p.own : p.tone === 'bass' ? BASS : p.tone === 'theatre' ? THEATRE : p.tone === 'night' ? NIGHT : p.tone === 'speech' || m === 'travel' || lift ? SPEECH : m === 'headphones' ? HEADSET : flat();
  return { eq, volume: Math.max(MIN_VOLUME, Math.min(volumeLimit(c.range, h === 'none'), p.watchVolume ?? Math.max(m === 'travel' ? 130 : 100, 100 + lift))) };
}
/** What choosing a mode sets. Travel: the strongest clean-up and louder speech. */
export const withMode = (p: SoundPrefs, mode: Mode): SoundPrefs => ({ ...p, mode, clean: mode === 'travel' ? 'strong' : 'normal', volume: mode === 'travel' ? 150 : null });

/** getUserMedia's audio part. Today's app asks for `true`; so do we until the switch is on. */
export function micAsk(c: SoundCfg | null, p: SoundPrefs, web: boolean): true | Record<string, unknown> {
  if (!c?.calls) return true;
  const on = p.clean !== 'off', strong = p.clean === 'strong';
  if (web) return { echoCancellation: true, noiseSuppression: on, autoGainControl: on, ...(strong ? { voiceIsolation: true } : {}) };   // an unknown name is ignored by the browser
  return { googEchoCancellation: true, googNoiseSuppression: on, googAutoGainControl: on, googHighpassFilter: on };
}
/** Limits for the person's own camera in a call; null = leave as today. The voice is never lowered for the picture. */
export function cameraAsk(c: SoundCfg | null, p: SoundPrefs): { maxBitrate: number; keep: 'balanced' | 'maintain-resolution' | 'maintain-framerate' } | null {
  if (!c?.picture) return null;
  return p.picture === 'clear' ? { maxBitrate: 2_500_000, keep: 'maintain-resolution' } : p.picture === 'save' ? { maxBitrate: 150_000, keep: 'maintain-framerate' } : { maxBitrate: 1_700_000, keep: 'balanced' };
}
/** The video quality to ask for, from the sizes on offer (lib/stream): the largest, the smallest, or automatic. */
export function qualityFor(p: Picture, renditions: string[]): string {
  const by = renditions.filter(x => /\d/.test(x)).sort((a, b) => parseInt(a, 10) - parseInt(b, 10));
  return p === 'auto' || !by.length ? 'auto' : p === 'clear' ? by[by.length - 1] : by[0];
}
/** RAJI's offer, after the person tapped yes: only what the admin allows. null = nothing to change. */
export function fromRji(c: SoundCfg | null, p: SoundPrefs, ask: any): SoundPrefs | null {
  if (!c?.rji || !p.rji) return null;
  if (c.modes && ['normal', 'headphones', 'travel'].includes(ask?.mode)) return withMode(p, ask.mode);
  if (c.boost && (ask?.louder === true || ask?.louder === false)) return { ...p, volume: stepVolume(c, p, false, ask.louder ? 1 : -1) };
  if (c.calls && ask?.clean === 'strong') return { ...p, clean: 'strong' };
  return null;
}

// ---- cleaning a video while making it (Post.edit: noise, eq, picture) ----
export type Noise = 'off' | 'less' | 'least';
export const BANDS = 5, EQ_MAX = 8, EQ_STEP = 2;
export const flat = (): number[] => Array(BANDS).fill(0);
export const HEADSET = [2, 1, 0, 1, 1];
export const BASS = [6, 4, 0, 0, 0], SPEECH = [-4, -2, 1, 4, 1], THEATRE = [5, 2, -1, 2, 4], NIGHT = [-6, -3, 1, 3, 0];
export const sameEq = (a: number[] | null | undefined, b: number[]) => (a ?? flat()).join() === b.join();
export const nudge = (eq: number[] | null | undefined, i: number, by: 1 | -1): number[] => (eq ?? flat()).map((g, j) => j === i ? Math.max(-EQ_MAX, Math.min(EQ_MAX, g + by * EQ_STEP)) : g);
export const pictureSteps = (r: SoundRange): number[] => { const out: number[] = []; for (let v = 0; v <= r.pictureMax; v += r.pictureStep) out.push(v); return out; };
