/** L1636: the translated line with the same start as the original, with the original under it (alt).
 *  A machine track the author hasn't saved is never shown; a missing, empty or identical line keeps the original. */
type Line = { text: string; at: number; alt?: string };
export const trackLine = <C extends Line>(track: { captions?: Line[]; machine?: boolean } | null | undefined, c: C): C => {
  if (!track || track.machine) return c;
  const x = (track.captions ?? []).find(y => y.at === c.at);
  return x && x.text.trim() && x.text.trim() !== c.text.trim() ? { ...c, text: x.text, alt: c.text } : c;
};

/** 134 → "2:14", 3725 → "1:02:05" (item 30 resume chip). */
export const mmss = (sec: number) => { const n = Math.max(0, Math.floor(sec)), h = Math.floor(n / 3600), m = Math.floor((n % 3600) / 60), x = String(n % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
