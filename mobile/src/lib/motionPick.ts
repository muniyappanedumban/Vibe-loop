// The person's own motion choice, one per account, kept on this phone. Used only while admin lets people choose (motionRules.pickShown);
// kept, not applied, while admin doesn't. It goes when the account is signed out of this phone.
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from './api';
import { cleanAll, MotionMod, MotionPick, MotionPicks, NO_PICKS, onlyOf } from './motionRules';

export const useMotionPick = create<{ by: Record<string, MotionPicks>; set: (m: MotionMod, v: MotionPick) => void }>()(persist(
  (set, get) => ({ by: {}, set: (m, v) => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: { ...(by[id] ?? NO_PICKS), [m]: v } } }); } }),
  { name: 'vl.motionPick', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any, merge: (saved: any, now) => ({ ...now, by: cleanAll(saved?.by) }) }));

export function useMyPicks(): MotionPicks {
  const id = useSession(s => s.activeId); return useMotionPick(s => (id ? s.by[id] : undefined)) ?? NO_PICKS;
}
export const myPicks = (): MotionPicks => { const id = useSession.getState().activeId; return (id ? useMotionPick.getState().by[id] : undefined) ?? NO_PICKS; };
/** Signed-out accounts leave. Not before both stores were read from the phone: until then "no accounts" means "not known". */
function prune() {
  if (!useSession.persist.hasHydrated() || !useMotionPick.persist.hasHydrated()) return;
  const by = useMotionPick.getState().by; const kept = onlyOf(by, useSession.getState().accounts.map(a => a.id));
  if (Object.keys(kept).length !== Object.keys(by).length) useMotionPick.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); });
useSession.persist.onFinishHydration(prune); useMotionPick.persist.onFinishHydration(prune);
