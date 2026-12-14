// My Day: the one store for health data (DAILY_LIFE contract 1). It stays on this phone: nothing here calls the server, and nothing is in a log.
// Sealed with a key of its own per account in the phone's keychain. Signing out, or a sign-in that ran out, keeps the sealed data for the
// same account's return: there is no other copy. Only deleteMyDay() (the person's own tap, or a deleted account) clears it.
// A web browser has no keychain, so there the data lasts only until the page closes (MY_DAY_KEPT is false: say so on the screen).
import { useEffect, useState } from 'react';
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import naclUtil from 'tweetnacl-util';
import { newKey, openWith, sealWith } from '../chat/cacheSealCore';
import { useSession } from './api';
import { dayOf, isDay, leavers, parseDay, putEntry, rootOf, type MyDayEntry, type MyDayKind, type MyDayList } from './myDayStoreCore';
export { dayOf, daysUpTo, type MyDayEntry, type MyDayKind, type MyDayList } from './myDayStoreCore';

const web = Platform.OS === 'web';
export const MY_DAY_KEPT = !web;
const memory = new Map<string, string>();
const disk = {
  get: async (k: string) => web ? memory.get(k) ?? null : AsyncStorage.getItem(k),
  set: async (k: string, v: string) => { web ? memory.set(k, v) : await AsyncStorage.setItem(k, v); },
  keys: async () => web ? [...memory.keys()] : [...await AsyncStorage.getAllKeys()],
  drop: async (ks: string[]) => { web ? ks.forEach(k => memory.delete(k)) : await AsyncStorage.multiRemove(ks); },
};
// After the first unlock: steps and reminders may be written while the screen is locked.
const opts = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY };
const keyName = (uid: string) => `vl-myday-key-${uid}`;
const me = () => { const id = useSession.getState().activeId; if (!id) throw new Error('not signed in'); return id; };

async function key(uid: string, make: boolean): Promise<Uint8Array | null> {
  const k = await SecureStore.getItemAsync(keyName(uid), opts);      // a locked keychain throws: the save fails, the stored day is not replaced
  if (k) return naclUtil.decodeBase64(k);
  if (!make) return null;
  const fresh = newKey(); await SecureStore.setItemAsync(keyName(uid), naclUtil.encodeBase64(fresh), opts); return fresh;
}
async function load(uid: string, name: string): Promise<string | null> {
  const raw = await disk.get(rootOf(uid) + name); if (raw === null || web) return raw;
  return openWith(await key(uid, false), raw);
}
async function store(uid: string, name: string, text: string) {
  await disk.set(rootOf(uid) + name, web ? text : sealWith((await key(uid, true))!, text));
  heard.forEach(f => f(uid, name));
}
// One change after another, so two quick taps never lose one.
let line: Promise<unknown> = Promise.resolve();
function next<T>(job: () => Promise<T>): Promise<T> { const p = line.then(job, job); line = p.catch(() => {}); return p; }
const heard = new Set<(uid: string, name: string | null) => void>();
/** Told after every save, with the account and what was saved ('d:<day>', 'l:<list>'); null = everything was deleted. */
export const onMyDay = (f: (uid: string, name: string | null) => void): (() => void) => { heard.add(f); return () => { heard.delete(f); }; };

