// The pure part of keepText (no React Native), so it is tested on node.
export const KEEP_MS = 7 * 24 * 3600_000;
export const keepKey = (account: string | null | undefined, name: string) => `vl.keep.${String(account ?? 'anon').replace(/[^\w-]/g, '_')}.${name}`;
/** The words to put back, or '' when there is nothing, it is a week old, or it can't be read. */
export function kept(raw: string | null, now: number): string {
  try { const v = JSON.parse(raw ?? 'null'); return v && typeof v.t === 'string' && typeof v.at === 'number' && now - v.at < KEEP_MS && v.at <= now + 60_000 ? v.t : ''; } catch { return ''; }
}
