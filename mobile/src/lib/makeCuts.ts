// R171 (owner-approved): remove parts of a picked video in Make (features.makeCuts, strict OFF). No second cut model: a cut is an
// item {cut: true} on the video track of the ONE timeline (lib/timeline.ts, video_edit.py, timeline_render.cuts_of), added after posting.
import { add, hNew, toServer, type SrvTrack } from './timeline';
export type Cut = { at: number; until: number };
export const makeCutsOn = (features: unknown) => (features as Record<string, unknown>)?.makeCuts === true;
/** Clean the person's cuts: inside the clip (after trim), at least 0.2 s, sorted, touching ones joined. */
export function cleanCuts(cuts: Cut[], from: number, to: number): Cut[] {
  const xs = cuts.map(c => ({ at: Math.max(from, Math.min(c.at, c.until)), until: Math.min(to, Math.max(c.at, c.until)) })).filter(c => c.until - c.at >= 0.2).sort((a, b) => a.at - b.at);
  const out: Cut[] = [];
  for (const c of xs) { const l = out[out.length - 1]; if (l && c.at <= l.until) l.until = Math.max(l.until, c.until); else out.push({ ...c }); }
  return out;
}
/** The server tracks with these cuts added, keeping every track already there (captions, music…). Times are on the posted clip. */
export function withCuts(duration: number, cuts: Cut[], old: SrvTrack[] = []): SrvTrack[] {
  let h = hNew(duration);
  for (const c of cuts) h = add(h, { track: 'video', start: c.at, end: c.until, label: 'Cut', data: { cut: true } });
  const mine = toServer({ ...h.now, posted: true }, []).find(t => t.kind === 'video');
  if (!mine) return old;
  const keep = old.filter(t => t.kind !== 'video'); const vid = old.find(t => t.kind === 'video');
  return [...keep, vid ? { ...vid, items: [...vid.items, ...mine.items] } : mine];
}
/** After the Drop is posted: read its timeline, add the cuts, save (409 = someone saved meanwhile: read once more) and render. */
export async function applyCuts(call: <T>(m: string, p: string, b?: unknown) => Promise<T>, pid: string, duration: number, cuts: Cut[]): Promise<void> {
  if (!cuts.length) return;
  for (let i = 0; i < 2; i++) {
    const cur = await call<{ version: number; tracks: SrvTrack[] }>('GET', `/posts/${pid}/timeline`);
    try {
      const saved = await call<{ version: number }>('PUT', `/posts/${pid}/timeline`, { version: cur.version, tracks: withCuts(duration, cuts, cur.tracks ?? []) });
      await call('POST', `/posts/${pid}/timeline/render`, { version: saved.version }); return;
    } catch (e: any) { if (e?.status !== 409 || i) throw e; }
  }
}
