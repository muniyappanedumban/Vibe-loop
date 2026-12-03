// vlq #377 delete / archive / Undo for your own Drop, outside the card so (1) it survives the card unmounting on a feed
// refresh and (2) it runs in unit tests (test/postActions.test.ts). Pure: the store, the API and the toast are passed in.
export type Gone = 'deleted' | 'archived';
export type Removed = Record<string, Gone>;
type P = { id: string };
export type Deps<T extends P> = {
  posts: () => T[]; setPosts: (f: (l: T[]) => T[]) => void;
  removed: () => Removed; setRemoved: (f: (r: Removed) => Removed) => void;
  api: (method: string, path: string) => Promise<any>;
  flash: (text: string, kind?: 'ok' | 'err', undo?: () => void) => void;
  /** A Drop is back that the server list on screen may not contain: the feed reloads. */ restored: (id: string) => void;
};
const without = (id: string) => (r: Removed): Removed => { const n = { ...r }; delete n[id]; return n; };

/** What the feed shows: the store's copy when there is one (likes stay in sync), never a deleted Drop or a blocked author. */
export function feedList<T extends P & { by: string }>(server: T[], posts: T[], removed: Removed, blocked: string[]): T[] {
  return server.filter(p => removed[p.id] !== 'deleted' && !blocked.includes(p.by)).map(p => posts.find(q => q.id === p.id) ?? p);
}

export function makePostActions<T extends P>(d: Deps<T>) {
  const kept = new Map<string, { post: T; at: number }>(); const busy = new Set<string>();
  const take = (p: T, why: Gone) => {
    const at = d.posts().findIndex(q => q.id === p.id);
    // keep the newest copy; when a refresh already dropped it, keep the one we had
    if (at >= 0 || !kept.has(p.id)) kept.set(p.id, { post: at >= 0 ? d.posts()[at] : p, at });
    d.setPosts(l => l.filter(q => q.id !== p.id)); d.setRemoved(r => ({ ...r, [p.id]: why }));
  };
  /** Puts back only this Drop; everything else that changed meanwhile stays as it is. */
  const putBack = (id: string) => {
    const k = kept.get(id); kept.delete(id); d.setRemoved(without(id));
    if (k && k.at >= 0) d.setPosts(l => { if (l.some(q => q.id === id)) return l; const n = [...l]; n.splice(Math.min(k.at, n.length), 0, k.post); return n; });
  };
  const once = async (id: string, f: () => Promise<void>) => { if (busy.has(id)) return; busy.add(id); try { await f(); } finally { busy.delete(id); } };
  const msg = (e: any, other: string) => e?.message || other;

  const undoArchive = (id: string) => once(id, async () => {
    try { await d.api('POST', `/posts/${id}/unarchive`); } catch (e) { d.flash(msg(e, 'Could not undo — it is still archived'), 'err'); return; }
    putBack(id); d.restored(id); d.flash('Back on your profile');
  });
  return {
    undoArchive,
    /** Not optimistic: the card changes only after the server accepted it. */
    archive: (p: T) => once(p.id, async () => {
      try { await d.api('POST', `/posts/${p.id}/archive`); } catch (e) { d.flash(msg(e, 'Could not archive — try again'), 'err'); return; }
      take(p, 'archived'); d.flash('Archived · only you can see it', 'ok', () => { undoArchive(p.id); });
    }),
    /** Optimistic: gone at once, back (alone) if the server refuses. Already gone on the server counts as deleted. */
    remove: (p: T) => once(p.id, async () => {
      take(p, 'deleted');
      try { await d.api('DELETE', `/posts/${p.id}`); }
      catch (e: any) { if (e?.status !== 404) { putBack(p.id); d.flash(msg(e, 'Could not delete — it is back'), 'err'); return; } }
      kept.delete(p.id); d.setPosts(l => l.filter(q => q.id !== p.id));  // a refresh during the call may have brought it back
      d.flash('Drop deleted');
    }),
  };
}
