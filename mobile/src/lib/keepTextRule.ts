// The pure part of keepText (no React Native), so it is tested on node.
export const KEEP_MS = 7 * 24 * 3600_000;
/** A page's title and words that never reached the server, or null: nothing held, not readable, or the server has the same words already. */
export function heldPage(t: string, now: { title: string; body: string }): { title: string; body: string } | null {
  try { const v = t ? JSON.parse(t) : null; return v && typeof v.title === 'string' && typeof v.body === 'string' && (v.title.trim() !== now.title || v.body !== now.body) ? { title: v.title, body: v.body } : null; } catch { return null; }
}
export const keepKey = (account: string | null | undefined, name: string) => `vl.keep.${String(account ?? 'anon').replace(/[^\w-]/g, '_')}.${name}`;
/** The words to put back, or '' when there is nothing, it is a week old, or it can't be read. */
export function kept(raw: string | null, now: number): string {
  try { const v = JSON.parse(raw ?? 'null'); return v && typeof v.t === 'string' && typeof v.at === 'number' && now - v.at < KEEP_MS && v.at <= now + 60_000 ? v.t : ''; } catch { return ''; }
}
