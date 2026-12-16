// Hush compose tray as one grid (owner approved 12 Dec, preview 7gftekLi8o6Vi8AVnfdGbP). features.trayGrid, OFF = today's stacked sections.
// Each tool keeps the admin switch it already has (config `sections`, screen AttachSheet) and gets the person's own switch: hidden
// tools are kept per account on this device. Pure helpers here; the tiles are in TrayGrid.tsx.
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { ChatIconName } from './ChatIcon';

export type TrayTool = { id: string; label: string; icon: ChatIconName };
export const TRAY_TOOLS: readonly TrayTool[] = [
  { id: 'media', label: 'Photos & files', icon: 'camera' }, { id: 'send-as', label: 'Send as', icon: 'send' },
  { id: 'stickers', label: 'Stickers', icon: 'heart' }, { id: 'avatar-stickers', label: 'My avatar', icon: 'user' }, { id: 'moji-favs', label: 'Mojis', icon: 'star' },
  { id: 'date', label: 'Date', icon: 'clock' }, { id: 'share', label: 'Share', icon: 'share' },
  { id: 'fun', label: 'Fun', icon: 'spark' }, { id: 'later', label: 'Future Drop', icon: 'fade' },
];

/** Tiles to draw: the admin shows it, the screen offers it (avail), and (unless editing) the person hasn't hidden it. */
export function trayTiles(o: { avail: (id: string) => boolean; admin: (id: string) => boolean; hidden: ReadonlySet<string>; editing: boolean }): TrayTool[] {
  return TRAY_TOOLS.filter(t => o.avail(t.id) && o.admin(t.id) && (o.editing || !o.hidden.has(t.id)));
}
/** Which stacked section shows: grid off → all of them, as today (the person's switch lives in the grid only); grid on → only the picked one, unless hidden. */
export const sectionOn = (id: string, o: { grid: boolean; picked: string | null; hidden: ReadonlySet<string> }) =>
  !o.grid || (o.picked === id && !o.hidden.has(id));

const key = (account: string) => `vl.trayHidden.${account}`;
export async function loadHidden(account: string): Promise<Set<string>> {
  try { const v = JSON.parse((await AsyncStorage.getItem(key(account))) || '[]'); return new Set(Array.isArray(v) ? v.filter(x => TRAY_TOOLS.some(t => t.id === x)) : []); } catch { return new Set(); }
}
export async function saveHidden(account: string, h: ReadonlySet<string>) { try { await AsyncStorage.setItem(key(account), JSON.stringify([...h])); } catch { /* device storage full: kept for this session only */ } }
export const toggled = (h: ReadonlySet<string>, id: string) => { const n = new Set(h); if (n.has(id)) n.delete(id); else n.add(id); return n; };
