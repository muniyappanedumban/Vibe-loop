// The person's own sound and picture choices, kept on this phone (headphones and speakers differ from phone to phone).
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useConfig } from './config';
import { cleanPrefs, PREFS, type SoundCfg, type SoundPrefs } from './clearSound';

const KEY = 'vl.sound';
export const useSoundPrefs = create<{ p: SoundPrefs }>()(() => ({ p: PREFS }));
let touched = false;   // a choice made before the saved one was read wins
AsyncStorage.getItem(KEY).then(v => { if (v && !touched) useSoundPrefs.setState({ p: cleanPrefs(JSON.parse(v)) }); }).catch(() => {});
export const setSound = (p: SoundPrefs) => { touched = true; const c = cleanPrefs(p); useSoundPrefs.setState({ p: c }); AsyncStorage.setItem(KEY, JSON.stringify(c)).catch(() => {}); };
export const soundCfg = (): SoundCfg | null => (useConfig.getState().cfg as any).sound ?? null;
export const useSound = (): [SoundCfg | null, SoundPrefs] => [useConfig(s => (s.cfg as any).sound ?? null) as SoundCfg | null, useSoundPrefs(s => s.p)];
