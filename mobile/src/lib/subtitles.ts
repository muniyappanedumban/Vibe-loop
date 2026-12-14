// R49 §7: SRT and VTT export from caption elements (start/end seconds + text). Pure (tested).
export type Cue = { start: number; end: number; text: string };
const p2 = (n: number) => String(n).padStart(2, '0');
const stamp = (s: number, sep: ',' | '.') => { const ms = Math.round(Math.max(0, s) * 1000); const h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60, sec = Math.floor(ms / 1000) % 60;
  return `${p2(h)}:${p2(m)}:${p2(sec)}${sep}${String(ms % 1000).padStart(3, '0')}`; };
const clean = (t: string) => t.replace(/\r/g, '').replace(/\n{2,}/g, '\n').split('--!>').join('→').split('-->').join('→').trim();
const usable = (cs: Cue[]) => cs.filter(c => c.end > c.start && clean(c.text)).sort((a, b) => a.start - b.start);
export const toSrt = (cs: Cue[]) => usable(cs).map((c, i) => `${i + 1}\n${stamp(c.start, ',')} --> ${stamp(c.end, ',')}\n${clean(c.text)}\n`).join('\n');
export const toVtt = (cs: Cue[]) => `WEBVTT\n\n${usable(cs).map(c => `${stamp(c.start, '.')} --> ${stamp(c.end, '.')}\n${clean(c.text)}\n`).join('\n')}`;
/** Two-line bilingual cue: the spoken line and its translation. */
export const bilingual = (a: Cue[], b: Cue[]): Cue[] => a.map(c => { const t = b.find(x => x.start < c.end && x.end > c.start); return { ...c, text: t ? `${c.text}\n${t.text}` : c.text }; });
