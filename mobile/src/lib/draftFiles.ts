// The photos and videos of the unfinished draft in a browser (features.draftsRecovery, OFF). A phone keeps the file itself; a browser forgets a picked
// file when the page is loaded again, so "Continue where you left off?" brought back the words only (seen in the Studio walk, 27 Dec, vibeloop7).
// The files wait in the browser's own store on this computer, for the one draft being made, and go with it. Pure but for the store.
export type FileStore = { get(k: string): Promise<any>; set(k: string, v: unknown): Promise<void>; keys(): Promise<string[]>; remove(k: string): Promise<void> };
export const KEEP_MOST = 200 * 1024 * 1024;      // a larger file is not copied: it is said to be gone, as before
const pre = (who: string | null | undefined) => `${who ?? 'anon'}|`;
let line: Promise<unknown> = Promise.resolve(); const turn = <T>(f: () => Promise<T>): Promise<T> => { const p = line.then(f, f); line = p.catch(() => {}); return p; };      // one after another: a late copy never comes back after the draft went

/** Keep exactly these files for this account: new ones are copied, the ones no longer in the draft go. */
export const keepFiles = (s: FileStore, who: string | null | undefined, uris: string[], read: (uri: string) => Promise<{ size: number }>, still: () => boolean = () => true) => turn(async () => {
  if (!still()) return; const mine = pre(who), had = (await s.keys()).filter(k => k.startsWith(mine)), want = new Set(uris.map(u => mine + u));
  for (const k of had) if (!want.has(k)) await s.remove(k);
  for (const u of uris) if (!had.includes(mine + u)) { try { const b = await read(u); if (b.size <= KEEP_MOST && still()) await s.set(mine + u, b); } catch { /* no room, or not readable: said when the draft is opened */ } }
});
export const dropFiles = (s: FileStore, who: string | null | undefined) => keepFiles(s, who, [], async () => ({ size: 0 }));
/** The draft's files with fresh addresses, and how many could not be kept. */
export const openFiles = <M extends { uri: string }>(s: FileStore, who: string | null | undefined, media: M[], address: (b: any) => string, read: (uri: string) => Promise<unknown> = async () => { throw new Error('gone'); }) => turn(async () => {
  const kept: M[] = []; for (const m of media) { if (/^https?:/.test(m.uri)) { kept.push(m); continue; } const b = await s.get(pre(who) + m.uri).catch(() => null); if (b) kept.push({ ...m, uri: address(b) }); else if (await read(m.uri).then(() => true, () => false)) kept.push(m); }      // the page was not loaded again: the old address still works
  return { kept, gone: media.length - kept.length };
});

/** The browser's store: a database of its own, so nothing else is touched. */
const db = () => new Promise<any>((ok, no) => { const r = (globalThis as any).indexedDB.open('vl-draft-files', 1); r.onupgradeneeded = () => r.result.createObjectStore('f'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
async function tx(mode: string, f: (s: any) => any): Promise<any> {
  const d = await db(); try { return await new Promise((ok, no) => { const t = d.transaction('f', mode), q = f(t.objectStore('f')); t.oncomplete = () => ok(q.result); t.onerror = t.onabort = () => no(t.error); }); } finally { d.close(); }
}
export const browserFiles: FileStore = { get: k => tx('readonly', s => s.get(k)), set: (k, v) => tx('readwrite', s => s.put(v, k)), keys: () => tx('readonly', s => s.getAllKeys()), remove: k => tx('readwrite', s => s.delete(k)) };
