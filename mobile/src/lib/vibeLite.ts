// Vibe Lite (EM-14-016, EM-18-013/016): one data-saver switch that flips the REAL settings that use data —
// upload quality → 720p, Hush media auto-download on mobile data → off, video autoplay → never (where the server
// supports media prefs). Turning it off puts back exactly what you had. Kept on this device.
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online } from './api';
import { useUploadQuality, UploadQuality } from './uploadQuality';

const KEY = 'vl.vibeLite';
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
        const saved: Saved = { quality: useUploadQuality.getState().q, cellular: hush?.settings?.autoDownload?.cellular ?? null, autoplay: mp?.autoplay ?? null };
        useUploadQuality.getState().set('720p');
        if (hush) await call('PATCH', '/me/hush-settings', { autoDownload: { cellular: false } }).catch(() => {});
        if (mp) await call('PUT', '/me/media-prefs', { autoplay: 'never' }).catch(() => {});
        await AsyncStorage.setItem(KEY, JSON.stringify({ on: true, saved }));
      } else {
        const raw = JSON.parse((await AsyncStorage.getItem(KEY)) || 'null'); const s: Saved | undefined = raw?.saved;
        if (s) {
          useUploadQuality.getState().set(s.quality);
          if (s.cellular !== null) await call('PATCH', '/me/hush-settings', { autoDownload: { cellular: s.cellular } }).catch(() => {});
          if (s.autoplay) await call('PUT', '/me/media-prefs', { autoplay: s.autoplay }).catch(() => {});
        }
        await AsyncStorage.removeItem(KEY);
      }
      set({ on }); return null;
    } finally { set({ busy: false }); }
  },
}));
AsyncStorage.getItem(KEY).then(v => { try { if (JSON.parse(v || 'null')?.on) useVibeLite.setState({ on: true }); } catch { /* ignore */ } }).catch(() => {});
