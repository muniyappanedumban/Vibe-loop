// Emoji keyboard recent and favourites: one list per account, on this phone; it goes when the account is signed out (as lib/mojiFavs).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from './api';
import { useConfig } from './config';
import { cleanKeys, MAX_KEY_FAVS, MAX_RECENT, shownPacks, toggleKey, useKey } from './mojiKeyRules';

type Lists = { recent: string[]; favs: string[] };
const EMPTY: Lists = { recent: [], favs: [] };
export const useMojiKeys = create<{ by: Record<string, Lists>; used: (k: string) => void; toggle: (k: string) => void }>()(persist(
  (set, get) => {
    const change = (f: (l: Lists) => Lists) => { const id = useSession.getState().activeId; if (!id) return; const by = get().by; set({ by: { ...by, [id]: f(by[id] ?? EMPTY) } }); };
    return { by: {}, used: k => change(l => ({ ...l, recent: useKey(l.recent, k) })), toggle: k => change(l => ({ ...l, favs: toggleKey(l.favs, k) })) };
  },
  { name: 'vl.mojiKeys', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ by: s.by }) as any,
    merge: (saved: any, now) => ({ ...now, by: Object.fromEntries(Object.entries(saved?.by ?? {}).map(([id, l]: [string, any]) => [id, { recent: cleanKeys(l?.recent, MAX_RECENT), favs: cleanKeys(l?.favs, MAX_KEY_FAVS) }])) }) }));
export function useMyMojiKeys(): Lists { const id = useSession(s => s.activeId); return useMojiKeys(s => (id ? s.by[id] : undefined)) ?? EMPTY; }
function prune() {
  if (!useSession.persist.hasHydrated() || !useMojiKeys.persist.hasHydrated()) return;
  const by = useMojiKeys.getState().by, ids = new Set(useSession.getState().accounts.map(a => a.id)), kept = Object.fromEntries(Object.entries(by).filter(([id]) => ids.has(id)));
  if (Object.keys(kept).length !== Object.keys(by).length) useMojiKeys.setState({ by: kept });
}
useSession.subscribe((s, o) => { if (s.accounts !== o.accounts) prune(); });
useSession.persist.onFinishHydration(prune); useMojiKeys.persist.onFinishHydration(prune);

/** features.emojiKeyboard: missing (older server) = off. */
export const useEmojiKeyboardOn = () => useConfig(s => (s.cfg as any)?.features?.emojiKeyboard === true);
/** Words staff added to the suggestions (admin, Emoji keyboard). */
export const useMojiWords = (): unknown => useConfig(s => (s.cfg as any)?.emojiKeyboard?.words);
export const useMojiPacks = () => shownPacks(useConfig(s => (s.cfg as any)?.emojiKeyboard?.packs));
