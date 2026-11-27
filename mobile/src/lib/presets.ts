// My presets (INDIA-009): save the current filter + light as a named preset, kept on this device.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';

export type Preset = { id: string; name: string; filter: string; light: number };
export const MAX_PRESETS = 12;
type S = { presets: Preset[]; add: (p: Omit<Preset, 'id'>) => void; remove: (id: string) => void };
export const usePresets = create<S>()(persist(set => ({
  presets: [],
  add: p => set(s => ({ presets: [{ ...p, id: `pr_${Date.now().toString(36)}` }, ...s.presets].slice(0, MAX_PRESETS) })),
  remove: id => set(s => ({ presets: s.presets.filter(x => x.id !== id) })),
}), { name: 'vibeloop-presets', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ presets: s.presets }) as any }));

/** Admin-managed presets (contract pending with vibeloop3): read from /app-config `mediaPresets` when the server sends it,
 *  otherwise empty. Shape tolerated: [{ id, name, filter, light? }]; unknown filters are dropped by the editor's allow-list. */
import { useConfig } from './config';
export const useAdminPresets = (): Preset[] => useConfig(s => {
  const raw = (s.cfg as any).mediaPresets; if (!Array.isArray(raw)) return EMPTY;
  return raw.filter((p: any) => p && typeof p.filter === 'string' && typeof p.name === 'string').slice(0, 24).map((p: any) => ({ id: `adm_${p.id ?? p.name}`, name: String(p.name).slice(0, 24), filter: p.filter, light: Math.max(-0.5, Math.min(0.5, Number(p.light) || 0)) }));
});
const EMPTY: Preset[] = [];
