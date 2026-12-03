// One list per account, on this phone; it goes when the account is signed out of this phone (as lib/themeFavs).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from './api';
import { keepOnly } from './themeFavRules';
import { cleanFavs, toggleMoji } from './mojiFavRules';

const NONE: number[] = [];
export const useMojiFavs = create<{ by: Record<string, number[]>; toggle: (f: number) => void }>()(persist(
  (set, get) => ({ by: {}, toggle: f => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: toggleMoji(by[id] ?? [], f) } }); } }),
  { name: 'vl.mojiFavs', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any,
    merge: (saved: any, now) => ({ ...now, by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([id, l]) => [id, cleanFavs(l)])) }) }));
export function useMyMojis(): number[] { const id = useSession(s => s.activeId); return useMojiFavs(s => (id ? s.by[id] : undefined)) ?? NONE; }
/** Not before both stores were read from the phone: until then "no accounts" means "not known". */
function prune() {
  if (!useSession.persist.hasHydrated() || !useMojiFavs.persist.hasHydrated()) return;
  const by = useMojiFavs.getState().by, kept = keepOnly(by, useSession.getState().accounts.map(a => a.id));
  if (Object.keys(kept).length !== Object.keys(by).length) useMojiFavs.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); });
useSession.persist.onFinishHydration(prune); useMojiFavs.persist.onFinishHydration(prune);
