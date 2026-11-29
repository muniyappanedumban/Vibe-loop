/** The vault's store. The numbers refer to docs/VAULT_INVARIANTS.md; everything outside is passed in, so the tests run this very code. */
import { EMPTY, accountKey, decoyIds, hiddenIds, maySetUp, pickSaved, readSaved, type Open, type Saved } from './vaultRules';
import { NONE, count, pass, readTries, say, type Tries } from './pinLimit';

export const OLD_KEY = 'vibeloop.vault.v1'; export const NOTE_KEY = 'vibeloop.vault.note';
export const oldTries = `${OLD_KEY}.tries`; export const ownTries = (a: string | null) => `${accountKey(a)}.tries`;
export type Deps = {
  secure: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> };
  plain: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> } | null;   // ordinary storage; none in a browser, where both are the same
  /** Has the list of signed-in accounts been read from storage? */
  hydrated?(): boolean;
  /** A browser: several copies of the app may run. ok: this browser can make them take turns. */
  tabs?: { ok: boolean; run<T>(f: () => Promise<T>): Promise<T> };
  me(): string | null; signedIn(): string[]; chats(): string[]; clock(): number;
  fast(salt: string, pin: string): string; newSalt(): string; newKdf(): Promise<NonNullable<Saved['kdf']>>; wrap(f: string, k: NonNullable<Saved['kdf']>): Promise<string>;
};
/** why: null fine · read (storage can't be read, try again) · lost (there was a vault, storage has none) · damaged. theirs: the old list isn't known to be this account's, so its PIN is never asked. */
export type VaultState = { ready: boolean; why: null | 'read' | 'lost' | 'damaged'; account: string | null; own: Saved | null; old: Saved | null; saved: Saved | null; theirs: boolean; open: Open };
/** had: keys that were there once. first: who was signed in when this was first read. proved: who was found to own the old list. unsure: an earlier note was damaged or gone, so a missing entry can't be trusted. fresh: just begun; whether one was there before isn't known yet. */
type Note = { had: string[]; first: string[] | null; proved: string[]; unsure?: boolean; fresh?: boolean };
export const START: VaultState = { ready: false, why: null, account: null, own: null, old: null, saved: null, theirs: false, open: null };
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ (b.charCodeAt(i) || 0); return d === 0; };
class Damaged extends Error {}
const entry = (t: string | null): Saved | null => { if (t === null) return null; try { const s = readSaved(JSON.parse(t)); if (s) return s; } catch { /* below */ } throw new Damaged(); };
const strs = (x: unknown): x is string[] => Array.isArray(x) && x.every(i => typeof i === 'string');
/** A note that makes no sense: nobody is known to have been here first, and a missing entry counts as lost, for every account, for good. */
const readNote = (t: string | null): Note => { if (t === null) return { had: [], first: null, proved: [] }; try { const n = JSON.parse(t); if (strs(n?.had) && strs(n.proved) && (n.first === null || strs(n.first))) return n; } catch { /* below */ } return { had: [], first: [], proved: [], unsure: true }; };

