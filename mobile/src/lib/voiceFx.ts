// Voice changer for a video's own sound (A/M26, backend voice_effects.py; features.voiceEffects, strict OFF). Pure: no screen, no network.
export type Voice = 'deep' | 'high' | 'robot' | 'echo';
export const VOICES: Voice[] = ['deep', 'high', 'robot', 'echo'];
const HOLD = 253_402_300_798_000;   // voice_effects.HOLD: "until the effect is made", never a real time
export const voiceOf = (e: any): Voice | null => (VOICES.includes(e?.voice) ? e.voice : null);
/** The author's own Drop that waits for its voice effect. Nobody else can see or hear it. */
export const waitsForVoice = (p: any): boolean => !!p?.scheduled && p.publishAt === HOLD && !!voiceOf(p.edit);
export const voiceFailed = (p: any): boolean => waitsForVoice(p) && ['failed', 'skipped'].includes(p.edit.render);
/** A chosen voice is never dropped quietly: the real one would go out. What stands in the way is said instead. */
export type VoiceStop = 'blink' | 'one' | 'collab' | null;
export const voiceStop = (e: any, x: { mode: string; items: number; collab: string }): VoiceStop =>
  !voiceOf(e) ? null : x.mode !== 'post' ? 'blink' : x.items !== 1 ? 'one' : x.collab.trim() ? 'collab' : null;