/** Everything noted on a day, in time order; or one kind of it. */
export async function readMyDay<T = any>(day: string = dayOf(), kind?: MyDayKind): Promise<MyDayEntry<T>[]> {
  const l = parseDay(await load(me(), 'd:' + day)); return kind ? l.filter(e => e.kind === kind) : l;
}
/** Save one entry. Give the same `id` to change it (water and steps: one entry a day, id = the kind). Throws when the phone couldn't save. */
export function saveMyDay<T>(kind: MyDayKind, value: T, o: { id?: string; at?: number; day?: string } = {}): Promise<MyDayEntry<T>> {
  const uid = me(), at = o.at ?? Date.now(), day = o.day ?? dayOf(at); if (!isDay(day)) throw new Error('bad day');
  const e: MyDayEntry<T> = { id: o.id ?? `${at.toString(36)}-${Math.random().toString(36).slice(2, 8)}`, kind, at, value };
  return next(async () => { await store(uid, 'd:' + day, JSON.stringify(putEntry(parseDay(await load(uid, 'd:' + day)), e))); return e; });
}
/** For a number that grows (water, steps): the change is worked out from what is stored at that moment, so quick taps all count. */
export function changeMyDay<T>(kind: MyDayKind, id: string, change: (old: T | undefined) => T, day: string = dayOf()): Promise<T> {
  const uid = me(); if (!isDay(day)) throw new Error('bad day');
  return next(async () => {
    const l = parseDay(await load(uid, 'd:' + day)), old = l.find(e => e.id === id), value = change(old?.value);
    await store(uid, 'd:' + day, JSON.stringify(putEntry(l, { id, kind, at: old?.at ?? Date.now(), value }))); return value;
  });
}
export function removeMyDay(id: string, day: string = dayOf()): Promise<void> {
  const uid = me(); return next(async () => store(uid, 'd:' + day, JSON.stringify(parseDay(await load(uid, 'd:' + day)).filter(e => e.id !== id))));
}
/** Lists that belong to no single day: reminders, medicines, favourites, shopping, own habits and activities, goals, choices. */
export async function readMyDayList<T>(name: MyDayList, none: T): Promise<T> {
  const t = await load(me(), 'l:' + name); try { return t === null ? none : JSON.parse(t); } catch { return none; }
}
export function saveMyDayList<T>(name: MyDayList, value: T): Promise<void> { const uid = me(); return next(() => store(uid, 'l:' + name, JSON.stringify(value))); }

/** "Delete my health data": every day, every list and the key, for this account on this phone. */
export function deleteMyDay(uid: string = me()): Promise<void> {
  return next(async () => {
    await disk.drop((await disk.keys()).filter(k => k.startsWith(rootOf(uid))));
    if (!web) await SecureStore.deleteItemAsync(keyName(uid), opts);
    heard.forEach(f => f(uid, null));
  });
}

// An account that will be erased on a date keeps its notes until then (the person may come back); after it they go from this phone too.
const LEAVING = 'vl-myday-leaving';
export async function myDayLeaves(uid: string, at: number | null): Promise<void> {
  if (web) return;
  const m = JSON.parse(await AsyncStorage.getItem(LEAVING) ?? '{}') as Record<string, number>;
  if (at === null) delete m[uid]; else m[uid] = at;
  await AsyncStorage.setItem(LEAVING, JSON.stringify(m));
}
/** At start: an account signed in here again stayed after all; one whose date is over loses its notes. */
export async function sweepMyDay(now = Date.now()): Promise<void> {
  if (web) return;
  if (!useSession.persist.hasHydrated()) return;      // who is signed in isn't known yet
  const m = JSON.parse(await AsyncStorage.getItem(LEAVING) ?? '{}') as Record<string, number>, l = leavers(m, useSession.getState().accounts.map(a => a.id), now);
  for (const uid of l.gone) await deleteMyDay(uid);
  for (const uid of [...l.back, ...l.gone]) await myDayLeaves(uid, null);
}

function useStored<T>(name: string, read: () => Promise<T>, none: T): { value: T; ready: boolean; failed: boolean } {
  const uid = useSession(s => s.activeId);
  const [s, set] = useState({ value: none, ready: false, failed: false });
  useEffect(() => {
    let on = true; set({ value: none, ready: false, failed: false });
    const go = () => { if (uid) read().then(value => on && set({ value, ready: true, failed: false }), () => on && set(x => ({ ...x, ready: true, failed: true }))); };
    const f = (u: string, n: string | null) => { if (u === uid && (n === null || n === name)) go(); };
    go(); heard.add(f); return () => { on = false; heard.delete(f); };
  }, [uid, name]);      // eslint-disable-line react-hooks/exhaustive-deps
  return s;
}
/** A day on the screen; it follows every save by itself. */
export const useMyDay = (day: string = dayOf()) => useStored<MyDayEntry[]>('d:' + day, () => readMyDay(day), []);
export const useMyDayList = <T,>(name: MyDayList, none: T) => useStored<T>('l:' + name, () => readMyDayList(name, none), none);
