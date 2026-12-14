// L992 Namma Voice (features.nammaVoice, OFF; on audio Drops, features.audioPosts): public audio Drops tagged with an Indian language.
// Pure helpers; the shelf comes from GET /namma-voice?lang=&before=&limit=, a Drop is tagged with POST /namma-voice/tag {postId, lang}.
export { pulseLangs as nammaLangs, mergePulse as mergeNamma } from './languagePulse';

export function nammaPath(lang: string, before?: string | null, limit = 20): string {
  const n = Math.max(1, Math.min(50, Math.floor(limit) || 20));
  return `/namma-voice?lang=${encodeURIComponent(lang)}&limit=${n}${before ? `&before=${encodeURIComponent(before)}` : ''}`;
}

/** Both switches must be on: Namma Voice lives on audio Drops. */
export function nammaOn(features: Record<string, unknown> | null | undefined): boolean {
  return features?.nammaVoice === true && features?.audioPosts === true;
}

/** A recording may be posted when it has some length and is not longer than the limit. */
export function nammaFits(durationSec: number, maxSec: number): boolean {
  return durationSec > 0 && durationSec <= maxSec + 0.5;
}
