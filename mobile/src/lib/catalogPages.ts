// The catalogue's rule without the app around it (pure): an entry is off for a side when any level of its chain ("*", module, section, item) is listed in
// /app-config catalog.off[side]. Same rule as backend/app/catalog10k.py. lib/catalog10k.ts asks with this phone's switches; lib/openDoor.ts for whole pages.
export type OffList = Record<string, string[]>;
export const itemId = (m: number, a: number, p: number) => String((m - 1) * 100 + (a - 1) * 10 + p).padStart(5, '0');
export function chain(iid: string) {
  const n = Number(iid) - 1; const m = Math.floor(n / 100) + 1; const a = Math.floor((n % 100) / 10) + 1;
  const mk = `M${String(m).padStart(3, '0')}`; return ['*', mk, `${mk}.A${String(a).padStart(2, '0')}`, iid];
}
export const entryOn = (iid: string, app: 'hush' | 'glow', off?: OffList) => { const list = off?.[app]; return !list?.length || !chain(iid).some(k => list.includes(k)); };

/** Pages that are nothing without their entry (backend/app: planner.py, notes.py, focus_modes.py). Each opens while ONE of its entries is on for one side; all
 *  off = the page is closed like every other switched-off page, and no row leads to it (a phone opened Tasks and read "Feature 03501 is turned off"). */
export const PAGE_ITEMS: Record<string, string[]> = {
  Tasks: [itemId(36, 1, 1)], Calendar: [itemId(35, 1, 1)], Timers: [1, 2, 3, 4].map(a => itemId(38, a, 1)), Notes: [1, 2, 4].map(a => itemId(37, a, 1)),
  FocusModes: [1, 2, 3, 4, 5, 6, 7, 8, 9].map(a => itemId(25, a, 1)),
};
export const pageItemsOn = (route: string, off?: OffList) => !PAGE_ITEMS[route] || PAGE_ITEMS[route].some(i => entryOn(i, 'hush', off) || entryOn(i, 'glow', off));
