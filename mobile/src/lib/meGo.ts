/** The owner's Me order (redesign 19 Dec): a saved admin list that has no "go" section gets the built-in one right after
 *  Ads Manager (same order number), so the new rows can't be lost; an admin list that names "go" keeps its own (it can hide it). */
export function withGo<T extends { key: string; order?: number }>(go: T, list: T[]): T[] {
  if (list.some(x => x.key === 'go')) return list;
  const at = list.findIndex(x => x.key === 'ads'); const out = [...list];
  out.splice(at + 1, 0, { ...go, order: at >= 0 ? list[at].order : go.order }); return out;
}