export function vaultStore(d: Deps, get: () => VaultState, set: (p: Partial<VaultState>) => void) {
  let queue: Promise<unknown> = Promise.resolve();   // 4
  /** Across tabs too. must: refuse where a browser can't do that; only reading may go on without. */
  const alone = <T,>(f: () => Promise<T>, must = true): Promise<T> => (!d.tabs ? f() : d.tabs.ok ? d.tabs.run(f) : must ? Promise.reject(new Error('This browser can’t keep a vault safe. Use the app.')) : f());
  const turn = <T,>(f: () => Promise<T>, must = true): Promise<T> => { const p = queue.then(() => alone(f, must)); queue = p.catch(() => {}); return p; };
  let visit = 0;   // goes up whenever the account changes or its entries are read again
  let lockNo = 0;  // goes up whenever the vault locks
  let running: { visit: number; p: Promise<void> } | null = null;
  let note: Note = readNote(null); const proved = new Set<string>();
  /** A save that throws may still have been stored: what is there now decides. */
  const put = async (k: string, v: unknown) => { const t = JSON.stringify(v); try { await d.secure.set(k, t); } catch (e) { if (await d.secure.get(k).catch(() => null) !== t) throw e; } };

  /** 9, 10. The counts, by key, kept here while the app runs: storage changed behind our back, or a failed save, can't bring tries back. */
  const mem = new Map<string, { t: Tries; at: number; pin: number }>();   // pin: goes up with a new PIN, so nothing of the old one's count is written back
  let tq: Promise<unknown> = Promise.resolve();
  const tNow = (k: string) => { const m = mem.get(k)!; const n = d.clock(); m.t = pass(m.t, n - m.at); m.at = n; return m.t; };
  const tRead = async (k: string) => { if (!mem.has(k) || d.tabs) { const x = await d.secure.get(k); let t = NONE; if (x === null && note.had.includes(k)) t = readTries('damaged'); else if (x !== null) { let v: unknown = 'damaged'; try { v = JSON.parse(x) ?? 'damaged'; } catch { /* damaged */ } t = readTries(v); } const m = mem.get(k); if (!m) mem.set(k, { t, at: d.clock(), pin: 0 }); else if (d.tabs) { const n = tNow(k); m.t = { n: Math.max(n.n, t.n), wait: Math.max(n.wait, t.wait), run: Math.min(n.run, t.run) }; } } return tNow(k); };
  const tSave = (k: string, t?: Tries) => { if (t) mem.set(k, { t, at: d.clock(), pin: mem.get(k)?.pin ?? 0 }); const p = tq.then(() => put(k, tNow(k))); tq = p.catch(() => {}); return p; };
  const tKey = (s: VaultState) => (s.own && !s.own.shared ? ownTries(s.account) : oldTries);

  /** 2. Is the old list known to be this account's? */
  const mine = (a: string | null, old: Saved | null) => { if (!a || !(note.first ?? []).includes(a)) return false; if (proved.has(a) || note.proved.includes(a)) return true; const yes = d.chats().some(c => hiddenIds(null, old).includes(c)); if (yes) proved.add(a); return yes; };   // once found, it stays: chats that can't be read later prove nothing
  const view = (own: Saved | null, old: Saved | null, a: string | null) => { const saved = pickSaved(own, old); const theirs = !own && !!saved && !mine(a, old); return { own, old, saved: theirs ? null : saved, theirs, ...(theirs ? { open: null } : {}) }; };
  const slowed = async (s: Saved): Promise<Saved> => { const kdf = await d.newKdf(); return { ...s, kdf, pin: await d.wrap(s.pin, kdf), ...(s.decoy ? { decoy: await d.wrap(s.decoy, kdf) } : {}) }; };
  /** After the entry: a note without an entry would close every chat. A note that is missing is written when the entry is next read. */
  const writeNote = async (n: Note) => { if (!d.plain) { note = n; return; } await d.plain.set(NOTE_KEY, JSON.stringify(n)); note = n; };
  const remember = async (k: string) => { if (d.plain && !note.had.includes(k)) await writeNote({ ...note, had: [...note.had, k] }); };
  const rememberOwner = async (a: string | null) => { if (d.plain && a && proved.has(a) && !note.proved.includes(a)) await writeNote({ ...note, proved: [...note.proved, a] }); };

  /** Who was here first, before anything else; nobody signed in is an answer too. */
  const known = () => d.hydrated?.() ?? true;
  const begin = async () => { if (!d.plain) note = { ...note, first: d.signedIn() }; else if (note.first === null && known()) await writeNote({ ...note, first: d.signedIn(), fresh: true }); };
  /** Another tab may have changed what is stored. A changed PIN closes the vault here. */
  const refresh = async () => { if (!d.tabs) return; const s = get(); const own = entry(await d.secure.get(accountKey(s.account))), old = entry(await d.secure.get(OLD_KEY)); const n = view(own, old, s.account); if (n.saved?.salt !== s.saved?.salt) { lockNo++; set({ ...n, open: null }); } else set(n); };

  const load = (): Promise<void> => {
    // 15. A visit ends only when the account changes, or to read again what couldn't be read. Nothing else that happens to the app may end it.
    const a = d.me(), s = get(); if (s.account === a && visit > 0) { if (running?.visit === visit) return running.p; if (s.ready || s.why === 'lost' || s.why === 'damaged') return Promise.resolve(); }
    const v = ++visit; lockNo++; set({ ...START, account: a });
    const p = turn(async () => {
      if (v !== visit || !known()) return;   // who is signed in isn't known yet: nothing is read, chats stay closed; hydrated() loads again
      try {
        if (d.plain) note = readNote(await d.plain.get(NOTE_KEY));
        await begin();
        const [x, y] = [await d.secure.get(accountKey(a)), await d.secure.get(OLD_KEY)];
        const lost = (k: string) => !!d.plain && (!!note.unsure || note.had.includes(k));
        if (note.fresh && d.plain) {   // a note that has only begun, next to an entry this version has already worked on: the real one is gone
          const seen = [x, y].some(t => { try { return !!entry(t)?.kdf; } catch { return false; } }); await writeNote(seen ? { had: note.had, first: [], proved: [], unsure: true } : { had: note.had, first: note.first, proved: note.proved });
        }
        if (x === null && lost(accountKey(a))) { if (v === visit) set({ why: 'lost' }); return; }
        const own = entry(x);
        if (!own && y === null && lost(OLD_KEY)) { if (v === visit) set({ why: 'lost' }); return; }   // 1: with an own entry the old one doesn't matter
        let old: Saved | null = null; try { old = entry(y); } catch (e) { if (!own) throw e; }
        if (own) await remember(accountKey(a)); if (old) await remember(OLD_KEY);
        await tRead(own && !own.shared ? ownTries(a) : oldTries).catch(() => {});
        if (v === visit && d.me() === a) { set({ ...view(own, old, a), ready: true, why: null, open: null }); turn(() => harden(v)).catch(() => {}); turn(() => rememberOwner(a)).catch(() => {}); }
      } catch (e) { if (v === visit) set({ why: e instanceof Damaged ? 'damaged' : 'read' }); }   // 12
      finally { if (running?.visit === v) running = null; }
    }, false);
    running = { visit: v, p }; return p;
  };
  /** 5, 6. v: the visit it was asked in. */
  const change = (v: number, make: (s: VaultState) => Saved, after: () => Partial<VaultState> = () => ({})) => { const a = get().account; return turn(async () => {
    const ok = () => { if (v !== visit || d.me() !== a || get().account !== a || !get().ready) throw new Error('Account changed. Try again.'); };
    ok(); await refresh(); ok(); const e = make(get()); await put(accountKey(a), e); if (v === visit) set({ ...view(e, get().old, a), ...after() }); await remember(accountKey(a)).catch(() => {});
  }); };
  /** 7 */
  const harden = async (v: number) => {
    if (v !== visit || !get().ready) return; await refresh(); const s = get(); if (v !== visit || !s.ready) return;
    if (s.own?.pin && !s.own.kdf) { const e = await slowed(s.own); if (v !== visit || d.me() !== s.account) return; await put(accountKey(s.account), e); if (v === visit) set(view(e, get().old, s.account)); }
    const o = get().old; if (v === visit && o?.pin && !o.kdf) { const e = await slowed(o); await put(OLD_KEY, e); if (v === visit) set(view(get().own, e, s.account)); }
  };
  let busy = false;
  const tryOnce = async (s1: VaultState): Promise<{ text: string } | { s: Saved; key: string; t: Tries; pinNo: number }> => {
    const key = tKey(s1), s = s1.saved!; let t: Tries; try { t = await tRead(key); } catch { return { text: 'Couldn’t read this phone’s secure storage. Try again.' }; }
    if (!d.tabs) turn(() => remember(key)).catch(() => {});   // from now on a missing count isn't a fresh one
    if (t.wait > 0) return { text: `Too many tries. Try again in ${say(t.wait)}.` };
    try { await tSave(key, count(t)); } catch { return { text: 'Couldn’t save to this phone’s secure storage. Try again.' }; }
    return { s, key, t, pinNo: mem.get(key)!.pin };
  };
  return {
    load,
    /** 3, 9 */
    setPins: async (pin: string, decoy?: string) => {
      const v = visit, l = lockNo, a = get().account; const free = () => { const s = get(); if (v !== visit || d.me() !== a) throw new Error('Account changed. Try again.'); if (!maySetUp(s.ready, s.own, s.old)) throw new Error('A vault is already set up on this phone'); };
      free(); const salt = d.newSalt(), kdf = await d.newKdf();
      const e: Saved = { salt, kdf, pin: await d.wrap(d.fast(salt, pin), kdf), ...(decoy ? { decoy: await d.wrap(d.fast(salt, decoy), kdf) } : {}), ids: [] };
      await change(v, () => { free(); return e; }, () => (l === lockNo ? { open: 'real' } : {}));
      mem.set(ownTries(a), { t: NONE, at: d.clock(), pin: (mem.get(ownTries(a))?.pin ?? 0) + 1 }); await tSave(ownTries(a)).catch(() => {});
    },
    /** 10, 11, 14 */
    unlock: async (pin: string): Promise<{ ok: boolean; text: string }> => {
      const s0 = get(); if (!s0.ready || s0.account !== d.me() || !s0.saved?.pin) return { ok: false, text: 'Try again in a moment' };
      if (busy) return { ok: false, text: 'Checking…' };
      busy = true; const l = lockNo, v = visit;
      try {
        // Reading, waiting and counting are one step, in every tab.
        const c: Awaited<ReturnType<typeof tryOnce>> = await alone(async () => { await refresh(); const s1 = get(); if (v !== visit || !s1.saved?.pin) return { text: 'Try again in a moment' }; return tryOnce(s1); }).catch((e: any) => ({ text: /browser/.test(e?.message) ? e.message as string : 'Couldn’t read this phone’s secure storage. Try again.' }));
        if ('text' in c) return { ok: false, text: c.text };
        const { s, key, t, pinNo } = c;
        const f = d.fast(s.salt, pin); const h = s.kdf ? await d.wrap(f, s.kdf) : f; const real = same(h, s.pin); const dec = same(h, s.decoy ?? '');
        if (!real && !dec) { const w = tNow(key).wait; return { ok: false, text: w ? `Wrong PIN. Try again in ${say(w)}.` : 'Wrong PIN' }; }
        if (mem.get(key)?.pin === pinNo) await alone(() => tSave(key, t)).catch(() => {});
        const n = get(); if (l !== lockNo || v !== visit || d.me() !== s0.account || !n.saved || n.saved.salt !== s.salt) return { ok: false, text: '' };
        set({ open: real ? 'real' : 'decoy' }); return { ok: true, text: '' };
      } finally { busy = false; }
    },
    lock: () => { lockNo++; if (get().open) set({ open: null }); },
    /** 8 */
    hide: (id: string) => { const o = get().open, l = lockNo; if (!o) return Promise.reject(new Error('Open your vault first'));
      return change(visit, st => { const s = st.own ?? st.old; if (l !== lockNo || !st.saved?.pin || !s) throw new Error('Open your vault first'); const e = st.own ? s : { ...s, shared: true }; if (s.ids.includes(id) || s.dec?.includes(id)) return e; return o === 'decoy' ? { ...e, dec: [...(s.dec ?? []), id] } : { ...e, ids: [...s.ids, id] }; }); },
    unhide: (id: string) => { const o = get().open, l = lockNo; if (!o) return Promise.reject(new Error('Open your vault first'));
      return change(visit, st => { const s = st.own ?? st.old; if (l !== lockNo || !st.saved?.pin || !s) throw new Error('Open your vault first'); const e = st.own ? s : { ...s, shared: true }; return { ...e, ids: o === 'decoy' ? s.ids : s.ids.filter(x => x !== id), ...(s.dec ? { dec: s.dec.filter(x => x !== id) } : {}) }; }); },
    /** 13. The caller has asked for the phone's unlock, for this account and visit: pass what visitNo() gave before asking. */
    reset: (v: number) => { const a = get().account; return turn(async () => {
      const ok = () => { const s = get(); if (v !== visit || d.me() !== a || s.account !== a || !(s.ready || s.why === 'lost' || s.why === 'damaged')) throw new Error('Account changed. Try again.'); };
      ok(); await put(accountKey(a), { ...EMPTY }); if (v === visit) set({ ...view({ ...EMPTY }, get().old, a), ready: true, why: null, open: null }); await remember(accountKey(a)).catch(() => {}); }); },
    visitNo: () => visit,
    /** 2. For an account that wasn't here first. The caller has asked for the phone's unlock; it must have one of the chats too. Then the old PIN may be asked. */
    admit: (v: number) => { const a = get().account; return turn(async () => {
      const s = get(); if (v !== visit || d.me() !== a || s.account !== a || !s.ready || !s.theirs || !a || !d.plain) throw new Error('Account changed. Try again.');
      if (!d.chats().some(c => hiddenIds(null, s.old).includes(c))) throw new Error('None of this account’s chats is in it. If your chats haven’t loaded yet, try again when they have.');
      await writeNote({ ...note, first: [...new Set([...(note.first ?? []), a])], proved: [...new Set([...note.proved, a])] }); if (v === visit) set(view(s.own, s.old, a)); }); },
    /** The signed-in accounts are known now, perhaps none. */
    hydrated: async () => { await turn(async () => { if (!d.plain) return; note = readNote(await d.plain.get(NOTE_KEY)); await begin(); }, false).catch(() => {}); await load(); },
    /** The account's chats changed: whether the old list is its own may be known now. */
    chatsChanged: () => { const s = get(); if (!s.ready || s.own || !s.old) return; const n = view(s.own, s.old, s.account); if (n.theirs !== s.theirs) { set(n); turn(() => rememberOwner(s.account)).catch(() => {}); } },
    /** So a restart goes on where it was. */
    keep: (all: boolean) => { for (const k of mem.keys()) { const t = tNow(k); if (t.n && (all || t.wait)) tSave(k).catch(() => {}); } },
    idle: async () => { let q; do { q = queue; await q; await tq; } while (q !== queue); },
  };
}
export const lists = (s: Pick<VaultState, 'own' | 'old'>) => ({ ids: hiddenIds(s.own, s.old), dec: decoyIds(s.own, s.old) });
