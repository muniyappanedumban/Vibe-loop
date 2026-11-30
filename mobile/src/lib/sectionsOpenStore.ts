import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { OpenMap, setOpen, forgetAccount } from './sectionsOpen';
import { useSession } from './api';
type S = { m: OpenMap; set: (screen: string, section: string, open: boolean) => void; reveal: (screen: string, section: string) => void; forget: (account: string) => void };
export const useSectionsOpen = create<S>()(persist((set) => ({
  m: {},
  set: (screen, section, open) => set(s => ({ m: setOpen(s.m, useSession.getState().activeId, screen, section, open) })),
  /** Settings search: open the section a result lives in before navigating there. */
  reveal: (screen, section) => set(s => ({ m: setOpen(s.m, useSession.getState().activeId, screen, section, true) })),
  forget: (account) => set(s => ({ m: forgetAccount(s.m, account) })),
}), { name: 'vibeloop-sections-open', storage: createJSONStorage(() => AsyncStorage) }));
