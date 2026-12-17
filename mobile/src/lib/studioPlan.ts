// Creator Studio 1.0: puts the chosen suggestions of an edit plan (backend/app/studio_smart.py) on the project. Pure (tested). Times in a suggestion
// are those of the file, so it doesn't matter what was cut before. One plan is one step back.
import * as E from './studioEdit';
export type Edit = { op: string; url?: string; from?: number; to?: number; [k: string]: any };
export type Step = { id: string; kind: string; says: string; why: string; on: boolean; saves: number; edits: Edit[] };
export type Style = { id?: string; name: string; version?: number; shotSec?: number | null; capWords: number; captions?: E.CapLook | null; look?: E.Look | null; musicGain?: number | null; shape?: E.Shape | null; zoom?: boolean };

/** Where a moment of a file stands in the film (the first clip that shows it); null: it isn't in the film. */
export function film(p: E.Project, url: string, src: number): number | null {
  const s = E.starts(p.clips);
  for (const [i, c] of p.clips.entries()) if (c.kind === 'video' && c.url === url && src >= c.start - 0.001 && src <= c.end + 0.001) return s[i] + (c.reverse ? c.end - src : src - c.start) / c.speed;
  return null;
}
/** Takes one stretch of a file out of every clip that shows it. */
export function cutOut(p: E.Project, url: string, from: number, to: number): E.Project {
  let hit = false; const cs: any[] = p.clips.flatMap((c): any[] => {
    const a = Math.max(c.start, from), b = Math.min(c.end, to); if (c.kind !== 'video' || c.url !== url || b - a < 0.05) return [c]; hit = true;
    const parts = [[c.start, a], [b, c.end]].filter(([x, y]) => y - x >= E.MIN); if (c.reverse) parts.reverse();
    return parts.map(([x, y], i) => ({ ...c, id: i ? E.id() : c.id, of: c.id, start: x, end: y, join: i === parts.length - 1 ? c.join : 'none', fadeIn: i ? 0 : c.fadeIn, fadeOut: i === parts.length - 1 ? c.fadeOut : 0 }));
  });
  return hit && cs.length ? E.follow(p, cs) : p;
}
const one = (p: E.Project, e: Edit): E.Project => {
  switch (e.op) {
    case 'cut': return cutOut(p, e.url!, e.from!, e.to!);
    case 'captions': { const all = E.total(p.clips); return (e.items as any[]).reduce((q: E.Project, i) => { const a = film(p, e.url!, i.from), b = film(p, e.url!, i.until); if (a === null) return q; const until = Math.min(all, b !== null && b > a ? b : a + (i.until - i.from));
      return until - a < 0.1 ? q : E.addItem(q, 'captions', { at: a, until, text: i.text, ...(i.words ? { words: i.words.map((x: any) => ({ at: Math.max(a, film(p, e.url!, x.at) ?? a) })) } : {}) }); }, p); }
    case 'clean': return { ...p, clips: p.clips.map(c => (c.kind === 'video' ? { ...c, clean: true } : c)) };
    case 'music': return { ...p, tracks: p.tracks.map(t => (t.kind === 'music' && !t.locked ? { ...t, items: t.items.map(i => ({ ...i, gain: Math.max(-40, Math.min(6, (i.gain ?? -12) + e.by)) })) } : t)) };
    case 'shape': return { ...p, shape: e.shape };
    case 'extra': { const a = film(p, e.url!, e.from!); return a === null ? p : E.addItem(p, 'broll', { at: a, until: Math.min(E.total(p.clips), a + (e.to! - e.from!)), src: e.src, name: e.name, from: 0, w: 1, x: 0.5, y: 0.5 }); }
    case 'zoom': { const cut = (q: E.Project, x: number) => { const t = film(q, e.url!, x); return t === null ? q : E.split(q, t); }; const q = cut(cut(p, e.from!), e.to!);
      return { ...q, clips: q.clips.map(c => (c.kind === 'video' && c.url === e.url && c.start >= e.from! - 0.05 && c.end <= e.to! + 0.05 ? { ...c, zoomTo: Math.min(4, c.zoom + 0.2) } : c)) }; }
    case 'style': { const s = e.style as Partial<Style>; return { ...p, ...(s.captions ? { captions: s.captions } : {}), ...(s.shape ? { shape: s.shape } : {}), clips: s.look ? p.clips.map(c => ({ ...c, look: s.look! })) : p.clips,
      tracks: typeof s.musicGain === 'number' ? p.tracks.map(t => (t.kind === 'music' ? { ...t, items: t.items.map(i => ({ ...i, gain: s.musicGain })) } : t)) : p.tracks }; }
    case 'short': { const all = E.total(p.clips); if (all <= e.seconds) return p; const a = E.at(p.clips, e.seconds), s = E.starts(p.clips), d = e.seconds - s[a.i], c = p.clips[a.i]; if (d < 0.1) return E.follow(p, p.clips.slice(0, a.i));
      const last = { ...c, join: 'none' as const, ...(c.kind !== 'video' ? { end: c.start + d } : c.reverse ? { start: a.src } : { end: a.src }) }; return E.follow(p, [...p.clips.slice(0, a.i), last]); }
    default: return p;      // a note, or something a newer server knows
  }
};
/** Words first (their times need every clip still there), then the cuts they follow, the rest after; "end at" last. */
const ORDER = ['captions', 'extra', 'zoom', 'cut', 'clean', 'music', 'shape', 'style', 'short'];
export function apply(p: E.Project, steps: Step[]): E.Project {
  const es = steps.flatMap(s => s.edits).sort((a, b) => ORDER.indexOf(a.op) - ORDER.indexOf(b.op)); const music = E.items(p, 'music').some(i => i.until >= E.total(p.clips) - 0.1);
  const q = es.reduce(one, p), end = E.total(q.clips); if (!music && E.items(q, 'music').every(i => i.until <= end)) return q;
  return { ...q, tracks: q.tracks.map(t => (t.kind === 'music' ? { ...t, items: t.items.filter(i => i.at < end).map(i => ({ ...i, until: Math.min(i.until, end) })) } : t)) };
}
/** Another take of the same line, when the one chosen isn't the one the person wants. */
export function choose(s: Step, n: number): Step {
  const note = s.edits.find(e => e.op === 'note'); if (!note) return s; const takes = note.takes.map((t: any) => ({ ...t, keep: t.n === n })), out = takes.filter((t: any) => !t.keep);
  return { ...s, says: s.says.replace(/take \d+/, `take ${n}`), saves: Math.round(out.reduce((x: number, t: any) => x + t.to - t.from, 0) * 10) / 10, edits: [...out.map((t: any) => ({ op: 'cut', url: note.url, from: t.from, to: t.to })), { ...note, takes }] };
}
