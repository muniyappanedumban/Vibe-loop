// The phone's own copy of a film while its last changes are not on the server yet. Per account; gone when the account leaves this phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, onForgetAccount, useSession } from './api';
import { filmKey, filmsOf, type Kept } from './filmKeep';
import type { Draft } from './drafts';

const now = () => useSession.getState().activeId;
/** One at a time, in order: a removal can never land before the write it follows. */
let line: Promise<unknown> = Promise.resolve();
const next = (f: () => Promise<unknown>) => (line = line.then(f, f).catch(() => {}));
export const keepFilm = (k: Kept, who = now()) => { const key = filmKey(who, k.id); return next(() => AsyncStorage.setItem(key, JSON.stringify(k))); };
export const dropFilm = (id: string, who = now()) => { const key = filmKey(who, id); return next(() => AsyncStorage.removeItem(key)); };
export async function readFilm(id: string, who = now()): Promise<Kept | null> { await line; try { const v = await AsyncStorage.getItem(filmKey(who, id)); return v ? JSON.parse(v) : null; } catch { return null; } }
export async function keptFilms(who = now()): Promise<Kept[]> {
  await line; try { const ks = filmsOf(who, await AsyncStorage.getAllKeys()); return (await AsyncStorage.multiGet(ks)).flatMap(([, v]) => { try { return v ? [JSON.parse(v)] : []; } catch { return []; } }); } catch { return []; }
}
onForgetAccount(id => { next(async () => AsyncStorage.multiRemove(filmsOf(id, await AsyncStorage.getAllKeys()))); });

/** One film; null when the server has none. A server without the one-film door (405) is asked for the list. */
export const oneFilm = (id: string): Promise<Draft | null> => call<Draft>('GET', `/me/drafts/${encodeURIComponent(id)}`).catch(async e => {
  if (e?.status === 404) return null; if (e?.status !== 405) throw e;
  return (await call<{ items: Draft[] }>('GET', '/me/drafts?kind=studio&limit=200')).items.find(d => d.id === id) ?? null;
});
