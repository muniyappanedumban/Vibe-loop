// L1383 quotes (features.autoQuotes, OFF): lines worth quoting from a posted video, taken from its own captions
// (typed by the author, or made by our own whisper: captions.py) and the highlights' energy curve (video_ops kind
// "story"). Pure: no model, nothing invented; every quote is a caption line exactly as it is, with its time.
export type CapLine = { text: string; at: number; until?: number | null };
export type Quote = { text: string; at: number; until: number };
const WORDS = (s: string) => s.trim().split(/\s+/).filter(Boolean).length;

/** Up to `most` caption lines of 5–30 words, scored by the mean energy while they are spoken (or by length when there
 *  is no curve), never the same text twice, returned in time order. */
export function quotesOf(caps: CapLine[], energy: number[], most = 3): Quote[] {
  const seen = new Set<string>(); const scored: { q: Quote; s: number }[] = [];
  for (const c of caps) {
    const text = (c.text ?? '').replace(/\s+/g, ' ').trim(); const n = WORDS(text);
    if (n < 5 || n > 30 || !Number.isFinite(c.at) || c.at < 0) continue;
    const key = text.toLowerCase(); if (seen.has(key)) continue; seen.add(key);
    const until = Number.isFinite(c.until as number) && (c.until as number) > c.at ? (c.until as number) : c.at + 3;
    const seg = energy.slice(Math.floor(c.at), Math.max(Math.floor(c.at) + 1, Math.ceil(until)));
    const s = seg.length ? seg.reduce((a, b) => a + b, 0) / seg.length : energy.length ? 0 : n / 30;   // past the curve's end: 0; length only when there is no curve at all
    scored.push({ q: { text, at: c.at, until }, s });
  }
  return scored.sort((a, b) => b.s - a.s || a.q.at - b.q.at).slice(0, most).map(x => x.q).sort((a, b) => a.at - b.at);
}
