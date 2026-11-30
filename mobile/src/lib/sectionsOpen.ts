// Owner 30 Nov: long screens grouped into collapsible sections. Open/closed is remembered per account, screen and
// section on this device. Default: the first section of a screen is open, the rest closed. Pure logic (tested); the
// persisted store is in lib/sectionsOpenStore.ts.
export type OpenMap = Record<string, boolean>;
export const openKey = (account: string | null | undefined, screen: string, section: string) => `${account || '-'}|${screen}|${section}`;
export const isOpen = (m: OpenMap, account: string | null | undefined, screen: string, section: string, index: number) => {
  const v = m[openKey(account, screen, section)];
  return v === undefined ? index === 0 : v;
};
/** Keeps the map bounded: at most `cap` remembered entries, newest wins. */
export const setOpen = (m: OpenMap, account: string | null | undefined, screen: string, section: string, open: boolean, cap = 500): OpenMap => {
  const k = openKey(account, screen, section); const { [k]: _, ...rest } = m; const next = { ...rest, [k]: open };
  const keys = Object.keys(next); return keys.length > cap ? Object.fromEntries(keys.slice(keys.length - cap).map(x => [x, next[x]])) : next;
};
/** Sign-out / forget account: drop that account's remembered sections. */
export const forgetAccount = (m: OpenMap, account: string) => Object.fromEntries(Object.entries(m).filter(([k]) => !k.startsWith(`${account}|`)));
/** Which groups to draw: a group shows only when at least one of its items is on (admin switches). */
export const visibleGroups = <G extends { items: { on?: boolean }[] }>(groups: G[]) =>
  groups.map(g => ({ ...g, items: g.items.filter(i => i.on !== false) })).filter(g => g.items.length > 0);
