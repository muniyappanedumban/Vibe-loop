// R179 download manager (features.downloadManager, OFF): the list of downloads to this device, as a pure reducer. The runner
// (lib/downloads.ts) does the file work and reports here; the screen only draws. "Download" puts a copy on this device; "Save"
// keeps it in the account (that one is the server's Saved list, not this). An item names a post's media ("<postId>:<item>"): the runner asks
// GET /posts/{pid}/download for a signed link when it starts, so the author's download setting is asked every time, never stored here.
export type Kind = 'video' | 'image' | 'audio' | 'document';
export type DlState = 'queued' | 'active' | 'done' | 'failed' | 'cancelled';
export type Item = { id: string; ref: string; name: string; kind: Kind; state: DlState; received: number; total: number; localUri: string | null; error: string | null; at: number; tries: number };
export type Queue = { items: Item[] };
export const MAX_ACTIVE = 2;           // at once; the rest wait their turn
export const MAX_TRIES = 3;
export const REF = /^[\w-]{1,40}:\d{1,2}$/;
export const refParts = (ref: string) => { const [pid, item] = ref.split(':'); return { pid, item: Number(item) }; };

export const empty: Queue = { items: [] };

export type Action =
  | { t: 'add'; id: string; ref: string; name: string; kind: Kind; at: number } | { t: 'start'; id: string } | { t: 'progress'; id: string; received: number; total: number }
  | { t: 'done'; id: string; localUri: string; size: number } | { t: 'fail'; id: string; error: string } | { t: 'cancel'; id: string } | { t: 'retry'; id: string } | { t: 'remove'; id: string };

const put = (q: Queue, id: string, f: (i: Item) => Item): Queue => ({ items: q.items.map(i => (i.id === id ? f(i) : i)) });
const live = (s: DlState) => s === 'queued' || s === 'active';
const clean = (name: string) => (name || 'file').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').slice(0, 120) || 'file';

export function reduce(q: Queue, a: Action): Queue {
  switch (a.t) {
    case 'add': {
      if (!REF.test(a.ref)) return q;                                                          // a post's media item, nothing else
      const same = q.items.find(i => i.ref === a.ref && i.state !== 'cancelled');
      if (same) return same.state === 'failed' ? reduce(q, { t: 'retry', id: same.id }) : q;    // the same file twice: once
      return { items: [{ id: a.id, ref: a.ref, name: clean(a.name), kind: a.kind, state: 'queued', received: 0, total: 0, localUri: null, error: null, at: a.at, tries: 0 }, ...q.items] };
    }
    case 'start': return put(q, a.id, i => (i.state === 'queued' ? { ...i, state: 'active', tries: i.tries + 1 } : i));
    case 'progress': return put(q, a.id, i => (i.state === 'active' ? { ...i, received: Math.max(0, a.received), total: Math.max(0, a.total) } : i));
    case 'done': return put(q, a.id, i => (i.state === 'active' ? { ...i, state: 'done', localUri: a.localUri, received: a.size, total: a.size, error: null } : i));
    case 'fail': return put(q, a.id, i => (live(i.state) ? { ...i, state: 'failed', error: a.error || 'failed' } : i));
    case 'cancel': return put(q, a.id, i => (live(i.state) ? { ...i, state: 'cancelled', received: 0 } : i));
    case 'retry': return put(q, a.id, i => (i.state === 'failed' && i.tries < MAX_TRIES ? { ...i, state: 'queued', error: null, received: 0 } : i));
    case 'remove': return { items: q.items.filter(i => i.id !== a.id) };
  }
}

/** After the app was closed: a download nobody is working on waits again (it would hold one of the two places for ever), and a finished file is looked for
 *  in today's app folder (an iPhone gives the app a new folder address with every update). */
export const settle = (q: Queue, working: (id: string) => boolean, folder: string | null): Queue => {
  let hit = false;
  const items = q.items.map(i => {
    if (i.state === 'active' && !working(i.id)) { hit = true; return { ...i, state: 'queued' as const, tries: Math.max(0, i.tries - 1), received: 0 }; }
    const name = i.localUri?.split('/downloads/').pop(); const to = folder && i.state === 'done' && i.localUri?.includes('/downloads/') ? `${folder}${name}` : i.localUri;
    if (to !== i.localUri) { hit = true; return { ...i, localUri: to }; }
    return i;
  });
  return hit ? { items } : q;
};

/** Which queued items may start now (oldest first), keeping at most MAX_ACTIVE running. */
export const next = (q: Queue): string[] => {
  const room = MAX_ACTIVE - q.items.filter(i => i.state === 'active').length;
  return room > 0 ? q.items.filter(i => i.state === 'queued').sort((a, b) => a.at - b.at).slice(0, room).map(i => i.id) : [];
};
export const groups = (q: Queue) => ({
  active: q.items.filter(i => live(i.state)), completed: q.items.filter(i => i.state === 'done'), failed: q.items.filter(i => i.state === 'failed'),
});
export const progress = (i: Item) => (i.total > 0 ? Math.min(1, i.received / i.total) : 0);
/** Bytes this app keeps on the device for finished downloads. */
export const storageUsed = (q: Queue) => q.items.reduce((n, i) => n + (i.state === 'done' ? i.total : 0), 0);
export const size = (b: number) => (b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : b >= 1e3 ? `${Math.round(b / 1e3)} KB` : `${b} B`);
