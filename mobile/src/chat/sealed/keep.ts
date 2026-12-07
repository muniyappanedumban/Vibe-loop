// What the Sealed engine needs kept beside its own store (R90 faults 1 and 4): the key that locks that store, and who was accepted in each chat.
// In the browser it is IndexedDB, like the engine's store, so clearing one of localStorage's lists can't make everybody "new and fine" again.
// Pure but for `disk` (test/sealedKeep.test.ts).
export type Keep = { get(k: string): Promise<any>; /** only if absent */ add(k: string, v: unknown): Promise<void>; set(k: string, v: unknown): Promise<void>; keys(): Promise<string[]>; remove(k: string): Promise<void> };
export const memory = (m = new Map<string, unknown>()): Keep => ({ get: async k => m.get(k), add: async (k, v) => { if (!m.has(k)) m.set(k, v); }, set: async (k, v) => { m.set(k, v); }, keys: async () => [...m.keys()], remove: async k => { m.delete(k); } });
const open = () => new Promise<any>((ok, no) => { const r = (globalThis as any).indexedDB.open('vl-sealed-keep', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); r.onblocked = () => no(new Error('The key store is busy')); });
async function tx<T>(mode: string, f: (s: any) => any): Promise<T> {
  const db = await open();
  try { return await new Promise<T>((ok, no) => { const t = db.transaction('kv', mode), q = f(t.objectStore('kv')); t.oncomplete = () => ok(q.result); t.onerror = t.onabort = () => no(t.error ?? new Error('The key store failed')); }); } finally { db.close(); }
}
const browser: Keep = {
  get: k => tx('readonly', s => s.get(k)), set: async (k, v) => { await tx('readwrite', s => s.put(v, k)); }, keys: () => tx('readonly', s => s.getAllKeys()), remove: async k => { await tx('readwrite', s => s.delete(k)); },
  add: async (k, v) => { await tx('readwrite', s => { const q = s.get(k); q.onsuccess = () => { if (q.result === undefined) s.put(v, k); }; return q; }); },
};
export const disk: Keep = typeof (globalThis as any).indexedDB !== 'undefined' ? browser : memory();

/** The 32 bytes that lock the engine's store. They are kept only locked themselves, by a browser key no script can read out. No secure page: throws, and Sealed doesn't start. */
export async function storeKey(d: Keep, account: string, device: string): Promise<Uint8Array> {
  const c = globalThis.crypto, k = `${account}|key|${device}`;
  if (!c?.subtle) throw new Error('Encrypted chats need a secure (https) page');
  if ((await d.get(k)) === undefined) {
    const key = await c.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']), iv = c.getRandomValues(new Uint8Array(12));
    await d.add(k, { key, iv, data: await c.subtle.encrypt({ name: 'AES-GCM', iv }, key, c.getRandomValues(new Uint8Array(32))) });   // two tabs at once: the first one's stays
  }
  const v = await d.get(k); return new Uint8Array(await c.subtle.decrypt({ name: 'AES-GCM', iv: v.iv }, v.key, v.data));
}
type Who = { yes: string[]; no: string[] };
const WHO = (account: string, conv: string) => `${account}|who|${conv}`;
let line: Promise<unknown> = Promise.resolve();
const turn = <T>(f: () => Promise<T>): Promise<T> => { const p = line.then(f, f); line = p.catch(() => {}); return p; };
/** Who may get this chat's keys, and who was added since and must be asked about first. The first look accepts everybody, as with devices. Someone who left is asked about again. */
export const members = (d: Keep, account: string, conv: string, now: string[]): Promise<{ ok: string[]; ask: string[] }> => turn(async () => {
  const w = (await d.get(WHO(account, conv))) as Who | undefined;
  if (!w) { await d.set(WHO(account, conv), { yes: now, no: [] }); return { ok: now, ask: [] }; }
  const yes = w.yes.filter(x => now.includes(x)); if (yes.length !== w.yes.length) await d.set(WHO(account, conv), { ...w, yes });
  return { ok: yes, ask: now.filter(x => !yes.includes(x) && !w.no.includes(x)) };
});
export const decideMember = (d: Keep, account: string, conv: string, who: string, ok: boolean): Promise<void> => turn(async () => {
  const w = ((await d.get(WHO(account, conv))) as Who | undefined) ?? { yes: [], no: [] }; const rest = (l: string[]) => l.filter(x => x !== who);
  await d.set(WHO(account, conv), { yes: ok ? [...rest(w.yes), who] : rest(w.yes), no: ok ? rest(w.no) : [...rest(w.no), who] });
});
/** The account leaves this device: without its key the engine's store can't be read any more. */
export async function dropAccount(d: Keep, account: string): Promise<boolean> { try { for (const k of await d.keys()) if (k.startsWith(`${account}|`)) await d.remove(k); return true; } catch { return false; } }
/** Browsers that tried Sealed before its store was locked still hold the old, open one. Only those names (vl-sealed-@…); the locked ones are vl-sealed2-@…. */
export async function dropOldStores(idb: any = (globalThis as any).indexedDB): Promise<void> {
  for (const x of (await idb?.databases?.()) ?? []) if (typeof x.name === 'string' && x.name.startsWith('vl-sealed-@')) idb.deleteDatabase(x.name);
}
