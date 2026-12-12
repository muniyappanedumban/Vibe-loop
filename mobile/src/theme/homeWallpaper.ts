// CAT10K M006 a1 — Glow home background. Same wallpaper values as Hush chats (#423): none | preset:<id> | color:#RRGGBB |
// personal:<photo on this device>. Kept on this device only (a personal photo never leaves the phone).
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { repaired, isStr } from '../lib/prefsRepair';

type S = { value: string; set: (v: string) => void };
export const useHomeWallpaper = create<S>()(persist(set => ({ value: 'none', set: (value: string) => set({ value }) }),
  { name: 'vl.glow.homeWallpaper', storage: createJSONStorage(() => AsyncStorage), ...repaired<S>({ value: v => isStr(v) && /^(none|preset:|color:#[0-9A-Fa-f]{6}$|personal:)/.test(v as string) }) }));
