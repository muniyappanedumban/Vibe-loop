/** Breaks text into lines for a drawing, which can't wrap by itself: at spaces, a longer word is cut, what doesn't fit ends with …. Whole characters only. */
export function cardLines(text: string, width: number, max: number): string[] {
  const out: string[] = []; let line = '';
  const seg = (Intl as any).Segmenter ? new (Intl as any).Segmenter() : null;   // a Tamil or Hindi letter with its vowel sign is one character
  const chars = (s: string): string[] => (seg ? Array.from(seg.segment(s), (x: any) => x.segment) : Array.from(s));
  for (let word of text.trim().split(/\s+/).filter(Boolean)) {
    if (line && chars(`${line} ${word}`).length > width) { out.push(line); line = ''; }
    while (!line && chars(word).length > width) { const c = chars(word); out.push(c.slice(0, width).join('')); word = c.slice(width).join(''); }
    line = line ? `${line} ${word}` : word;
  }
  if (line) out.push(line);
  return out.length <= max ? out : [...out.slice(0, max - 1), `${chars(out[max - 1]).slice(0, width - 1).join('')}…`];
}
