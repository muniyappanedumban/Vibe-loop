// Lists that come in parts. The server hands out 20 to 50 lines and says where the next part starts; about 20 pages never asked for it, so the
// 31st job, the 41st reaction and the 21st poll could not be reached (26 Dec). Used by components/ShowMore.tsx.
/** Puts one value into an address, in place of the one that was there. */
export function withPart(path: string, key: string, value: unknown): string {
  const [page, rest = ''] = path.split('?'); const kept = rest.split('&').filter(x => x && !x.startsWith(`${key}=`));
  return `${page}?${[...kept, `${key}=${encodeURIComponent(String(value))}`].join('&')}`;
}
/** The address of the next part, or null at the end of the list. The server says it as nextCursor (asked with cursor=), as next (asked with before=, or with `key`), or as offset and limit. */
export function nextPart(path: string, answer: any, key = 'before'): string | null {
  if (!answer || typeof answer !== 'object') return null;
  if (answer.nextCursor !== undefined && answer.nextCursor !== null) return withPart(path, 'cursor', answer.nextCursor);
  if (answer.next !== undefined && answer.next !== null && answer.next !== '') return withPart(path, key, answer.next);
  const { offset, limit, items } = answer; return typeof offset === 'number' && typeof limit === 'number' && Array.isArray(items) && items.length >= limit ? withPart(path, 'offset', offset + limit) : null;
}
/** The lines of the later parts that are not on the screen yet: a new line at the top moves the others down, and one of them comes twice. */
export function onlyNew<T>(shown: T[], later: T[], id: (x: T) => unknown = (x: any) => x?.id): T[] {
  const have = new Set(shown.map(id)); return later.filter(x => { const k = id(x); if (k === undefined || k === null) return true; if (have.has(k)) return false; have.add(k); return true; });
}
