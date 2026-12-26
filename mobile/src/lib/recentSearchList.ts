// R187 §3: the recent-search list on this device, pure (no storage): newest first, each search once (case aside), at most MAX_RECENT.
export const MAX_RECENT = 10;

export function withRecent(list: readonly string[], q: string): string[] {
  const t = q.trim().slice(0, 60);
  if (!t) return [...list];
  return [t, ...list.filter(x => x.toLowerCase() !== t.toLowerCase())].slice(0, MAX_RECENT);
}

export function readRecent(raw: string | null): string[] {
  try {
    const v = JSON.parse(raw ?? '[]');
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string' && !!x.trim()).slice(0, MAX_RECENT) : [];
  } catch { return []; }
}

/** UX lane 1: one search taken off the list (case aside); the others keep their order. */
export const withoutRecent = (list: readonly string[], q: string): string[] => list.filter(x => x.toLowerCase() !== q.trim().toLowerCase());

/** UX lane 1 (searchNoneHelp, OFF): what a search with no results offers instead of only "Nothing found". Only words the server
 *  already gave (type-ahead and today's trending) and the person's own words with the last one left out; never invented. */
export function noResultHelp(q: string, sugg: readonly { kind: string; text: string }[], trend: readonly { q: string }[]): { fewer: string | null; close: string[]; popular: string[] } {
  const t = q.trim().replace(/\s+/g, ' '); const low = t.toLowerCase(); const words = t.split(' ').filter(Boolean);
  const fewer = words.length > 1 ? words.slice(0, -1).join(' ') : null;
  const seen = new Set([low, (fewer ?? '').toLowerCase()]); const once = (x: string) => { const k = x.trim().toLowerCase(); if (!k || seen.has(k)) return false; seen.add(k); return true; };
  const close = sugg.filter(x => x.kind !== 'history').map(x => x.text).filter(once).slice(0, 5);
  const popular = trend.map(x => x.q).filter(once).slice(0, 6);
  return { fewer, close, popular };
}
