// The person's own choices for the 3D map, and 3D places kept on this phone. On the phone only: the server never gets either.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import type { At } from './cityMap';
import { City3dData, LookPrefs, lookFrom, metres } from './city3d';

const LOOK = 'vl.map3d.look', KEPT = 'vl.map3d.kept'; export const KEEP_MAX = 12, SAME_M = 600;
export type Kept3d = { id: string; name: string; at: At; when: number };
export const loadLook = async (): Promise<LookPrefs> => lookFrom(await AsyncStorage.getItem(LOOK).catch(() => null));
export const saveLook = (p: LookPrefs) => AsyncStorage.setItem(LOOK, JSON.stringify(p)).catch(() => {});
export const canKeep = Platform.OS !== 'web';
const fs = () => require('expo-file-system/legacy') as any; const file = (id: string) => `${fs().documentDirectory}vibemap3d/${id}.json`;
export async function kept3d(): Promise<Kept3d[]> { try { const v = JSON.parse((await AsyncStorage.getItem(KEPT)) ?? '[]'); return Array.isArray(v) ? v.filter(x => typeof x?.id === 'string' && typeof x?.at?.lat === 'number') : []; } catch { return []; } }
/** The kept place that covers a point, nearest first. */
export const covers = (all: Kept3d[], p: At): Kept3d | null => all.map(k => ({ k, d: Math.hypot(...metres(k.at, p)) })).filter(x => x.d < SAME_M).sort((a, b) => a.d - b.d)[0]?.k ?? null;
export async function keep3d(at: At, name: string, d: City3dData): Promise<Kept3d[]> { if (!canKeep) return []; const F = fs(), all = await kept3d(), id = `${Math.round(at.lat * 1e4)}_${Math.round(at.lng * 1e4)}`;
  await F.makeDirectoryAsync(`${F.documentDirectory}vibemap3d/`, { intermediates: true }).catch(() => {}); await F.writeAsStringAsync(file(id), JSON.stringify(d));
  const next = [{ id, name, at, when: Date.now() }, ...all.filter(k => k.id !== id)]; for (const old of next.slice(KEEP_MAX)) await F.deleteAsync(file(old.id), { idempotent: true }).catch(() => {});
  const rest = next.slice(0, KEEP_MAX); await AsyncStorage.setItem(KEPT, JSON.stringify(rest)); return rest; }
export async function drop3d(id: string): Promise<Kept3d[]> { await fs().deleteAsync(file(id), { idempotent: true }).catch(() => {}); const rest = (await kept3d()).filter(k => k.id !== id); await AsyncStorage.setItem(KEPT, JSON.stringify(rest)); return rest; }
export async function read3d(p: At): Promise<{ at: At; data: City3dData } | null> { if (!canKeep) return null; const k = covers(await kept3d(), p); if (!k) return null; try { return { at: k.at, data: JSON.parse(await fs().readAsStringAsync(file(k.id))) }; } catch { return null; } }
