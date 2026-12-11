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
