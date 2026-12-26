// Which rows of a list are chosen, and what may never be among many (owner 27 Dec). Pure; test/bulkPick.test.ts.
import type { RegRow } from './switchState';
/** Chosen rows that are still in the list: a row that has gone is never sent. */
export const still = (chosen: string[], ids: string[]): string[] => ids.filter(x => chosen.includes(x));
export const flipOne = (chosen: string[], id: string): string[] => (chosen.includes(id) ? chosen.filter(x => x !== id) : [...chosen, id]);
/** The box on top: all when some or none are chosen, none when all are. */
export const flipAll = (chosen: string[], ids: string[]): string[] => (ids.length > 0 && still(chosen, ids).length === ids.length ? [] : [...ids]);
/** All rows that match the filter, page after page, at most `most`; a page that says "next" to itself ends it. */
export async function everyId(page: (after: string) => Promise<{ ids: string[]; next?: string | null }>, most = 500): Promise<{ ids: string[]; cut: boolean }> {
  const ids: string[] = []; let after = '';
  for (;;) { const r = await page(after); ids.push(...r.ids.filter(x => !ids.includes(x))); if (!r.next || r.next === after) return { ids: ids.slice(0, most), cut: ids.length > most }; if (ids.length >= most) return { ids: ids.slice(0, most), cut: true }; after = r.next; }
}
/** A switch that is never part of "all": money, payouts, what protects people, and Walk me home. They are switched one by one, with their second person. */
export const alone = (key: string, reg: RegRow[] | null | undefined): boolean => { const s = reg?.find(r => r.key === key)?.sensitivity; return key === 'walkHome' || key === 'payouts' || !reg || (!!s && s !== 'normal'); };
/** "10" or "-5" and "TN, KL" as one rule for many prices; null while it is not whole or not allowed (0 changes nothing). No states: all India. */
export function pctRule(pct: string, states: string): { pct: number; states: string[] } | null {
  const n = Number(pct.trim()); if (!/^[+-]?\d{1,3}$/.test(pct.trim()) || n === 0 || n < -90 || n > 200) return null;
  const st = [...new Set(states.split(',').map(x => x.trim().toUpperCase()).filter(Boolean))]; return st.every(x => /^[A-Z]{2}$/.test(x)) ? { pct: n, states: st } : null;
}
