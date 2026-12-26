// The picked-media list before publish, without React, so its rules can be tested (useMediaTray draws it).
// Two rules: a slow upload belongs to the FILE it started with (replace keeps the id), and while the list is held for
// publishing nothing may change it: what is posted is what was on screen when Publish was tapped.
import type { MediaEdit, PickedMedia, TrayItem } from './media';
export type RemoteMedia = { url: string; uri: string; kind: 'image' | 'video'; edit?: MediaEdit; width?: number; height?: number };
export type TraySnapshot = { items: TrayItem[]; locked: boolean };
export type TrayDeps = { upload: (f: PickedMedia, onProgress: (p: number) => void) => Promise<{ url: string }>; changed: (s: TraySnapshot) => void; max: () => number; noEdit: MediaEdit };

let seq = 0; const nid = () => `m${Date.now().toString(36)}${(seq++).toString(36)}`;
export const sameMedia = (a: { id: string; file: unknown }, b: { id: string; file: unknown }) => a.id === b.id && a.file === b.file;

/** A finished file of our own server handed to the composer ("In a post"); anything else is left alone. */
export const handedOn = (url: unknown, uri: (u: string) => string | null): RemoteMedia | null => (typeof url === 'string' && /^\/media\/[^\s?#]+$/.test(url) && !url.includes('..') ? { url, uri: uri(url) ?? url, kind: /\.(mp4|mov|webm|m4v)$/i.test(url) ? 'video' : 'image' } : null);
const done = (m: RemoteMedia) => ({ id: nid(), file: { uri: m.uri, name: m.url.split('/').pop() ?? 'media', mime: m.kind === 'video' ? 'video/mp4' : 'image/jpeg', size: 0, kind: m.kind, width: m.width, height: m.height } as PickedMedia, status: 'done' as const, progress: 1, url: m.url, edit: m.edit });

export function makeTray(d: TrayDeps) {
  let items: TrayItem[] = []; let holds = 0;
  const tell = () => d.changed({ items, locked: holds > 0 });
  const set = (next: TrayItem[]) => { items = next; tell(); };
  /** A change made by the person: refused (false) while the list is held. */
  const change = (f: (xs: TrayItem[]) => TrayItem[]) => { if (holds) return false; set(f(items)); return true; };
  const patch = (it: TrayItem, p: Partial<TrayItem>) => set(items.map(x => (sameMedia(x, it) ? { ...x, ...p } : x)));
  const uploadOne = async (it: TrayItem): Promise<string> => {
    if (it.url) return it.url;
    patch(it, { status: 'uploading', progress: 0, error: undefined });
    try { const r = await d.upload(it.file, p => patch(it, { progress: p })); patch(it, { status: 'done', progress: 1, url: r.url }); return r.url; }
    catch (e: any) { patch(it, { status: 'failed', error: e?.message ?? 'Upload failed' }); throw e; }
  };
  /** Holds the list until the returned function is called (safe to call more than once). */
  const hold = () => { holds++; tell(); let open = true; return () => { if (!open) return; open = false; holds--; tell(); }; };
  return {
    get items() { return items; }, get locked() { return holds > 0; }, hold,
    add: (files: PickedMedia[]) => change(xs => [...xs, ...files.map(file => ({ id: nid(), file, status: 'ready' as const, progress: 0 }))].slice(0, d.max())),
    /** Already-uploaded media (editing a published post): kept as done, can still be edited, reordered, replaced or removed. */
    addRemote: (list: RemoteMedia[]) => change(() => list.map(done).slice(0, d.max())),
    /** Magic Edit: finished server files put behind the ones there; false when there is no room for all of them. */
    appendRemote: (list: RemoteMedia[]) => { let fits = false; return change(xs => { if (xs.length + list.length > d.max()) return xs; fits = true; return [...xs, ...list.map(done)]; }) && fits; },
    /** Magic Edit: one item becomes a finished server file of another shape or a video. The same late-result rule as swapRemote. */
    swapDone: (was: TrayItem, m: RemoteMedia) => { let hit = false; return change(xs => xs.map(x => { if (!sameMedia(x, was) || x.edit !== was.edit) return x; hit = true; return { ...done(m), id: x.id }; })) && hit; },
    /** Swap one item for an already-uploaded server photo (magic filters, #329): it posts as-is, no re-upload. False = the item
     *  the result was made from was replaced, edited or removed since, or the list is held: the late result is dropped. */
    swapRemote: (was: TrayItem, url: string, uri: string) => { let hit = false; return change(xs => xs.map(x => { if (!sameMedia(x, was) || x.edit !== was.edit) return x; hit = true; return { ...x, file: { ...x.file, uri, mime: 'image/jpeg', name: url.split('/').pop() ?? 'magic.jpg' }, status: 'done' as const, progress: 1, url, edit: undefined, error: undefined }; })) && hit; },
    remove: (id: string) => change(xs => xs.filter(x => x.id !== id)),
    replace: (id: string, file: PickedMedia) => change(xs => xs.map(x => (x.id === id ? { id: x.id, file, status: 'ready' as const, progress: 0, edit: x.edit } : x))),
    move: (id: string, dir: -1 | 1) => change(xs => { const i = xs.findIndex(x => x.id === id); const j = i + dir; if (i < 0 || j < 0 || j >= xs.length) return xs; const c = [...xs]; [c[i], c[j]] = [c[j], c[i]]; return c; }),
    clear: () => change(() => []),
    setEdit: (id: string, edit: MediaEdit) => change(xs => xs.map(x => (x.id === id ? { ...x, edit } : x))),
    /** Copy size, rotation, filter and light to every item (each keeps its own crop position). */
    editAll: (e: MediaEdit) => change(xs => xs.map(x => ({ ...x, edit: { ...(x.edit ?? d.noEdit), aspect: e.aspect, zoom: e.zoom, rotate: e.rotate, flip: e.flip, filter: e.filter, light: e.light } }))),
    /** Uploads everything not yet uploaded (in order), holding the list. Throws on the first failure; finished items are kept for the retry. */
    uploadAll: async (): Promise<string[]> => { const release = hold(); try { const out: string[] = []; for (const it of items) out.push(await uploadOne(it)); return out; } finally { release(); } },
    retry: (id: string): Promise<string> => { const it = items.find(x => x.id === id); return it && !holds ? uploadOne(it) : Promise.resolve(''); },
  };
}
