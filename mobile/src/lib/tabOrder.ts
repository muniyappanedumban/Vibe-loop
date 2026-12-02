// Audit 5C "tab editor for users": each person may reorder the Glow bottom tabs and hide the optional ones.
// OFF by default (features.tabEditor === true). Home, Create and Me can never be hidden, so nobody locks themselves out.
// Pure rules (test/tabOrder.test.ts); the saved choice lives on this phone.
export const LOCKED = new Set(['Home', 'Today', 'Create', 'Profile', 'Me']);
export type TabPrefs = { order: string[]; hidden: string[] };
/** The tab names to show, in the person's order: unknown or new tabs keep their place at the end; locked tabs are never hidden. */
export function arrange(names: string[], p: TabPrefs | null | undefined, on: boolean): string[] {
  if (!on || !p) return names;
  const rank = (n: string) => { const i = (p.order ?? []).indexOf(n); return i < 0 ? 1000 + names.indexOf(n) : i; };
  return [...names].filter(n => LOCKED.has(n) || !(p.hidden ?? []).includes(n)).sort((a, b) => rank(a) - rank(b));
}
/** Move a tab one step left (-1) or right (+1) in the full list. */
export function move(names: string[], p: TabPrefs, name: string, dir: -1 | 1): TabPrefs {
  const cur = arrange(names, { ...p, hidden: [] }, true); const i = cur.indexOf(name), j = i + dir;
  if (i < 0 || j < 0 || j >= cur.length) return p; const next = [...cur]; [next[i], next[j]] = [next[j], next[i]]; return { ...p, order: next };
}
export function toggleHidden(p: TabPrefs, name: string): TabPrefs {
  if (LOCKED.has(name)) return p; const h = new Set(p.hidden ?? []); h.has(name) ? h.delete(name) : h.add(name); return { ...p, hidden: [...h] };
}
export const tabEditorOn = (f: Record<string, unknown> | null | undefined) => f?.tabEditor === true;
