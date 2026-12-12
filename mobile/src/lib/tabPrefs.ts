// The person's tab order on this phone (lib/tabOrder rules). OFF unless features.tabEditor === true.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { repaired, isStrList } from './prefsRepair';
import type { TabPrefs } from './tabOrder';
export const useTabPrefs = create<TabPrefs & { set: (p: TabPrefs) => void; reset: () => void }>()(persist((set) => ({
  order: [], hidden: [], set: p => set({ order: p.order, hidden: p.hidden }), reset: () => set({ order: [], hidden: [] }),
}), { name: 'vibeloop-tab-prefs', storage: createJSONStorage(() => AsyncStorage), ...repaired<any>({ order: isStrList, hidden: isStrList }) }));
