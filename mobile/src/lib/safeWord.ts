// Safe word (owner 21 Dec Safety ideas; features.safeWord OFF). The word is kept on this phone only, one for each account. When the person sends a message that is exactly their safe word,
// the app asks the server to call their trusted contacts (POST /me/sos). The server never reads chats for it, and nothing in the chat shows that it happened.
// No connection: the alarm waits on this phone and is tried again (after seconds, then minutes; when the network is back; when the app opens) for a day.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState } from 'react-native';
import { create } from 'zustand';
import { call, onForgetAccount, online, useSession } from './api';
import { useConfig } from './config';
import { useOutbox } from './outbox';
import { lateBy, nextTry, shown, tried, written, type Alarm } from './safeAlarm';

const OLD = 'vl.safeWord', KEY = (id: string) => `vl.safeWord.${id}`, WAITS = (id: string) => `vl.safeAlarm.${id}`;
const who = () => useSession.getState().activeId ?? 'signedOut';
onForgetAccount(id => { AsyncStorage.multiRemove([KEY(id), WAITS(id)]).catch(() => {}); });
let kept: { id: string; word: string | null } | null = null;
export const norm = (t: string) => t.trim().toLowerCase().replace(/\s+/g, ' ');
export const LEAST = 3;
export async function getSafeWord(): Promise<string | null> {
  const id = who(); if (kept?.id === id) return kept.word;
  let word = await AsyncStorage.getItem(KEY(id)).catch(() => null);
  if (!word && (word = await AsyncStorage.getItem(OLD).catch(() => null))) { await AsyncStorage.setItem(KEY(id), word).catch(() => {}); await AsyncStorage.removeItem(OLD).catch(() => {}); }      // from before it was one for each account
  kept = { id, word }; return word;
}
/** Fails when the phone can't keep it: the page then says so. */
export async function setSafeWord(w: string) { const id = who(), word = norm(w) || null; if (word) await AsyncStorage.setItem(KEY(id), word); else await AsyncStorage.removeItem(KEY(id)); kept = { id, word }; }
/** pure: is this message the safe word? (a word under 3 letters is never used) */
export const isSafeWord = (text: string, w: string | null | undefined) => !!w && w.length >= LEAST && norm(text) === w;

/** What became of the last alarm of this account, for the page of the safe word. */
export const useAlarm = create<{ of: string | null; a: Alarm | null }>(() => ({ of: null, a: null }));
const read = async (id: string): Promise<Alarm | null> => { try { return shown(JSON.parse((await AsyncStorage.getItem(WAITS(id))) ?? 'null'), Date.now()); } catch { return null; } };
const keep = async (id: string, a: Alarm | null) => { if (id === who()) useAlarm.setState({ of: id, a }); await (a ? AsyncStorage.setItem(WAITS(id), JSON.stringify(a)) : AsyncStorage.removeItem(WAITS(id))).catch(() => {}); };
let going: Promise<void> | null = null, timer: any;
/** What waits goes out. One at a time; an alarm twice is better than never, and the server takes one in ten minutes. */
export function sendAlarm(): Promise<void> { return (going ??= once().finally(() => { going = null; })); }
async function once() {
  const id = who(); let a = await read(id); if (id === who()) useAlarm.setState({ of: id, a }); if (a?.state !== 'wait' || !online()) return;
  clearTimeout(timer); const late = lateBy(a, Date.now()); let status = 200;
  try { await call('POST', '/me/sos', late > 1 ? { late } : {}); } catch (e: any) { status = typeof e?.status === 'number' ? e.status : 0; }
  a = tried(a, status, Date.now()); await keep(id, a);
  const ms = nextTry(a); if (ms != null) timer = setTimeout(sendAlarm, ms);
}
/** Called with every text the person sends. */
export async function checkSafeWord(text: string) {
  if ((useConfig.getState().cfg.features as any)?.safeWord !== true || !isSafeWord(text, await getSafeWord())) return;
  const id = who(); await keep(id, written(await read(id), Date.now())); await sendAlarm();
}
useOutbox.subscribe((s, was) => { if (s.online && !was.online) sendAlarm(); });
AppState.addEventListener('change', s => { if (s === 'active') sendAlarm(); });
