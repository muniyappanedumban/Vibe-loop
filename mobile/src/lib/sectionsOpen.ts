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

// ---- Admin control (owner 30 Nov): app-config `sections` = { [screen]: { [sectionId]: { shown?: boolean; open?: boolean } } }.
/** R26: an admin-mandatory section — always shown, always open, no user toggle, skipped by Expand/Collapse all (`forced`). */
export type SectionCfg = Record<string, Record<string, { shown?: boolean; open?: boolean; forced?: boolean }>>;
/** Sections holding Report, Block, Child safety, Delete account, or a person's own privacy, devices or sign-out controls: the admin
 *  can never hide them. Hiding only removes the app's entry point (routes still work), so this is not a security boundary. */
export const SAFETY_SECTIONS: Record<string, string[]> = {
  Settings: ['account-security', 'privacy-data'], Trust: ['accounts', 'report-hub'], PrivacyDashboard: ['your-controls'],
  HushSettings: ['account', 'vibe-check', 'more'], ChatMe: ['privacy', 'accounts'], EditProfile: ['lastseen'], ChatInfo: ['controls'], HushCalls: ['who-can-call'],
  SettingsHub: ['settings', 'help-safety'],
};
const SAFETY_WORDS = /report|block|child|safety|delete|privacy|device|security|sign|account|who-can|guard/i;
export const isSafety = (screen: string, id: string) => (SAFETY_SECTIONS[screen] ?? []).includes(id) || SAFETY_WORDS.test(id);
// Decision (A), vibeloop1: safety sections are never HIDDEN (sectionShownByAdmin) but stay FOLDABLE; forced only where the admin sets it.
export const isForced = (cfg: SectionCfg | undefined, screen: string, id: string) => cfg?.[screen]?.[id]?.forced === true;
export const sectionShownByAdmin = (cfg: SectionCfg | undefined, screen: string, id: string) => isSafety(screen, id) || isForced(cfg, screen, id) || cfg?.[screen]?.[id]?.shown !== false;
/** The user's own remembered choice wins; otherwise the admin default; otherwise first-open. */
export const openState = (m: OpenMap, account: string | null | undefined, screen: string, id: string, index: number, cfg?: SectionCfg) => {
  if (isForced(cfg, screen, id)) return true;
  const v = m[openKey(account, screen, id)]; if (v !== undefined) return v;
  const a = cfg?.[screen]?.[id]?.open; return typeof a === 'boolean' ? a : index === 0;
};
/** Chevron: down (90°) when closed, up (-90°) when open. */
export const chevronTurn = (open: boolean) => (open ? '-90deg' : '90deg');
export const setMany = (m: OpenMap, account: string | null | undefined, screen: string, ids: string[], open: boolean) => ids.reduce((acc, id) => setOpen(acc, account, screen, id, open), m);

/** On-screen sections per screen, counted per id (two copies of a screen in the stack) and keeping each id's real index. */
export type Seen = Record<string, Record<string, { index: number; n: number }>>;
export const seeReduce = (seen: Seen, screen: string, id: string, index: number, on: boolean): Seen => {
  const cur = seen[screen] ?? {}; const n = (cur[id]?.n ?? 0) + (on ? 1 : -1); const next = { ...cur };
  if (n > 0) next[id] = { index, n }; else delete next[id]; return { ...seen, [screen]: next };
};
