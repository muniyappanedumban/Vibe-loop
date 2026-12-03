// R49 multi-layer timeline (owner pictures): one edit document, independent tracks, every element can be added, moved, resized,
// hidden, locked, duplicated, deleted and restored; undo/redo keeps a bounded history. Pure (tested). Rendering stays on the
// existing server worker; this is only the document the app edits.
export const TRACKS = ['video', 'voice', 'captions', 'translation', 'motion', 'broll', 'music', 'sfx', 'animation', 'overlay'] as const;
export type Track = typeof TRACKS[number];
export const TRACK_NAMES: Record<Track, string> = { video: 'Video', voice: 'Voice', captions: 'Captions', translation: 'Translation', motion: 'Motion GFX', broll: 'B-roll', music: 'Music', sfx: 'Sound FX', animation: 'Animations', overlay: 'Overlays' };
export type El = { id: string; track: Track; start: number; end: number; label: string; data?: Record<string, unknown>; hidden?: boolean; locked?: boolean; deleted?: boolean };
export type Doc = { duration: number; els: El[] };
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
