// 26 Dec (owner OK six gaps): "Recently opened" at the top of Search. The last places a person opened (a chat, a Loop,
// a shop, a setting), kept on this phone only, per account, with Clear. Admin switch recentOpened (OFF) shows it.
import AsyncStorage from '@react-native-async-storage/async-storage';

export type Opened = { name: string; params?: Record<string, any>; title: string; at: number };
const MAX = 8;
// Tabs, sign-in and passing screens are not "places".
const SKIP = new Set(['Main', 'Home', 'Feed', 'Search', 'Discover', 'Onboarding', 'SignIn', 'Splash', 'Videos', 'Make', 'Me', 'Inbox', 'Chats', 'Camera', 'MakeCamera', 'Lock']);

/** "MoneyBook" -> "Money book" */
export const nice = (name: string) => name.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/\s+/g, ' ').trim().replace(/^(.)(.*)$/, (_, a, b) => a + b.toLowerCase());

export function titleFor(name: string, params?: Record<string, any>): string {
  const p = params ?? {};
  const t = [p.title, p.name, p.handle && '@' + String(p.handle).replace(/^@/, '')].find(x => typeof x === 'string' && x.trim());
  return t ? String(t).trim().slice(0, 60) : nice(name);
}

/** Pure: put the newest first, one row per place (same screen and id), at most MAX. */
export function pushOpened(list: Opened[], name: string, params: Record<string, any> | undefined, at: number): Opened[] {
  if (!name || SKIP.has(name)) return list;
  // A screen opened with an object (a whole post, a callback) can't be opened again from a saved row: leave it out.
  if (params && Object.values(params).some(v => v !== null && v !== undefined && typeof v === 'object' || typeof v === 'function')) return list;
  const id = params?.id ?? params?.convId ?? params?.loopId ?? params?.uid ?? '';
  const small = params ? Object.fromEntries(Object.entries(params).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v)).slice(0, 6)) : undefined;
  const row: Opened = { name, params: small, title: titleFor(name, params), at };
  return [row, ...list.filter(r => !(r.name === name && String(r.params?.id ?? r.params?.convId ?? r.params?.loopId ?? r.params?.uid ?? '') === String(id)))].slice(0, MAX);
}

let rows: Opened[] = []; let acct = ''; const subs = new Set<() => void>();
const key = (a: string) => 'vl.recentOpened.' + (a || 'none');
const tell = () => subs.forEach(f => f());
export const getOpened = () => rows;
export const onOpened = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export async function loadOpened(account: string) {
  acct = account; try { const s = await AsyncStorage.getItem(key(account)); rows = s ? JSON.parse(s) : []; } catch { rows = []; } tell();
}
export function noteOpened(name: string | undefined, params?: Record<string, any>) {
  if (!name) return; const next = pushOpened(rows, name, params, Date.now()); if (next === rows) return;
  rows = next; tell(); AsyncStorage.setItem(key(acct), JSON.stringify(rows)).catch(() => {});
}
export function clearOpened() { rows = []; tell(); AsyncStorage.removeItem(key(acct)).catch(() => {}); }
