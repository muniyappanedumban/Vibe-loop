// Pure part of on-phone transcription (no react-native import, so node tests can load it).
export type PhoneText = { text: string; confidence: number | null };
/** The best result of a finished recognition: the last final result's top alternative. */
export function bestOf(results: { transcript?: string; confidence?: number }[] | undefined): PhoneText | null {
  const r = results?.[0]; if (!r || typeof r.transcript !== 'string') return null;
  const c = typeof r.confidence === 'number' && r.confidence >= 0 && r.confidence <= 1 ? r.confidence : null;
  return { text: r.transcript.trim(), confidence: c };
}
