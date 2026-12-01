// R49 §11 chat-based editing WITHOUT AI: plain rules turn a typed command (English, Tamil, Hindi words) into timeline edits.
// Unknown commands are said back as "not understood" — nothing is guessed. Pure (tested).
import { type Hist, onTrack, add, remove, resize, type Track } from './timeline';
export type Cmd = { kind: 'captionSize'; size: 'bigger' | 'smaller' } | { kind: 'trimTo'; seconds: number } | { kind: 'removeTrack'; track: Track } | { kind: 'addTitle'; text: string } | { kind: 'unknown' };
const RX: [RegExp, (m: RegExpMatchArray) => Cmd][] = [
  [/\b(bigger|larger|big)\b.*\bcaption|caption.*\b(bigger|larger)\b|பெரிய.*(எழுத்து|caption)|बड़ा.*(कैप्शन|caption)/i, () => ({ kind: 'captionSize', size: 'bigger' })],
  [/\b(smaller|small)\b.*\bcaption|caption.*\bsmaller\b/i, () => ({ kind: 'captionSize', size: 'smaller' })],
  [/\b(\d{1,3})\s*(?:-|\s)?(?:sec|second|seconds|s)\b.*\b(version|cut|video)\b|make it (\d{1,3})\s*s/i, m => ({ kind: 'trimTo', seconds: Number(m[1] ?? m[3]) })],
  [/\bremove\b.*\b(music|sound effects?|sfx|b-?roll|overlays?)\b/i, m => ({ kind: 'removeTrack', track: (({ music: 'music', 'sound effect': 'sfx', 'sound effects': 'sfx', sfx: 'sfx', broll: 'broll', 'b-roll': 'broll', overlay: 'overlay', overlays: 'overlay' } as Record<string, Track>)[m[1].toLowerCase()] ?? 'sfx') })],
  [/\b(?:add|put)\b.*\btitle\b[:\s]+["“]?(.{1,60}?)["”]?$/i, m => ({ kind: 'addTitle', text: m[1].trim() })],
];
export const parse = (text: string): Cmd => { for (const [rx, f] of RX) { const m = text.trim().match(rx); if (m) return f(m); } return { kind: 'unknown' }; };
/** Apply only what was asked; everything else stays. Returns the new history and a sentence for the person. */
export function apply(h: Hist, c: Cmd): { h: Hist; said: string } {
  switch (c.kind) {
    case 'captionSize': { let n = h; for (const e of onTrack(h.now, 'captions')) { const sz = Number((e.data?.size as number) ?? 28); n = { ...n, now: { ...n.now, els: n.now.els.map(x => (x.id === e.id && !x.locked ? { ...x, data: { ...x.data, size: Math.max(12, Math.min(96, sz + (c.size === 'bigger' ? 6 : -6))) } } : x)) } }; }
      return { h: n === h ? h : { past: [...h.past, h.now].slice(-50), now: n.now, future: [] }, said: `Captions made ${c.size}.` }; }
    case 'trimTo': { if (c.seconds < 1 || c.seconds >= h.now.duration) return { h, said: `The video is already ${Math.round(h.now.duration)} s.` }; let n = h;
      for (const e of h.now.els.filter(x => !x.deleted)) { if (e.start >= c.seconds) n = remove(n, e.id); else if (e.end > c.seconds) n = resize(n, e.id, 'end', c.seconds); }
      return { h: { ...n, now: { ...n.now, duration: c.seconds } }, said: `Cut to ${c.seconds} seconds. Undo brings it back.` }; }
    case 'removeTrack': { let n = h; for (const e of onTrack(h.now, c.track)) n = remove(n, e.id); return { h: n, said: n === h ? 'Nothing there to remove.' : 'Removed — Undo brings it back.' }; }
    case 'addTitle': return { h: add(h, { track: 'motion', start: 0, end: Math.min(3, h.now.duration), label: c.text, data: { kind: 'title' } }), said: `Title “${c.text}” added at the start.` };
    default: return { h, said: 'Not understood yet. Try: “bigger captions”, “make a 30 second version”, “remove music”, “add title: Namma Ooru”.' };
  }
}
