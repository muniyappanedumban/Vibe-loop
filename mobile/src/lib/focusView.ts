// V2 F013 Focus Viewing (vlq #349): the viewer's own toggle hides the optional panels the admin lists in
// /discovery/options.focus. When features.focusViewing is OFF, `panels` is null and nothing is hidden.
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online } from './api';
const KEY = 'vibeloop.focusView';
type S = { on: boolean; panels: string[] | null; load: () => void; toggle: () => void };
export const useFocusView = create<S>((set, get) => ({
  on: false, panels: null,
  load: () => { AsyncStorage.getItem(KEY).then(v => set({ on: v === '1' })).catch(() => {}); if (online()) call<any>('GET', '/discovery/options').then(o => set({ panels: o?.focus ?? null })).catch(() => {}); },
  toggle: () => { const on = !get().on; set({ on }); AsyncStorage.setItem(KEY, on ? '1' : '0').catch(() => {}); },
}));
/** true when this panel should be hidden right now */
export const useFocusHide = (panel: string) => useFocusView(s => s.on && !!s.panels?.includes(panel));
