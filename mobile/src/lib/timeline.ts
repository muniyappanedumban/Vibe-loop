// R49 multi-layer timeline (owner pictures): one edit document, independent tracks, every element can be added, moved, resized,
// hidden, locked, duplicated, deleted and restored; undo/redo keeps a bounded history. Pure (tested). Rendering stays on the
// existing server worker; this is only the document the app edits.
export const TRACKS = ['video', 'voice', 'captions', 'translation', 'motion', 'broll', 'music', 'sfx', 'animation', 'overlay'] as const;
export type Track = typeof TRACKS[number];
export const TRACK_NAMES: Record<Track, string> = { video: 'Video', voice: 'Voice', captions: 'Captions', translation: 'Translation', motion: 'Motion GFX', broll: 'B-roll', music: 'Music', sfx: 'Sound FX', animation: 'Animations', overlay: 'Overlays' };
/** What the server puts on a posted video: cuts, captions, and music or a sound effect with a file. The other rows only show when an edit already has something in them. */
export const DRAWN: readonly Track[] = ['video', 'captions', 'music', 'sfx'];
export const rowsFor = (d: Doc): Track[] => (d.posted ? TRACKS.filter(t => DRAWN.includes(t) || d.els.some(e => e.track === t && !e.deleted)) : [...TRACKS]);
/** A sound the person picked becomes this block: its file, its name, and as long as the sound is (never past the video). */
export const withSound = (h: Hist, id: string, f: { url: string; name?: string; durationSec?: number }): Hist => edit(h, id, function sound(e) { return { ...e, label: f.name || e.label, end: f.durationSec && f.durationSec > MIN_LEN ? Math.min(h.now.duration, e.start + f.durationSec) : e.end, data: { ...e.data, src: f.url } }; });
export type El = { id: string; track: Track; start: number; end: number; label: string; data?: Record<string, unknown>; hidden?: boolean; locked?: boolean; deleted?: boolean };
export type Doc = { duration: number; els: El[]; posted?: boolean };   // posted: the video exists already, so it is shortened by a cut, never by a shorter axis
export type Hist = { past: Doc[]; now: Doc; future: Doc[] };
export const MIN_LEN = 0.2, HISTORY = 50;
const clampEl = (e: El, dur: number): El => { const len = Math.max(MIN_LEN, e.end - e.start); const start = Math.min(Math.max(0, e.start), Math.max(0, dur - len)); return { ...e, start: +start.toFixed(2), end: +Math.min(dur, start + len).toFixed(2) }; };
export const hNew = (duration: number, els: El[] = []): Hist => ({ past: [], now: { duration, els: els.map(e => clampEl(e, duration)) }, future: [] });
const commit = (h: Hist, now: Doc): Hist => (now === h.now ? h : { past: [...h.past, h.now].slice(-HISTORY), now, future: [] });
const edit = (h: Hist, id: string, f: (e: El) => El | null): Hist => {
  const e = h.now.els.find(x => x.id === id); if (!e || (e.locked && !f.name.startsWith('unlock'))) return h;
  const n = f(e); if (!n) return h; return commit(h, { ...h.now, els: h.now.els.map(x => (x.id === id ? clampEl(n, h.now.duration) : x)) });
};
let seq = 0; export const newId = () => `el_${Date.now().toString(36)}_${(seq++).toString(36)}`;
export const add = (h: Hist, e: Omit<El, 'id'> & { id?: string }): Hist => commit(h, { ...h.now, els: [...h.now.els, clampEl({ ...e, id: e.id ?? newId() } as El, h.now.duration)] });
export const move = (h: Hist, id: string, by: number) => edit(h, id, function move(e) { return { ...e, start: e.start + by, end: e.end + by }; });
export const resize = (h: Hist, id: string, edge: 'start' | 'end', to: number) => edit(h, id, function resize(e) { return edge === 'start' ? { ...e, start: Math.min(to, e.end - MIN_LEN) } : { ...e, end: Math.max(to, e.start + MIN_LEN) }; });
export const setHidden = (h: Hist, id: string, hidden: boolean) => edit(h, id, function hide(e) { return { ...e, hidden }; });
export const setLocked = (h: Hist, id: string, locked: boolean) => { const e = h.now.els.find(x => x.id === id); if (!e) return h; return commit(h, { ...h.now, els: h.now.els.map(x => (x.id === id ? { ...x, locked } : x)) }); };
export const duplicate = (h: Hist, id: string): Hist => { const e = h.now.els.find(x => x.id === id && !x.deleted); if (!e) return h; const len = e.end - e.start; return add(h, { ...e, id: undefined, start: e.end, end: e.end + len, locked: false }); };
/** Delete is soft (restorable); a locked element can't be deleted. */
export const remove = (h: Hist, id: string) => edit(h, id, function del(e) { return { ...e, deleted: true }; });
export const restore = (h: Hist, id: string) => { const e = h.now.els.find(x => x.id === id); if (!e?.deleted) return h; return commit(h, { ...h.now, els: h.now.els.map(x => (x.id === id ? { ...x, deleted: false } : x)) }); };
export const undo = (h: Hist): Hist => (h.past.length ? { past: h.past.slice(0, -1), now: h.past[h.past.length - 1], future: [h.now, ...h.future] } : h);
export const redo = (h: Hist): Hist => (h.future.length ? { past: [...h.past, h.now], now: h.future[0], future: h.future.slice(1) } : h);
export const onTrack = (d: Doc, t: Track) => d.els.filter(e => e.track === t && !e.deleted).sort((a, b) => a.start - b.start);
/** What the renderer gets: visible, not deleted. */
export const forRender = (d: Doc) => d.els.filter(e => !e.deleted && !e.hidden);

