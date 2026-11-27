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

/** Admin-managed presets (vibeloop3 #140): GET /app-config → media.presets, already filtered server-side (enabled, zone,
 *  teen) and sorted. We render kind "filter" only, use `lens` + params.light, and show the name in the app language. */
import { useConfig } from './config';
const EMPTY: Preset[] = [];
export const useAdminPresets = (): Preset[] => {
  const raw = useConfig(s => (s.cfg as any).media?.presets); const lang = useConfig(s => s.cfg.resolvedFor.lang);
  if (!Array.isArray(raw)) return EMPTY;
  return raw.filter((p: any) => p && (p.kind ?? 'filter') === 'filter' && typeof p.lens === 'string' && p.enabled !== false).slice(0, 60)
    .map((p: any) => ({ id: `adm_${p.id}`, name: String(p.i18n?.[lang] || p.name || p.id).slice(0, 24), filter: p.lens, light: Math.max(-0.5, Math.min(0.5, Number(p.params?.light) || 0)) }));
};
