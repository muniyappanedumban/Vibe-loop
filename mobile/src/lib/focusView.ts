// Focus Viewing (features.focusViewing, OFF): the viewer's own toggle hides the optional panels staff list in /discovery/options.focus.
import { useEffect } from 'react';
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online } from './api';
import { onLeave, same, scope } from './accountScope';
import { useConfig } from './config';
import { focusHides } from './focusRules';
const KEY = 'vibeloop.focusView'; let asked = false, read = false;
type S = { on: boolean; panels: string[] | null; load: () => void; toggle: () => void };
export const useFocusView = create<S>((set, get) => ({
  on: false, panels: null,
  load: () => {
    if (!read) { read = true; AsyncStorage.getItem(KEY).then(v => { if (v === '1') set({ on: true }); }).catch(() => {}); }
    if (asked || !online()) return; asked = true; const who = scope();
    call<any>('GET', '/discovery/options').then(o => { if (same(who)) set({ panels: Array.isArray(o?.focus) ? o.focus : null }); }).catch(() => { if (same(who)) setTimeout(() => { asked = false; }, 30_000); });
  },
  toggle: () => { const on = !get().on; set({ on }); AsyncStorage.setItem(KEY, on ? '1' : '0').catch(() => {}); },
}));
onLeave(() => { asked = false; useFocusView.setState({ panels: null }); });
/** Asks the server once, and only while the admin switch is on. */
export function useFocus() {
  const features = useConfig(x => x.cfg.features) as any; const v = useFocusView(); const ok = features?.focusViewing === true && features?.discovery !== false;      // its page belongs to "discovery": with that area off the server refuses
  useEffect(() => { if (ok) useFocusView.getState().load(); }, [ok]);
  return { offered: ok && !!v.panels?.length, on: v.on, toggle: v.toggle, hides: (panel: string) => focusHides(features, v.on, v.panels, panel) };
}
