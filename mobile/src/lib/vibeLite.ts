// Vibe Lite (EM-14-016, EM-18-013/016): one data-saver switch that flips the REAL settings that use data —
// upload quality → 720p, Hush media auto-download on mobile data → off, video autoplay → never (where the server
// supports media prefs). Turning it off puts back exactly what you had. Kept on this device.
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online, useSession } from './api';
import { onLeave } from './accountScope';
import { useConfig } from './config';
import { litePlan } from './litePlan';
import { useUploadQuality, UploadQuality } from './uploadQuality';

// Per account (restack, vibeloop4): one account's saved settings are never put back into another's.
const KEY0 = 'vl.vibeLite';
const keyFor = () => `${KEY0}.${useSession.getState().activeId ?? 'none'}`;
export const vibeLiteOn = (features: Record<string, unknown>) => features.vibeLite === true;   // OFF by default
type Saved = { quality: UploadQuality; cellular: boolean | null; autoplay: string | null };
type S = { on: boolean; busy: boolean; set: (on: boolean) => Promise<string | null> };

export const useVibeLite = create<S>((set, get) => ({
  on: false, busy: false,
  set: async on => {
    if (on === get().on) return null; set({ busy: true });
    try {
      if (on) {
        if (!online()) return 'Connect once to turn on Vibe Lite';
        const hush = await call<any>('GET', '/me/hush-settings').catch(() => null);
        const mp = await call<any>('GET', '/me/media-prefs').catch(() => null);  // older servers: no media prefs
        const prev = JSON.parse((await AsyncStorage.getItem(keyFor())) || 'null');
        if (litePlan(prev, true) === 'keep') { set({ on: true }); return null; }   // originals are already kept: never overwrite them with reduced values
        const saved: Saved = { quality: useUploadQuality.getState().q, cellular: hush?.settings?.autoDownload?.cellular ?? null, autoplay: mp?.autoplay ?? null };
        useUploadQuality.getState().set('720p');
        if (hush) await call('PATCH', '/me/hush-settings', { autoDownload: { cellular: false } }).catch(() => {});
        if (mp) await call('PUT', '/me/media-prefs', { autoplay: 'never' }).catch(() => {});
        await AsyncStorage.setItem(keyFor(), JSON.stringify({ on: true, saved }));
      } else {
        const raw = JSON.parse((await AsyncStorage.getItem(keyFor())) || 'null'); const s: Saved | undefined = raw?.saved;
        if (s) {
          useUploadQuality.getState().set(s.quality);
          if (s.cellular !== null) await call('PATCH', '/me/hush-settings', { autoDownload: { cellular: s.cellular } }).catch(() => {});
          if (s.autoplay) await call('PUT', '/me/media-prefs', { autoplay: s.autoplay }).catch(() => {});
        }
        await AsyncStorage.removeItem(keyFor());
      }
      set({ on }); return null;
    } finally { set({ busy: false }); }
  },
}));
/** Admin switched Vibe Lite off while this account had it on: put the person's own settings back. */
export const restoreIfOff = async (allowed: boolean) => { if (!allowed && useVibeLite.getState().on) await useVibeLite.getState().set(false); };
export const loadVibeLite = () => AsyncStorage.getItem(keyFor()).then(v => { let on = false; try { on = !!JSON.parse(v || 'null')?.on; } catch { /* ignore */ } useVibeLite.setState({ on }); }).catch(() => {});
onLeave(() => useVibeLite.setState({ on: false }));   // the next account reads its own
// loaded per account: when the saved session is read, and again after every switch
useSession.persist?.onFinishHydration?.(() => { loadVibeLite(); });
useSession.subscribe((st, prev) => { if (st.activeId !== prev.activeId) loadVibeLite(); });
// VibeLoop turns Lite off while it is on → the person's own settings come back at once, not only when Extras is opened
useConfig.subscribe(c => { if (!(c as any).cfg?.features || (c as any).cfg.features.vibeLite === true) return; if (useVibeLite.getState().on) useVibeLite.getState().set(false); });