// ---------------- the same document on the server (video_edit.py): GET/PUT /posts/{id}/timeline ----------------
type Item = { id: string; at: number; until: number } & Record<string, unknown>;
export type SrvTrack = { id: string; kind: string; hidden?: boolean; locked?: boolean; items: Item[] };
const KIND: Record<Track, string> = { video: 'video', voice: 'voice', captions: 'captions', translation: 'translation', motion: 'gfx', broll: 'broll', music: 'music', sfx: 'sfx', animation: 'gfx', overlay: 'overlay' };
/** Server tracks → the app's document. `seconds`: the length of the video itself. A track locked elsewhere is shown locked and goes back unchanged. */
export function fromServer(tracks: SrvTrack[], seconds: number): Doc {
  const els: El[] = [];
  for (const t of tracks) for (const i of t.items) {
    const { id, at, until, label, track, hidden, locked, ...data } = i;
    const tr = TRACKS.find(x => x === track && KIND[x] === t.kind) ?? TRACKS.find(x => KIND[x] === t.kind);
    if (tr) els.push({ id, track: tr, start: at, end: until, label: String(label ?? data.text ?? TRACK_NAMES[tr]), data, hidden: !!(hidden || t.hidden), locked: !!(locked || t.locked) });
  }
  return { duration: seconds, els, posted: true };
}
export function toServer(d: Doc, old: SrvTrack[] = []): SrvTrack[] {
  const fixed = old.filter(t => t.locked), held = new Set(fixed.flatMap(t => t.items.map(i => i.id))), used = new Set(fixed.map(t => t.id)), out: SrvTrack[] = [];
  for (const kind of [...new Set(Object.values(KIND))]) {
    const items: Item[] = d.els.filter(e => !e.deleted && KIND[e.track] === kind && !held.has(e.id)).sort((a, b) => a.start - b.start)
      .map(e => ({ ...e.data, ...(e.track === 'captions' && !e.data?.text && e.label !== TRACK_NAMES.captions ? { text: e.label } : {}), id: e.id, at: e.start, until: e.end, label: e.label, track: e.track, ...(e.hidden ? { hidden: true } : {}), ...(e.locked ? { locked: true } : {}) }));
    if (items.length) out.push({ id: used.has(kind) ? `${kind}-2` : kind, kind, hidden: false, locked: false, items });
  }
  return [...fixed, ...out];
}
/** Suggested cuts and scenes become ordinary items, all in ONE undo step. A pause keeps a little air so no word is clipped. */
export function addSuggested(h: Hist, cuts: { at: number; until: number }[], splits: number[] = []): { h: Hist; n: number } {
  const have = onTrack(h.now, 'video'); const air = 0.12;
  const els: El[] = cuts.map(c => ({ start: c.at + (c.at > 0.05 ? air : 0), end: c.until - (c.until < h.now.duration - 0.05 ? air : 0) }))
    .filter(c => c.end - c.start >= MIN_LEN && c.end <= h.now.duration + 0.05 && !have.some(e => e.data?.cut && e.start < c.end && e.end > c.start))
    .map(c => ({ id: newId(), track: 'video' as Track, ...c, label: 'Pause', data: { cut: true, pause: true } }));
  const at = [0, ...splits.filter(s => s > 0 && s < h.now.duration), h.now.duration];
  if (splits.length) for (let i = 0; i + 1 < at.length; i++) if (at[i + 1] - at[i] >= MIN_LEN && !have.some(e => e.data?.scene && Math.abs(e.start - at[i]) < 0.1)) els.push({ id: newId(), track: 'video', start: at[i], end: at[i + 1], label: `Scene ${i + 1}`, data: { scene: true } });
  return { h: els.length ? commit(h, { ...h.now, els: [...h.now.els, ...els.map(e => clampEl(e, h.now.duration))] }) : h, n: els.length };
}
/** A part of the video is taken out, or put back. What was a pause is then the person's own choice: its words may be gone too. */
export const setCut = (h: Hist, id: string, cut: boolean): Hist => edit(h, id, function cutIt(e) { const { pause: _p, ...data } = e.data ?? {}; return { ...e, data: { ...data, cut } }; });
/** Several changes as ONE undo step. */
export const asOne = (h: Hist, now: Doc): Hist => commit(h, now);
const END = 'end-cut';
/** "Make a 30 second version" of a posted video: everything after it is cut out, as an ordinary part that can be kept again. The full length takes the cut away. */
export const endLocked = (h: Hist) => h.now.els.some(e => e.id === END && e.locked && !e.deleted);
export const endAt = (h: Hist, seconds: number): Hist => {
  if (endLocked(h)) return h;
  const els = h.now.els.filter(e => e.id !== END), full = seconds >= h.now.duration;
  if (full && els.length === h.now.els.length) return h;
  return commit(h, { ...h.now, els: full ? els : [...els, clampEl({ id: END, track: 'video', start: seconds, end: h.now.duration, label: 'End', data: { cut: true } }, h.now.duration)] });
};
