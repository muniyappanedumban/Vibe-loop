/** The vault's store. The numbers refer to docs/VAULT_INVARIANTS.md; everything outside is passed in, so the tests run this very code. */
import { EMPTY, accountKey, decoyIds, hiddenIds, maySetUp, pickSaved, readSaved, type Open, type Saved } from './vaultRules';
import { NONE, count, pass, readTries, say, type Tries } from './pinLimit';

export const OLD_KEY = 'vibeloop.vault.v1'; export const NOTE_KEY = 'vibeloop.vault.note', NOTE_COPY = 'vibeloop.vault.note.copy';
export const oldTries = `${OLD_KEY}.tries`; export const ownTries = (a: string | null) => `${accountKey(a)}.tries`;
export type Deps = {
  secure: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> };
  plain: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> } | null;   // ordinary storage; none in a browser, where both are the same
  /** Has the list of signed-in accounts been read from storage? */
  known?(): 'no' | 'yes' | 'failed';
  /** A browser: several copies of the app may run. ok: this browser can make them take turns. */
  tabs?: { ok: boolean; run<T>(f: () => Promise<T>): Promise<T> };
  /** The accounts that were in the STORED session; someone who signed in before it was read is not among them. */ signedIn(): string[]; me(): string | null; /** The chats of a COMPLETED load, and whose they are; null = none was completed. */ chats(): { account: string | null; ids: string[] } | null; clock(): number;
  fast(salt: string, pin: string): string; newSalt(): string; newKdf(): Promise<NonNullable<Saved['kdf']>>; wrap(f: string, k: NonNullable<Saved['kdf']>): Promise<string>;
};
/** why: null fine · read (storage can't be read, try again) · lost (there was a vault, storage has none) · damaged. theirs: the old list isn't known to be this account's, so its PIN is never asked. waits: that may change when the chat list has loaded. */
export type VaultState = { ready: boolean; why: null | 'read' | 'lost' | 'damaged'; account: string | null; own: Saved | null; old: Saved | null; saved: Saved | null; theirs: boolean; waits: boolean; open: Open };
/** had: keys that were there once. first: who may be asked the old PIN (signed in at the first run, or confirmed with the phone's unlock). making: an entry that is
 *  being stored for the first time. unsure: an earlier note was damaged or gone, so a missing entry can't be trusted. Kept twice: in ordinary storage, which survives
 *  when the phone's secure storage loses its key, and in secure storage, which survives a reinstall on iOS together with the entries. */
type Note = { had: string[]; first: string[] | null; making?: string[]; unsure?: boolean };
export const START: VaultState = { ready: false, why: null, account: null, own: null, old: null, saved: null, theirs: false, waits: false, open: null };
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ (b.charCodeAt(i) || 0); return d === 0; };
class Damaged extends Error {}
const entry = (t: string | null): Saved | null => { if (t === null) return null; try { const s = readSaved(JSON.parse(t)); if (s) return s; } catch { /* below */ } throw new Damaged(); };
const strs = (x: unknown): x is string[] => Array.isArray(x) && x.every(i => typeof i === 'string');
const parseNote = (t: string | null): Note | 'none' | 'bad' => { if (t === null) return 'none'; try { const n = JSON.parse(t); if (strs(n?.had) && (n.making === undefined || strs(n.making)) && (n.first === null || strs(n.first)) && (n.unsure === undefined || n.unsure === true)) return n; } catch { /* below */ } return 'bad'; };
/** One note out of two. Where they differ the more careful one counts. Neither can be understood: nobody is known to have been here first, and a missing entry is lost, for every account, for good. */
export const readNote = (x: string | null, y: string | null = null): Note => {
  const both = [parseNote(x), parseNote(y)]; const ok = both.filter((n): n is Note => typeof n === 'object');
  if (!ok.length) return both.includes('bad') ? { had: [], first: [], unsure: true } : { had: [], first: null };
  const had = [...new Set(ok.flatMap(n => n.had))]; const firsts = ok.map(n => n.first).filter((f): f is string[] => f !== null); const making = [...new Set(ok.flatMap(n => n.making ?? []))].filter(k => !had.includes(k));
  if (both.includes('bad')) return { had, first: [], ...(making.length ? { making } : {}), unsure: true };   // the good one may be the older: what it knows stays, and more may have been there
  return { had, first: firsts.length ? firsts.reduce((p, f) => p.filter(a => f.includes(a))) : null, ...(making.length ? { making } : {}), ...(ok.some(n => n.unsure) ? { unsure: true as const } : {}) };
};

