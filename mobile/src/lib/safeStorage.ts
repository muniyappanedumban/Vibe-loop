// A saved list is never replaced before it has been read. zustand writes the whole state at the first change, also while the read is still running or
// after it failed: then everything that was on disk is gone. Here writes wait until a read has answered; a read that fails or doesn't answer is tried again.
import AsyncStorage from '@react-native-async-storage/async-storage';

export const READ_MS = { ms: 10_000, again: 1_000, max: 30_000 };
/** The promise, or a failure when it doesn't answer in time. */
export function inTime<T>(p: Promise<T>, ms: number): Promise<T> {
  let t: any; const late = new Promise<never>((_, no) => { t = setTimeout(() => no(new Error('The phone’s storage isn’t answering')), ms); });
  return Promise.race([p, late]).finally(() => clearTimeout(t));
}
/** The first that answers; fails only when all have failed. */
const first = <T>(ps: Promise<T>[]): Promise<T> => new Promise((ok, no) => { let left = ps.length; ps.forEach(p => p.then(ok, e => { if (!--left) no(e); })); });
type Store = { setState: (x: any) => void; persist: { rehydrate: () => Promise<void> | void } };
/** `fix` may add to what was read (the session's journal). A text that isn't JSON is put aside under "<name>.broken" and counts as empty: otherwise
 *  nothing could be saved on that phone ever again. */
export function safeStorage(name: string, fix?: (raw: string | null) => Promise<string | null>) {
  let ready = false, held = false, store: Store | null = null, wait = READ_MS.again, again: any = null, writing = 0; let reads: Promise<string | null>[] = [];
  return {
    raw: {
      getItem: async (key: string) => { const one = (async () => {
        let v = await AsyncStorage.getItem(key);
        if (v !== null) try { const j = JSON.parse(v); if (j === null) v = null; else if (typeof j !== 'object' || Array.isArray(j)) throw 0; } catch { await AsyncStorage.setItem(name + '.broken', v!); v = null; }
        return fix ? fix(v) : v;
      })(); reads = [...reads.slice(-5), one]; const v = await inTime(first(reads), READ_MS.ms); reads = []; return v; },   // a read that answers late is taken too, whichever try it belonged to
      /** false: not written yet (the list hasn't been read, or the storage refused): it is tried again with the state of that moment. */
      setItem: async (key: string, v: string): Promise<boolean> => {
        if (!ready) { held = true; return false; }
        writing++; const n = writing;
        try { await AsyncStorage.setItem(key, v); if (n === writing) writing = 0; return true; } catch { clearTimeout(again); again = setTimeout(() => store?.setState({}), READ_MS.max); return false; }
      },
      removeItem: (key: string) => AsyncStorage.removeItem(key),
    },
    /** persist's onRehydrateStorage. */
    onRehydrate: (): any => (_: unknown, err?: unknown) => {
      if (!err) { ready = true; wait = READ_MS.again; if (held) { held = false; Promise.resolve().then(() => store?.setState({})); } return; }
      setTimeout(() => { store?.persist.rehydrate(); }, wait); wait = Math.min(READ_MS.max, wait * 2);
    },
    attach: (s: Store) => { store = s; },
    ready: () => ready,
    /** Everything changed so far is on disk. false: not within the time. */
    idle: async (ms = 30_000): Promise<boolean> => { for (let t = 0; t < ms; t += 20) { if (ready && !held && !writing) return true; await new Promise(r => setTimeout(r, 20)); } return false; },
    /** The next successful read must be followed by a write (what was read has been completed). */
    write: () => { held = true; },
  };
}
