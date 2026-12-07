// One list per account, on this phone; it goes when the account is signed out of this phone (as lib/motionPick).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from './api';
import { cleanFavs, keepOnly, ThemeFav, toggleFav } from './themeFavRules';

const NONE: ThemeFav[] = [];
export const useThemeFavs = create<{ by: Record<string, ThemeFav[]>; toggle: (f: ThemeFav) => void }>()(persist(
  (set, get) => ({ by: {}, toggle: f => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: toggleFav(by[id] ?? [], f) } }); } }),
  { name: 'vl.themeFavs', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any,
    merge: (saved: any, now) => ({ ...now, by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([id, l]) => [id, cleanFavs(l)])) }) }));
export function useMyThemeFavs(): ThemeFav[] { const id = useSession(s => s.activeId); return useThemeFavs(s => (id ? s.by[id] : undefined)) ?? NONE; }
/** Not before both stores were read from the phone: until then "no accounts" means "not known". */
function prune() {
  if (!useSession.persist.hasHydrated() || !useThemeFavs.persist.hasHydrated()) return;
  const by = useThemeFavs.getState().by, kept = keepOnly(by, useSession.getState().accounts.map(a => a.id));
  if (Object.keys(kept).length !== Object.keys(by).length) useThemeFavs.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); });
useSession.persist.onFinishHydration(prune); useThemeFavs.persist.onFinishHydration(prune);
