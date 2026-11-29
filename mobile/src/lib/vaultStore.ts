/** The vault's store. The numbers refer to docs/VAULT_INVARIANTS.md; everything outside is passed in, so the tests run this very code. */
import { EMPTY, accountKey, decoyIds, hiddenIds, maySetUp, pickSaved, readSaved, type Open, type Saved } from './vaultRules';
import { NONE, count, pass, readTries, say, type Tries } from './pinLimit';

export const OLD_KEY = 'vibeloop.vault.v1'; export const NOTE_KEY = 'vibeloop.vault.note';
export const oldTries = `${OLD_KEY}.tries`; export const ownTries = (a: string | null) => `${accountKey(a)}.tries`;
export type Deps = {
  secure: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> };
  plain: { get(k: string): Promise<string | null>; set(k: string, v: string): Promise<void> } | null;   // ordinary storage; none in a browser, where both are the same
  me(): string | null; signedIn(): string[]; chats(): string[]; clock(): number;
  fast(salt: string, pin: string): string; newSalt(): string; newKdf(): Promise<NonNullable<Saved['kdf']>>; wrap(f: string, k: NonNullable<Saved['kdf']>): Promise<string>;
};
/** why: null fine · read (storage can't be read, try again) · lost (there was a vault, storage has none) · damaged. theirs: the old list isn't known to be this account's, so its PIN is never asked. */
export type VaultState = { ready: boolean; why: null | 'read' | 'lost' | 'damaged'; account: string | null; own: Saved | null; old: Saved | null; saved: Saved | null; theirs: boolean; open: Open };
type Note = { had: string[]; first: string[] | null };
export const START: VaultState = { ready: false, why: null, account: null, own: null, old: null, saved: null, theirs: false, open: null };
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ (b.charCodeAt(i) || 0); return d === 0; };
class Damaged extends Error {}
const entry = (t: string | null): Saved | null => { if (t === null) return null; try { const s = readSaved(JSON.parse(t)); if (s) return s; } catch { /* below */ } throw new Damaged(); };
const strs = (x: unknown): x is string[] => Array.isArray(x) && x.every(i => typeof i === 'string');
/** A note that makes no sense: nobody is known to have been here first. Whether an entry is missing can't be told then, so a missing one counts as lost. */
const readNote = (t: string | null): Note | null => { if (t === null) return { had: [], first: null }; try { const n = JSON.parse(t); if (strs(n?.had) && (n.first === null || strs(n.first))) return n; } catch { /* below */ } return null; };

