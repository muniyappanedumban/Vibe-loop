import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { OpenMap, setOpen, forgetAccount, setMany } from './sectionsOpen';
import { useSession, onForgetAccount } from './api';
type S = { m: OpenMap; seen: Record<string, string[]>; see: (screen: string, id: string, on: boolean) => void; setAll: (screen: string, open: boolean) => void; set: (screen: string, section: string, open: boolean) => void; reveal: (screen: string, section: string) => void; forget: (account: string) => void };
export const useSectionsOpen = create<S>()(persist((set) => ({
  m: {}, seen: {},
  /** Which sections are on screen now (not persisted): Expand all / Collapse all acts on these. */
  see: (screen, id, on) => set(s => { const cur = s.seen[screen] ?? []; const next = on ? (cur.includes(id) ? cur : [...cur, id]) : cur.filter(x => x !== id); return next === cur ? s : { seen: { ...s.seen, [screen]: next } }; }),
  setAll: (screen, open) => set(s => ({ m: setMany(s.m, useSession.getState().activeId, screen, s.seen[screen] ?? [], open) })),
  set: (screen, section, open) => set(s => ({ m: setOpen(s.m, useSession.getState().activeId, screen, section, open) })),
  /** Settings search: open the section a result lives in before navigating there. */
  reveal: (screen, section) => set(s => ({ m: setOpen(s.m, useSession.getState().activeId, screen, section, true) })),
  forget: (account) => set(s => ({ m: forgetAccount(s.m, account) })),
}), { name: 'vibeloop-sections-open', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ m: s.m }) as any }));

// An account leaving this device (sign-out, everywhere, remove, expired) takes its remembered sections with it.
onForgetAccount(id => useSectionsOpen.getState().forget(id));
