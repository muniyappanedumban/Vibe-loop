// My stickers: one list per account, on this phone; it goes when the account is signed out of this phone (as lib/themeFavs).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from './api';
import { addMine, cleanMine, customToken, Sticker } from './stickerRules';

const NONE: Sticker[] = [];
type S = { by: Record<string, Sticker[]>; add: (s: Sticker) => void; remove: (s: Sticker) => void };
export const useStickers = create<S>()(persist((set, get) => {
  const edit = (f: (l: Sticker[]) => Sticker[]) => { const id = useSession.getState().activeId; if (id) set({ by: { ...get().by, [id]: f(get().by[id] ?? []) } }); };
  return { by: {}, add: s => edit(l => addMine(l, s)), remove: s => edit(l => l.filter(x => customToken(x) !== customToken(s))) };
}, { name: 'vl.stickers', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any,
  merge: (saved: any, now) => ({ ...now, by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([id, l]) => [id, cleanMine(l)])) }) }));
export function useMyStickers(): Sticker[] { const id = useSession(s => s.activeId); return useStickers(s => (id ? s.by[id] : undefined)) ?? NONE; }
/** Not before both stores were read from the phone: until then "no accounts" means "not known". */
function prune() {
  if (!useSession.persist.hasHydrated() || !useStickers.persist.hasHydrated()) return;
  const by = useStickers.getState().by, ids = useSession.getState().accounts.map(a => a.id), kept = Object.fromEntries(Object.entries(by).filter(([k]) => ids.includes(k)));
  if (Object.keys(kept).length !== Object.keys(by).length) useStickers.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); });
useSession.persist.onFinishHydration(prune); useStickers.persist.onFinishHydration(prune);