export function vaultStore(d: Deps, get: () => VaultState, set: (p: Partial<VaultState>) => void) {
  let queue: Promise<unknown> = Promise.resolve();   // 4
  const turn = <T,>(f: () => Promise<T>): Promise<T> => { const p = queue.then(f); queue = p.catch(() => {}); return p; };
  let visit = 0;   // goes up whenever the account changes or its entries are read again
  let lockNo = 0;  // goes up whenever the vault locks
  let first: string[] = []; let note: Note | null = null;
  const put = (k: string, v: unknown) => d.secure.set(k, JSON.stringify(v));

  /** 9, 10. The counts, by key, kept here while the app runs: storage changed behind our back, or a failed save, can't bring tries back. */
  const mem = new Map<string, { t: Tries; at: number }>(); let tq: Promise<unknown> = Promise.resolve();
  const tNow = (k: string) => { const m = mem.get(k)!; const n = d.clock(); m.t = pass(m.t, n - m.at); m.at = n; return m.t; };
  const tRead = async (k: string) => { if (!mem.has(k)) { const x = await d.secure.get(k); let t = NONE; if (x !== null) { let v: unknown = 'damaged'; try { v = JSON.parse(x) ?? 'damaged'; } catch { /* damaged */ } t = readTries(v); } if (!mem.has(k)) mem.set(k, { t, at: d.clock() }); } return tNow(k); };
  const tSave = (k: string, t?: Tries) => { if (t) mem.set(k, { t, at: d.clock() }); const p = tq.then(() => put(k, tNow(k))); tq = p.catch(() => {}); return p; };
  const tKey = (s: VaultState) => (s.own && !s.own.shared ? ownTries(s.account) : oldTries);

  /** 2. Is the old list known to be this account's? */
  const mine = (a: string | null, old: Saved | null) => !!a && first.includes(a) && d.chats().some(c => hiddenIds(null, old).includes(c));
  const view = (own: Saved | null, old: Saved | null, a: string | null) => { const saved = pickSaved(own, old); const theirs = !own && !!saved && !mine(a, old); return { own, old, saved: theirs ? null : saved, theirs }; };
  const slowed = async (s: Saved): Promise<Saved> => { const kdf = await d.newKdf(); return { ...s, kdf, pin: await d.wrap(s.pin, kdf), ...(s.decoy ? { decoy: await d.wrap(s.decoy, kdf) } : {}) }; };
  /** After the entry: a note without an entry would close every chat. A note that is missing is written when the entry is next read. */
  const remember = async (k: string) => { if (!d.plain) return; const n = note ?? { had: [], first: [] }; if (n.had.includes(k)) { if (note) return; } const v = { ...n, had: [...new Set([...n.had, k])] }; await d.plain.set(NOTE_KEY, JSON.stringify(v)); note = v; };

  const load = (): Promise<void> => {
    const a = d.me(); if (get().ready && get().account === a) return Promise.resolve();
    const v = ++visit; lockNo++; set({ ...START, account: a });
    return turn(async () => {
      if (v !== visit) return;
      try {
        if (d.plain) note = readNote(await d.plain.get(NOTE_KEY)); else note = note ?? { had: [], first: null };
        const [x, y] = [await d.secure.get(accountKey(a)), await d.secure.get(OLD_KEY)];
        const lost = (k: string) => !!d.plain && (!note || note.had.includes(k));
        if (x === null && lost(accountKey(a))) { if (v === visit) set({ why: 'lost' }); return; }
        const own = entry(x);
        if (!own && y === null && lost(OLD_KEY)) { if (v === visit) set({ why: 'lost' }); return; }   // 1: with an own entry the old one doesn't matter
        let old: Saved | null = null; try { old = entry(y); } catch (e) { if (!own) throw e; }
        if (own) await remember(accountKey(a)); if (old) await remember(OLD_KEY);
        if (old && a && d.plain && note && note.first === null) { const n = { ...note, first: d.signedIn() }; await d.plain.set(NOTE_KEY, JSON.stringify(n)); note = n; }
        if (!d.plain) first = d.signedIn(); else first = note?.first ?? [];
        await tRead(own && !own.shared ? ownTries(a) : oldTries).catch(() => {});
        if (v === visit && d.me() === a) { set({ ...view(own, old, a), ready: true, why: null, open: null }); turn(() => harden(v)).catch(() => {}); }
      } catch (e) { if (v === visit) set({ why: e instanceof Damaged ? 'damaged' : 'read' }); }   // 12
    });
  };
  /** 5, 6. v: the visit it was asked in. */
  const change = (v: number, make: (s: VaultState) => Saved, after: () => Partial<VaultState> = () => ({})) => { const a = get().account; return turn(async () => {
    const ok = () => { if (v !== visit || d.me() !== a || get().account !== a || !get().ready) throw new Error('Account changed. Try again.'); };
    ok(); const e = make(get()); await put(accountKey(a), e); if (v === visit) set({ ...view(e, get().old, a), ...after() }); await remember(accountKey(a)).catch(() => {});
  }); };
  /** 7 */
  const harden = async (v: number) => {
    const s = get(); if (v !== visit || !s.ready) return;
    if (s.own?.pin && !s.own.kdf) { const e = await slowed(s.own); if (v !== visit || d.me() !== s.account) return; await put(accountKey(s.account), e); if (v === visit) set(view(e, get().old, s.account)); }
    const o = get().old; if (v === visit && o?.pin && !o.kdf) { const e = await slowed(o); await put(OLD_KEY, e); if (v === visit) set(view(get().own, e, s.account)); }
  };
  let busy = false;
  return {
    load,
    /** 3, 9 */
    setPins: async (pin: string, decoy?: string) => {
      const v = visit, l = lockNo, a = get().account; const free = () => { const s = get(); if (v !== visit || d.me() !== a) throw new Error('Account changed. Try again.'); if (!maySetUp(s.ready, s.own, s.old)) throw new Error('A vault is already set up on this phone'); };
      free(); const salt = d.newSalt(), kdf = await d.newKdf();
      const e: Saved = { salt, kdf, pin: await d.wrap(d.fast(salt, pin), kdf), ...(decoy ? { decoy: await d.wrap(d.fast(salt, decoy), kdf) } : {}), ids: [] };
      await change(v, () => { free(); return e; }, () => (l === lockNo ? { open: 'real' } : {}));
      await tSave(ownTries(a), NONE).catch(() => {});
    },
    /** 10, 11, 14 */
    unlock: async (pin: string): Promise<{ ok: boolean; text: string }> => {
      const s0 = get(); if (!s0.ready || s0.account !== d.me() || !s0.saved?.pin) return { ok: false, text: 'Try again in a moment' };
      if (busy) return { ok: false, text: 'Checking…' };
      busy = true; const l = lockNo, v = visit, s = s0.saved, key = tKey(s0);
      try {
        let t: Tries; try { t = await tRead(key); } catch { return { ok: false, text: 'Couldn’t read this phone’s secure storage. Try again.' }; }
        if (t.wait > 0) return { ok: false, text: `Too many tries. Try again in ${say(t.wait)}.` };
        try { await tSave(key, count(t)); } catch { return { ok: false, text: 'Couldn’t save to this phone’s secure storage. Try again.' }; }
        const f = d.fast(s.salt, pin); const h = s.kdf ? await d.wrap(f, s.kdf) : f; const real = same(h, s.pin); const dec = same(h, s.decoy ?? '');
        if (!real && !dec) { const w = tNow(key).wait; return { ok: false, text: w ? `Wrong PIN. Try again in ${say(w)}.` : 'Wrong PIN' }; }
        await tSave(key, t).catch(() => {});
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
    /** The account's chats changed: whether the old list is its own may be known now. */
    chatsChanged: () => { const s = get(); if (!s.ready || s.own || !s.old) return; const n = view(s.own, s.old, s.account); if (n.theirs !== s.theirs) set(n); },
    /** So a restart goes on where it was. */
    keep: (all: boolean) => { for (const k of mem.keys()) { const t = tNow(k); if (t.n && (all || t.wait)) tSave(k).catch(() => {}); } },
    idle: async () => { let q; do { q = queue; await q; await tq; } while (q !== queue); },
  };
}
export const lists = (s: Pick<VaultState, 'own' | 'old'>) => ({ ids: hiddenIds(s.own, s.old), dec: decoyIds(s.own, s.old) });
