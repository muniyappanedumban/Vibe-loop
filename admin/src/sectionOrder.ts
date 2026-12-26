// The order of the sections of one app page and staff's own ones (App sections page; app: mobile/src/lib/sectionsArrange.ts). Pure (test/sectionOrder.test.ts).
export type Words = { en?: string; ta?: string; hi?: string };
export type Own = { title: Words; text: Words; button?: Words; page?: string };
export type Entry = { shown?: boolean; open?: boolean; forced?: boolean; pos?: number; own?: Own };
export const OWN_ID = /^own-[0-9]{1,6}$/, MOST_OWN = 6;
/** The sections that have a place, in the order people see them: `built` as the app has them, own ones with their place. */
export function inOrder(built: string[], cfg: Record<string, Entry>): string[] {
  const own = Object.keys(cfg).filter(k => cfg[k].own && !built.includes(k));
  return [...built.map((id, i) => ({ id, pos: cfg[id]?.pos ?? i + 1, n: i })), ...own.map((id, i) => ({ id, pos: cfg[id].pos ?? 99, n: 1000 + i }))].sort((a, b) => a.pos - b.pos || a.n - b.n).map(x => x.id);
}
/** One step up (-1) or down (1). Every section gets its number, so the order is the same whatever the app adds later. */
export function moved(order: string[], id: string, step: 1 | -1): string[] { const i = order.indexOf(id), j = i + step; if (i < 0 || j < 0 || j >= order.length) return order; const o = [...order]; [o[i], o[j]] = [o[j], o[i]]; return o; }
export const numbered = (order: string[], mine: Record<string, Entry>): Record<string, Entry> => ({ ...mine, ...Object.fromEntries(order.map((id, i) => [id, { ...(mine[id] ?? {}), pos: i + 1 }])) });
/** The order as built again: the numbers go, what else was set stays, own sections go to the end. */
export const asBuilt = (mine: Record<string, Entry>): Record<string, Entry> => Object.fromEntries(Object.entries(mine).map(([id, { pos, ...e }]) => [id, e.own ? { ...e, pos: 99 } : (void pos, e)] as const).filter(([, e]) => Object.keys(e).length));
export function newOwnId(ids: string[]): string { let n = 1; while (ids.includes(`own-${n}`)) n++; return `own-${n}`; }
/** What the server would refuse, said before saving; null when fine. */
export const ownProblem = (o: Own): string | null => !o.title.en?.trim() ? 'Write a title in English' : !!o.button?.en?.trim() !== !!o.page ? 'A button needs its words and a page' : null;
const words = (w?: Words): Words => Object.fromEntries(Object.entries(w ?? {}).map(([k, v]) => [k, v?.trim() ?? '']).filter(([, v]) => v));
export const cleanOwn = (o: Own): Own => ({ title: words(o.title), text: words(o.text), ...(o.page ? { button: words(o.button), page: o.page } : {}) });
