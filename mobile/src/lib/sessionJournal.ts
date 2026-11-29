// Who signed in or out while the account list on disk couldn't be read yet: one small record per account, beside the list, written BEFORE the account's
// tokens. The next good read adds them to the list, so no account and no token is left with nobody to open or delete it, even when the app is killed.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { inTime } from './safeStorage';

type Account = { id: string; handle: string; name: string; hue: number };
const PRE = 'vibeloop-session-new.';
export const JOURNAL_MS = { ms: 5_000 };
let used = new Set<string>();   // what the next write of the list takes over
const mark = (id: string) => { used.add(PRE + id); };
export const noteIn = (a: Account) => (mark(a.id), inTime(AsyncStorage.setItem(PRE + a.id, JSON.stringify({ a })), JOURNAL_MS.ms));
export const noteOut = (id: string) => (mark(id), inTime(AsyncStorage.setItem(PRE + id, JSON.stringify({ gone: true })), JOURNAL_MS.ms));
/** The list as it was read, with the records added. The records stay until the list has been written (clean). */
export async function withJournal(raw: string | null, mustWrite: () => void): Promise<string | null> {
  const keys = (await AsyncStorage.getAllKeys()).filter(k => k.startsWith(PRE)); if (!keys.length) return raw;
  const doc = raw ? JSON.parse(raw) : { state: {}, version: 0 }; const s = (doc.state ??= {}); let list: Account[] = Array.isArray(s.accounts) ? s.accounts : [];
  for (const k of keys) {
    const id = k.slice(PRE.length); let r: any = null; try { r = JSON.parse((await AsyncStorage.getItem(k)) ?? 'null'); } catch { /* damaged: nothing to add */ }
    if (r?.gone) { list = list.filter(x => x.id !== id); if (s.activeId === id) { s.activeId = null; s.mode = 'none'; } }
    else if (r?.a?.id === id) { list = [...list.filter(x => x.id !== id), r.a]; if (!s.activeId) { s.activeId = id; s.mode = 'online'; } }
  }
  s.accounts = list; keys.forEach(k => used.add(k)); mustWrite(); return JSON.stringify(doc);
}
export const clean = async () => { const k = used; used = new Set(); for (const x of k) await AsyncStorage.removeItem(x).catch(() => {}); };
