/** The person's plain mode and vibration choices, kept on this phone like text size. Rules: comfortRule.ts. */
import { Platform, Vibration } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { useConfig } from './config';
import { buzzMs, cleanComfort, Comfort, NO_COMFORT, plainOn, stillOn } from './comfortRule';

export const useComfort = create<Comfort & { set: (v: Partial<Comfort>) => void }>()(persist(set => ({ ...NO_COMFORT, set: v => set(v) }),
  { name: 'vl.comfort', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ plain: s.plain, buzz: s.buzz, still: s.still === true }) as any, merge: (saved, now) => ({ ...now, ...cleanComfort(saved) }) }));
const features = () => useConfig.getState().cfg?.features;
export const isPlain = () => plainOn(features(), useComfort.getState().plain);
/** The person's Less motion (features.lessMotion); lib/motion adds it to the phone's own setting. */
export const isStill = () => stillOn(features(), useComfort.getState().still);
export function usePlain() { const mine = useComfort(s => s.plain); return useConfig(s => plainOn(s.cfg.features, mine)); }
/** A short vibration for a tap; nothing unless the admin and the person both turned it on. */
export function buzz() { const ms = buzzMs(features(), Platform.OS, useComfort.getState().buzz); if (ms) try { Vibration.vibrate(ms); } catch { /* it runs before every tap's own action: a phone that refuses must not stop the button */ } }
/** Tells the listener whenever the answer of isPlain() may have changed. */
export function onPlainChange(fn: () => void) { useComfort.subscribe(fn); useConfig.subscribe(fn); }
