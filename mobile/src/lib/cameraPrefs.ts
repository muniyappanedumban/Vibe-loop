// Camera settings kept on this phone only (round D): open on the front camera, tools on the left or right.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
type S = { front: boolean; toolsLeft: boolean; set: (p: Partial<{ front: boolean; toolsLeft: boolean }>) => void };
export const useCameraPrefs = create<S>()(persist(set => ({ front: false, toolsLeft: true, set: p => set(p) }), { name: 'vl-camera-prefs', storage: createJSONStorage(() => AsyncStorage) }));
