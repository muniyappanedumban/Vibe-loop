// Words typed into a long form stay on this phone until they are sent: leaving the page, a call or a closed app loses nothing (owner 26 Dec: smooth for users).
// One copy per account and box, gone when it is sent, after a week, or when the account leaves this phone. Nothing is sent anywhere.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useRef, useState } from 'react';
import { onForgetAccount, useSession } from './api';
import { keepKey, kept } from './keepTextRule';

onForgetAccount(id => { const mine = keepKey(id, ''); AsyncStorage.getAllKeys().then(ks => AsyncStorage.multiRemove(ks.filter(k => k.startsWith(mine)))).catch(() => {}); });

/** For a page that saves itself on leaving: the words stay on this phone until the server has them. Gives back what to call when it has. */
export function holdText(name: string, t: string): () => void {
  const key = keepKey(useSession.getState().activeId, name); const wrote = AsyncStorage.setItem(key, JSON.stringify({ t, at: Date.now() })).catch(() => {});
  return () => { void wrote.then(() => AsyncStorage.removeItem(key)).catch(() => {}); };
}
/** The words that were held for this page, or ''. `drop` when they are saved. */
export async function heldText(name: string): Promise<{ t: string; drop: () => void }> {
  const key = keepKey(useSession.getState().activeId, name); const raw = await AsyncStorage.getItem(key).catch(() => null);
  return { t: kept(raw, Date.now()), drop: () => { AsyncStorage.removeItem(key).catch(() => {}); } };
}

/** useState for a text box, with a copy on the phone. `initial` (words another page brought) wins over the copy. `clear` after it was sent. */
export function useKeptText(name: string, initial = ''): [string, (v: string) => void, () => void] {
  const [v, setV] = useState(initial); const key = useRef(keepKey(useSession.getState().activeId, name)).current;
  const typed = useRef(!!initial); const timer = useRef<ReturnType<typeof setTimeout> | null>(null); const last = useRef(initial);
  const write = () => { timer.current = null; const t = last.current; (t.trim() ? AsyncStorage.setItem(key, JSON.stringify({ t, at: Date.now() })) : AsyncStorage.removeItem(key)).catch(() => {}); };
  useEffect(() => { let on = true; if (!initial) AsyncStorage.getItem(key).then(r => { const t = kept(r, Date.now()); if (on && t && !typed.current) { last.current = t; setV(t); } }).catch(() => {});
    return () => { on = false; if (timer.current) { clearTimeout(timer.current); write(); } }; }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  const set = (t: string) => { typed.current = true; last.current = t; setV(t); if (timer.current) clearTimeout(timer.current); timer.current = setTimeout(write, 500); };
  const clear = () => { typed.current = true; last.current = ''; if (timer.current) { clearTimeout(timer.current); timer.current = null; } setV(''); AsyncStorage.removeItem(key).catch(() => {}); };
  return [v, set, clear];
}
