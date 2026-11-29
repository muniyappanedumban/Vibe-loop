// Every sign-in and sign-out on this phone is one small record beside the account list, written BEFORE the tokens and removed only after a list that
// contains it has been written. Whatever is killed in between, the next start finishes it: no account and no token is left with nobody to open or delete it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { inTime } from './safeStorage';

type Account = { id: string; handle: string; name: string; hue: number };
type Rec = { id: string; a?: Account; gone?: string | null };   // gone: the print of the token that was signed out
const PRE = 'vibeloop-session-new.';
export const JOURNAL_MS = { ms: 5_000 };
/** A short print of a token (not the token, nothing can be got back from it): is what is stored still what was signed out? */
export const print = (t: string | null): string | null => { if (!t) return null; let h = 0x811c9dc5; for (let i = 0; i < t.length; i++) { h ^= t.charCodeAt(i); h = Math.imul(h, 0x01000193); } return (h >>> 0).toString(36) + t.length; };
let last = 0; const settled = new Set<string>(); const open = new Set<string>();   // open: of a move that is under way in this very process
const refused = new Set<string>();
/** The key sorts by time: a record that lands late never overrules a later one. */
const write = async (r: Rec): Promise<string> => {
  last = Math.max(Date.now(), last + 1); const k = `${PRE}${String(last).padStart(15, '0')}.${r.id}`;
  open.add(k); const w = AsyncStorage.setItem(k, JSON.stringify(r)); w.then(() => { if (refused.has(k)) AsyncStorage.removeItem(k).catch(() => {}); }, () => {});   // landed after its time limit, or after it was no longer wanted
  try { await inTime(w, JOURNAL_MS.ms); } catch (e) { drop(k); throw e; }
  return k;
};
export const noteIn = (a: Account) => write({ id: a.id, a });
export const noteOut = (id: string, token: string | null) => write({ id, gone: print(token) });
/** What it says is in the state now: the next list that is written contains it. */
export const settle = (k: string | null) => { if (k) { open.delete(k); settled.add(k); } };
/** What it says didn't happen. (If the app is killed before it is gone: a sign-in record without a token says nothing.) */
export const drop = (k: string | null) => { if (!k) return; open.delete(k); refused.add(k); AsyncStorage.removeItem(k).catch(() => {}); };
/** Taken when a list is about to be written; the returned function removes those records once it has been. */
export const taken = () => { const ks = [...settled]; return async () => { for (const k of ks) { settled.delete(k); refused.add(k); await AsyncStorage.removeItem(k).catch(() => {}); } }; };

const isObj = (x: any) => !!x && typeof x === 'object' && !Array.isArray(x);
export type Secure = { /** the account's lock: a sign-in may be under way while the list is still being read */ alone: <T>(id: string, fn: () => Promise<T>) => Promise<T>; token: (id: string) => Promise<string | null>; clear: (id: string) => Promise<void>; /** finishes a sign-out that was cut off */ forget: (id: string) => Promise<void> };
/** The list as it was read, whatever it looks like, with the records added. A token that can't be read fails the whole read: it is tried again. */
export async function withJournal(raw: string | null, secure: Secure, mustWrite: () => void): Promise<string | null> {
  const keys = (await AsyncStorage.getAllKeys()).filter(k => k.startsWith(PRE)).sort();
  let doc: any = raw === null ? null : JSON.parse(raw); const s0 = isObj(doc) && isObj(doc.state) ? doc.state : {};
  const good: Account[] = Array.isArray(s0.accounts) ? s0.accounts.filter((a: any) => isObj(a) && typeof a.id === 'string' && a.id) : [];
  const odd = raw !== null && (!isObj(doc) || !isObj(doc.state) || !Array.isArray(s0.accounts) || good.length !== s0.accounts.length || !(s0.activeId === null || s0.activeId === undefined || typeof s0.activeId === 'string'));
  if (!odd && !keys.length) return raw;
  if (odd && raw !== 'null') await AsyncStorage.setItem('vibeloop-session.broken', raw!).catch(() => {});
  const s: any = { ...s0, accounts: good, activeId: typeof s0.activeId === 'string' ? s0.activeId : null }; let list = good;
  const recs: Rec[] = [];
  for (const k of keys) {
    let r: any = null; try { r = JSON.parse((await AsyncStorage.getItem(k)) ?? 'null'); } catch { /* damaged: says nothing */ }
    if (isObj(r) && typeof r.id === 'string' && (isObj(r.a) ? r.a.id === r.id : 'gone' in r)) recs.push(r);
    if (!open.has(k)) settled.add(k);   // one that is under way is removed when it is over, not by the list that happened to be read meanwhile
  }
  for (const id of [...new Set(recs.map(r => r.id).reverse())].reverse()) await secure.alone(id, async () => {   // whoever comes last is active; only the last record of an account counts
    const of = recs.filter(r => r.id === id), end = of[of.length - 1], t = await secure.token(id);
    if (!end.a && (t === null || print(t) === end.gone)) { await secure.forget(id); list = list.filter(x => x.id !== id); if (s.activeId === id) { s.activeId = null; s.mode = 'none'; } return; }   // finished, whatever was left of it
    const a = [...of].reverse().find(r => r.a)?.a;   // a sign-out of another token than the one here says nothing: what was before it counts
    if (a && t) { list = [...list.filter(x => x.id !== id), a]; if (end.a) { s.activeId = id; s.mode = 'online'; } }
    else if (a && of.some(r => !r.a)) { await secure.forget(id); list = list.filter(x => x.id !== id); if (s.activeId === id) { s.activeId = null; s.mode = 'none'; } }   // signed out, and the new sign-in was cut off before its token
    else if (a) await secure.clear(id);   // cut off before its token: what it had stored goes
  });
  s.accounts = list; mustWrite(); return JSON.stringify({ ...(isObj(doc) ? doc : { version: 0 }), version: isObj(doc) && typeof doc.version === 'number' ? doc.version : 0, state: s });
}
