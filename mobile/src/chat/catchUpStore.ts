/** The person's catch-up choices, per account, on this phone only; they go when the account signs out of this phone. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { useSession } from '../lib/api';
import { cleanMine, Mine, NONE } from './catchUpRules';

export const useCatchUp = create<{ by: Record<string, Mine>; set: (v: Partial<Mine>) => void }>()(persist(
  (set, get) => ({ by: {}, set: v => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: cleanMine({ ...(by[id] ?? NONE), ...v }) } }); } }),
  { name: 'vl.hushCatchUp', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any, merge: (saved: any, now) => ({ ...now, by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([k, v]) => [k, cleanMine(v)])) }) }));
export function useMine(): Mine { const id = useSession(s => s.activeId); return useCatchUp(s => (id ? s.by[id] : undefined)) ?? NONE; }
// Not before both were read from the phone: until then "no accounts" means "not known" (as in lib/motionPick).
function prune() {
  if (!useSession.persist.hasHydrated() || !useCatchUp.persist.hasHydrated()) return;
  const ids = new Set(useSession.getState().accounts.map(a => a.id)); const by = useCatchUp.getState().by; const kept = Object.fromEntries(Object.entries(by).filter(([k]) => ids.has(k)));
  if (Object.keys(kept).length !== Object.keys(by).length) useCatchUp.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); }); useSession.persist.onFinishHydration(prune); useCatchUp.persist.onFinishHydration(prune);
