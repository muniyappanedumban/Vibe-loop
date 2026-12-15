/** The person's catch-up choices, per account, on this phone only; they go when the account signs out of this phone. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { useSession } from '../lib/api';
import { Catch, cleanCatch, cleanMine, Mine, NO_CATCH, NONE } from './catchUpRules';

export const useCatchUp = create<{ by: Record<string, Mine>; set: (v: Partial<Mine>) => void; catchBy: Record<string, Catch>; setCatch: (v: Partial<Catch>) => void; used: (day: string) => void; never: (convId: string) => void; keepOne: (id: string, unread: number) => void }>()(persist(
  (set, get) => ({ by: {}, set: v => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: cleanMine({ ...(by[id] ?? NONE), ...v }) } }); },
    catchBy: {}, setCatch: v => { const id = useSession.getState().activeId; if (!id) return; const by = get().catchBy; set({ catchBy: { ...by, [id]: cleanCatch({ ...(by[id] ?? NO_CATCH), ...v }) } }); },
    used: day => { const id = useSession.getState().activeId, c = (id && get().catchBy[id]) || NO_CATCH; get().setCatch({ day, n: c.day === day ? c.n + 1 : 1 }); },
    never: convId => { const id = useSession.getState().activeId, c = (id && get().catchBy[id]) || NO_CATCH; get().setCatch({ never: c.never.includes(convId) ? c.never.filter(x => x !== convId) : [...c.never, convId] }); },
    keepOne: (convId, unread) => { const id = useSession.getState().activeId, c = (id && get().catchBy[id]) || NO_CATCH; if (c.keep) get().setCatch({ kept: [...c.kept, { id: convId, at: Date.now(), unread }] }); } }),
  { name: 'vl.hushCatchUp', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by, catchBy: s.catchBy }) as any, merge: (saved: any, now) => ({ ...now, catchBy: Object.fromEntries(Object.entries(saved?.catchBy ?? {}).map(([k, v]) => [k, cleanCatch(v)])), by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([k, v]) => [k, cleanMine(v)])) }) }));
export function useCatch(): Catch { const id = useSession(s => s.activeId); return useCatchUp(s => (id ? s.catchBy[id] : undefined)) ?? NO_CATCH; }
export function useMine(): Mine { const id = useSession(s => s.activeId); return useCatchUp(s => (id ? s.by[id] : undefined)) ?? NONE; }
// Not before both were read from the phone: until then "no accounts" means "not known" (as in lib/motionPick).
function prune() {
  if (!useSession.persist.hasHydrated() || !useCatchUp.persist.hasHydrated()) return;
  const ids = new Set(useSession.getState().accounts.map(a => a.id)); const by = useCatchUp.getState().by; const kept = Object.fromEntries(Object.entries(by).filter(([k]) => ids.has(k)));
  if (Object.keys(kept).length !== Object.keys(by).length) useCatchUp.setState({ by: kept });
  const cb = useCatchUp.getState().catchBy; if (Object.keys(cb).some(k => !ids.has(k))) useCatchUp.setState({ catchBy: Object.fromEntries(Object.entries(cb).filter(([k]) => ids.has(k))) });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); }); useSession.persist.onFinishHydration(prune); useCatchUp.persist.onFinishHydration(prune);
