// A few small things an engine remembers on this phone, for each account by itself (the last mix of sounds, one's own door bell, the map one has cleared). Nothing of it goes to our servers.
import { useCallback, useEffect, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from '../lib/api';

export const keptKey = (name: string, account: string | null | undefined) => `vl.eng.${name}.${account ?? 'guest'}`;
export async function readKept(name: string, account: string | null | undefined): Promise<unknown> { try { const raw = await AsyncStorage.getItem(keptKey(name, account)); return raw ? JSON.parse(raw) : null; } catch { return null; } }
export async function writeKept(name: string, account: string | null | undefined, v: unknown): Promise<void> { try { if (v === null) await AsyncStorage.removeItem(keptKey(name, account)); else await AsyncStorage.setItem(keptKey(name, account), JSON.stringify(v)); } catch { /* the phone is full: it is remembered until the app closes */ } }
/** [what is kept, change it, whether it has been read]. `read` makes sure that what comes back from the phone has the right shape. */
export function useKept<X>(name: string, first: X, read: (raw: any) => X): [X, (f: X | ((was: X) => X)) => void, boolean] {
  const me = useSession(s => s.activeId), [v, setV] = useState<X>(first), [ready, setReady] = useState(false), now = useRef(first), owner = useRef(me); 
  useEffect(() => { let live = true; owner.current = me; setReady(false); now.current = first; setV(first); void readKept(name, me).then(raw => { if (!live) return; if (raw !== null) { now.current = read(raw); setV(now.current); } setReady(true); }); return () => { live = false; }; }, [name, me]);
  const put = useCallback((f: X | ((was: X) => X)) => { const next = typeof f === 'function' ? (f as (w: X) => X)(now.current) : f; now.current = next; setV(next); void writeKept(name, owner.current, next); }, [name]);
  return [v, put, ready];
}