export function vaultStore(d: Deps, get: () => VaultState, set: (p: Partial<VaultState>) => void) {
  let queue: Promise<unknown> = Promise.resolve();   // 4
  /** Across tabs too. must: refuse where a browser can't do that; only reading may go on without. */
  const alone = <T,>(f: () => Promise<T>, must = true): Promise<T> => (!d.tabs ? f() : d.tabs.ok ? d.tabs.run(f) : must ? Promise.reject(new Error('This browser can’t keep a vault safe. Use the app.')) : f());
  const turn = <T,>(f: () => Promise<T>, must = true): Promise<T> => { const p = queue.then(() => alone(f, must)); queue = p.catch(() => {}); return p; };
  let visit = 0;   // goes up whenever the account changes or its entries are read again
  let lockNo = 0;  // goes up whenever the vault locks
  let readUnknown = false;   // read while the signed-in accounts could not be known
  let running: { visit: number; p: Promise<void> } | null = null;
  let note: Note = readNote(null); const late = new Set<string>();   // seen signed in while the session could not be read: never first
  let blank = false;   // blank: nobody counts as first only because the session couldn't be read; undone if it answers while the app runs
  let proved = 0;   // the visit in which the account was found to have one of the old list's chats; never stored
  /** A save that throws may still have been stored: what is there now decides. */
  const put = async (k: string, v: unknown) => { const t = JSON.stringify(v); try { await d.secure.set(k, t); } catch (e) { if (await d.secure.get(k).catch(() => null) !== t) throw e; } };

  /** 9, 10. The counts, by key, kept here while the app runs: storage changed behind our back, or a failed save, can't bring tries back. */
  const mem = new Map<string, { t: Tries; at: number; pin: number }>();   // pin: goes up with a new PIN, so nothing of the old one's count is written back
  let tq: Promise<unknown> = Promise.resolve();
  const tNow = (k: string) => { const m = mem.get(k)!; const n = d.clock(); m.t = pass(m.t, n - m.at); m.at = n; return m.t; };
  const tRead = async (k: string) => { if (!mem.has(k) || d.tabs) { const x = await d.secure.get(k); let t = NONE; if (x === null && d.plain && (note.unsure || note.had.includes(k))) t = readTries('damaged'); else if (x !== null) { let v: unknown = 'damaged'; try { v = JSON.parse(x) ?? 'damaged'; } catch { /* damaged */ } t = readTries(v); } const m = mem.get(k); if (!m) mem.set(k, { t, at: d.clock(), pin: 0 }); else if (d.tabs) { const n = tNow(k); m.t = { n: Math.max(n.n, t.n), wait: Math.max(n.wait, t.wait), run: Math.min(n.run, t.run) }; } } return tNow(k); };
  const tSave = (k: string, t?: Tries) => { if (t) mem.set(k, { t, at: d.clock(), pin: mem.get(k)?.pin ?? 0 }); const p = tq.then(() => put(k, tNow(k))); tq = p.catch(() => {}); return p; };
  const tKey = (s: VaultState) => (s.own && !s.own.shared ? ownTries(s.account) : oldTries);

  /** 2. Is the old list known to be this account's? */
  const mine = (a: string | null, old: Saved | null) => { if (!a || !(note.first ?? []).includes(a)) return false; if (proved === visit) return true; const c = d.chats(); if (!c || c.account !== a || d.me() !== a || !c.ids.some(i => hiddenIds(null, old).includes(i))) return false; proved = visit; return true; };   // within a visit it stays: chats that can't be read later prove nothing
  const view = (own: Saved | null, old: Saved | null, a: string | null) => { const saved = pickSaved(own, old); const theirs = !own && !!saved && !mine(a, old); return { own, old, saved: theirs ? null : saved, theirs, waits: theirs && !!a && (note.first ?? []).includes(a) && d.chats()?.account !== a, ...(theirs ? { open: null } : {}) }; };
  const slowed = async (s: Saved): Promise<Saved> => { const kdf = await d.newKdf(); return { ...s, kdf, pin: await d.wrap(s.pin, kdf), ...(s.decoy ? { decoy: await d.wrap(s.decoy, kdf) } : {}) }; };
  /** After the entry: a note without an entry would close every chat. A note that is missing is written when the entry is next read. */
  const writeNote = async (n: Note) => { if (d.plain) { const t = JSON.stringify(n); await d.secure.set(NOTE_COPY, t); await d.plain.set(NOTE_KEY, t); } note = n; };
  const loadNote = async () => { if (!d.plain) return; const [x, y] = [await d.plain.get(NOTE_KEY), await d.secure.get(NOTE_COPY)]; note = readNote(x, y); if (x !== y) await writeNote(note).catch(() => {}); };
  const remember = async (k: string) => { if (d.plain && (!note.had.includes(k) || note.making?.includes(k))) { const { making, ...n } = note; const m = (making ?? []).filter(x => x !== k); await writeNote({ ...n, had: [...new Set([...n.had, k])], ...(m.length ? { making: m } : {}) }); } };
  const making = async (k: string) => { if (d.plain && !note.had.includes(k) && !note.making?.includes(k)) await writeNote({ ...note, making: [...(note.making ?? []), k] }); };
  /** An entry this version has worked on, which the note doesn't know: the note that knew it is gone, and with it what else there was. */
  const evidence = async (k: string, e: Saved | null) => { if (d.plain && e?.kdf && !note.had.includes(k) && !note.making?.includes(k) && !note.unsure) await writeNote({ had: note.had, first: [], unsure: true }); };

  /** Who was here first, before anything else; nobody signed in is an answer too. */
  const known = () => d.known?.() ?? 'yes';
  const begin = async () => {
    const k = known(); if (k === 'no') return; if (!d.plain) { note = { ...note, first: k === 'yes' ? d.signedIn() : [] }; return; }
    if (k === 'failed') { if (note.first === null) { await writeNote({ ...note, first: [] }); blank = true; } }
    else if (note.first === null || blank) { await writeNote({ ...note, first: [...new Set([...(note.first ?? []), ...d.signedIn().filter(x => !late.has(x))])] }); blank = false; }
  };
  /** Another tab may have changed what is stored. A changed PIN closes the vault here. */
  const refresh = async (): Promise<boolean> => { if (!d.tabs) return false; const s = get(); const own = entry(await d.secure.get(accountKey(s.account))), old = entry(await d.secure.get(OLD_KEY)); const n = view(own, old, s.account); if (n.saved?.salt !== s.saved?.salt) { lockNo++; mem.delete(ownTries(s.account)); set({ ...n, open: null }); return true; } set(n); return false; };

  const load = (again = false): Promise<void> => {
    // 15. A visit ends only when the account changes, or to read again what couldn't be read. Nothing else that happens to the app may end it.
    const a = d.me(), s = get(); if (!again && s.account === a && visit > 0) { if (running?.visit === visit) return running.p; if (s.ready && d.tabs) return turn(refresh, false).then(() => {}, () => {}); if (s.ready || s.why === 'lost' || s.why === 'damaged') return Promise.resolve(); }
    const v = ++visit; lockNo++; set({ ...START, account: a });
    const p = turn(async () => {
      try {
        if (v !== visit || known() === 'no') return;   // who is signed in isn't known yet: nothing is read, chats stay closed; sessionKnown() loads again
        await loadNote();
        readUnknown = known() !== 'yes'; if (readUnknown && a) late.add(a); await begin();
        const [x, y] = [await d.secure.get(accountKey(a)), await d.secure.get(OLD_KEY)];
        const lost = (k: string) => !!d.plain && (!!note.unsure || note.had.includes(k));
        for (const [k, t] of [[accountKey(a), x], [OLD_KEY, y]] as const) { let e = null; try { e = entry(t); } catch { /* below */ } await evidence(k, e); }
        if (x === null && lost(accountKey(a))) { if (v === visit) set({ why: 'lost' }); return; }
        const own = entry(x);
        if (!own && y === null && lost(OLD_KEY)) { if (v === visit) set({ why: 'lost' }); return; }   // 1: with an own entry the old one doesn't matter
        let old: Saved | null = null; try { old = entry(y); } catch (e) { if (!own) throw e; }
        if (own) await remember(accountKey(a)).catch(() => {}); if (old) await remember(OLD_KEY);
        await tRead(own && !own.shared ? ownTries(a) : oldTries).catch(() => {});
        if (v === visit && d.me() === a) { set({ ...view(own, old, a), ready: true, why: null, open: null }); if (known() === 'yes') turn(() => harden(v)).catch(() => {}); }
      } catch (e) { if (v === visit) set({ why: e instanceof Damaged ? 'damaged' : 'read' }); }   // 12
      finally { if (running?.visit === v) running = null; }
    }, false);
    running = { visit: v, p }; return p;
  };
  /** 5, 6. v: the visit it was asked in. */
  const change = (v: number, make: (s: VaultState) => Saved, after: () => Partial<VaultState> = () => ({})) => { const a = get().account; return turn(async () => {
    const ok = () => { if (v !== visit || d.me() !== a || get().account !== a || !get().ready) throw new Error('Account changed. Try again.'); };
    ok(); await refresh(); ok(); const e = make(get()); if (!get().own) { await making(accountKey(a)).catch(() => { throw new Error('This phone’s storage is full or can’t be written. Nothing was changed.'); }); ok(); } await put(accountKey(a), e); if (v === visit) set({ ...view(e, get().old, a), ...after() }); await remember(accountKey(a)).catch(() => {});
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
    load: () => load(),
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
      const s0 = get(); if (!s0.ready || s0.account !== d.me() || (!d.tabs && !s0.saved?.pin)) return { ok: false, text: 'Try again in a moment' };
      if (busy) return { ok: false, text: 'Checking…' };
      busy = true; let l = lockNo; const v = visit;
      try {
        // Reading, waiting and counting are one step, in every tab.
        const c: Awaited<ReturnType<typeof tryOnce>> = await alone(async () => { if (await refresh() && lockNo === l + 1) l = lockNo;   // another tab's new PIN closed it here, nobody left the app
          const s1 = get(); if (v !== visit || !s1.saved?.pin) return { text: 'Try again in a moment' }; return tryOnce(s1); }).catch((e: any) => ({ text: /browser/.test(e?.message) ? e.message as string : 'Couldn’t read this phone’s secure storage. Try again.' }));
        if ('text' in c) return { ok: false, text: c.text };
        const { s, key, t, pinNo } = c;
        const f = d.fast(s.salt, pin); const h = s.kdf ? await d.wrap(f, s.kdf) : f; const real = same(h, s.pin); const dec = same(h, s.decoy ?? '');
        if (!real && !dec) { const w = tNow(key).wait; return { ok: false, text: w ? `Wrong PIN. Try again in ${say(w)}.` : 'Wrong PIN' }; }
        if (mem.get(key)?.pin === pinNo) await alone(() => tSave(key, t)).catch(() => {});
        const n = get(); if (l !== lockNo || v !== visit || d.me() !== s0.account || !n.saved || n.saved.salt !== s.salt) return { ok: false, text: '' };
        set({ open: real ? 'real' : 'decoy' }); if (!n.own) change(v, st => st.own ?? { ...st.old!, shared: true }).catch(() => {});   // 2: from now on this account has its own copy, whichever PIN it was, and needs no loaded list
        return { ok: true, text: '' };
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
      ok(); await making(accountKey(a)).catch(() => {}); ok(); await put(accountKey(a), { ...EMPTY }); if (v === visit) set({ ...view({ ...EMPTY }, get().old, a), ready: true, why: null, open: null }); await remember(accountKey(a)).catch(() => {}); }); },
    visitNo: () => visit,
    /** 2. For an account that wasn't here first. The caller has asked for the phone's unlock; it must have one of the chats too. Then the old PIN may be asked. */
    admit: (v: number) => { const a = get().account; return turn(async () => {
      const s = get(); if (v !== visit || d.me() !== a || s.account !== a || !s.ready || !s.theirs || !a || !d.plain) throw new Error('Account changed. Try again.');
      const c = d.chats(); if (!c || c.account !== a || !c.ids.some(i => hiddenIds(null, s.old).includes(i))) throw new Error('None of this account’s chats is in it. If your chats haven’t loaded yet, try again when they have.');
      await writeNote({ ...note, first: [...new Set([...(note.first ?? []), a])] }); if (v === visit) set(view(s.own, s.old, a)); }); },
    /** The signed-in accounts are known now (perhaps none), or it is known that they can't be read: then nobody counts as first. Read again if it was read without knowing. */
    sessionKnown: async () => { const k = known(); await turn(async () => { if (!d.plain || k !== 'yes') return; await loadNote(); await begin(); }, false).catch(() => {}); await load(k === 'yes' && get().ready && readUnknown); },
    /** The account's chats changed: whether the old list is its own may be known now. */
    chatsChanged: () => { const s = get(); if (!s.ready || s.own || !s.old) return; const n = view(s.own, s.old, s.account); if (n.theirs !== s.theirs || n.waits !== s.waits) set(n); },
    /** So a restart goes on where it was. */
    keep: (all: boolean) => { for (const k of mem.keys()) { const t = tNow(k); if (t.n && (all || t.wait)) alone(async () => { if (d.tabs) await tRead(k); await tSave(k); }).catch(() => {}); } },
    idle: async () => { let q; do { q = queue; await q; await tq; } while (q !== queue); },
  };
}
export const lists = (s: Pick<VaultState, 'own' | 'old'>) => ({ ids: hiddenIds(s.own, s.old), dec: decoyIds(s.own, s.old) });
