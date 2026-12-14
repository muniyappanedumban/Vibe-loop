// The chosen typing-area colour, on this phone. Switch: features.typingThemes (off by default).
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useConfig } from './config';
import { typingOf, type TypingKey } from './typingThemeRules';
import { repaired } from './prefsRepair';
export const useTypingPick = create<{ key: TypingKey | null; set: (k: TypingKey | null) => void }>()(persist(set => ({ key: null, set: key => set({ key }) }), { name: 'vl.typingTheme', storage: createJSONStorage(() => AsyncStorage), ...repaired<any>({ key: v => v === null || typingOf(v) !== null }) }));
export const useTypingOn = () => useConfig(s => (s.cfg as any)?.features?.typingThemes === true);
export function useTypingLook() { const on = useTypingOn(), k = useTypingPick(s => s.key); return on ? typingOf(k) : null; }
