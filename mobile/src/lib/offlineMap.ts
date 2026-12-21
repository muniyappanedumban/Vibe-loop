// VibeMap offline (owner 13 Dec 2026; off behind travelOfflineMap). Keeps one city's map pictures and public places in the app's own
// folder on this phone. Nothing about the person is sent or kept on the server. Removing a city deletes its folder.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call } from './api';
import { areaDir, packTiles, saveFailed, tileName, tileUrl, type Pack, type SavedMap } from './cityMap';

const KEY = 'vl.vibemap.saved';
const fs = () => require('expo-file-system/legacy') as any;
const dir = (area: string) => `${fs().documentDirectory}vibemap/${areaDir(area)}/`;
export const localTile = (area: string, t: { z: number; x: number; y: number }) => `${dir(area)}${tileName(t)}.png`;

export async function savedMaps(): Promise<SavedMap[]> {
  try { const v = JSON.parse((await AsyncStorage.getItem(KEY)) || '[]'); return Array.isArray(v) ? v.filter(x => x && typeof x.area === 'string' && Array.isArray(x.zooms)) : []; } catch { return []; }
}
const keep = (all: SavedMap[]) => AsyncStorage.setItem(KEY, JSON.stringify(all));

export async function removeCity(area: string): Promise<SavedMap[]> {
  try { await fs().deleteAsync(dir(area), { idempotent: true }); } catch {}
  const rest = (await savedMaps()).filter(s => s.area !== area); await keep(rest); return rest;
}

/** Saves one city. `step(done, total)` after each picture; `stopped()` true ends it and removes what was fetched. */
/** `drop` (mapOfflineSize, vl9 22 Dec): leave out the closest 1 or 2 zoom levels to save less ("Small" 2, "Medium" 1, "Full" 0). */
export const levelZooms = (zooms: Pack['zooms'], drop: number) => { const top = Math.max(...zooms.map(q => q.z)); const k = zooms.filter(q => q.z <= top - drop); return k.length ? k : zooms; };
export async function saveCity(side: string, area: string, step: (done: number, total: number) => void, stopped: () => boolean = () => false, drop = 0): Promise<SavedMap[]> {
  const p0 = await call<Pack>('GET', `/travel/map/offline?side=${side}&area=${encodeURIComponent(area)}`);
  const full = packTiles(p0.zooms); if (!full.length || full.length !== p0.count) throw new Error('This city cannot be saved right now.');
  const p = { ...p0, zooms: levelZooms(p0.zooms, drop) };
  const list = packTiles(p.zooms); if (!list.length) throw new Error('This city cannot be saved right now.');
  /* "Save again" (vibeloop8): fetch into a second folder and swap at the end, so a failed or stopped download leaves the saved map as it was */
  const F = fs(); const home = dir(area); const d = home.replace(/\/$/, '.new/'); await F.deleteAsync(d, { idempotent: true }).catch(() => {}); await F.makeDirectoryAsync(d, { intermediates: true });
  let done = 0, failed = 0, next = 0;
  const worker = async () => { while (next < list.length && !stopped()) { const t = list[next++];
    try { const r = await F.downloadAsync(tileUrl(p.tiles.url, { ...t, left: 0, top: 0 }), `${d}${tileName(t)}.png`); if (r?.status && r.status >= 400) { failed++; await F.deleteAsync(r.uri, { idempotent: true }).catch(() => {}); } }
    catch { failed++; }
    step(++done, list.length); } };
  await Promise.all([worker(), worker(), worker(), worker()]);
  if (stopped() || saveFailed(failed, list.length)) { await F.deleteAsync(d, { idempotent: true }).catch(() => {}); if (stopped()) return savedMaps(); throw new Error('The map could not be saved. Check your connection and try again.'); }
  await F.deleteAsync(home, { idempotent: true }).catch(() => {}); await F.moveAsync({ from: d, to: home });
  const all = [...(await savedMaps()).filter(s => s.area !== area), { area, at: Date.now(), count: list.length - failed, mid: p.mid, credit: p.tiles.credit, zooms: p.zooms, places: p.places }];
  await keep(all); return all;
}
