/** What the server refused, in its own words. A field that doesn't fit is named. */
export function refusal(d: unknown, status: number): string {
  if (typeof d === 'string' && d) return d;
  if (Array.isArray(d)) return d.map((x: string | { msg?: string; loc?: unknown[] }) => {
    if (typeof x === 'string') return x;
    const at = x?.loc?.[x.loc.length - 1], name = typeof at === 'string' && at !== 'body' ? at.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ').toLowerCase() : '';
    return `${name ? `${name}: ` : ''}${(x?.msg ?? 'doesn’t fit').replace(/^Value error, /, '')}`; }).join('; ');
  const m = (d as { message?: unknown } | null)?.message;
  const rows = (d as { errors?: unknown } | null)?.errors;      // a file with bad rows: say which
  if (typeof m === 'string' && m) return Array.isArray(rows) && rows.length ? `${m}: ${rows.slice(0, 5).map((x: { row?: number; error?: string }) => `row ${x?.row ?? '?'}, ${x?.error ?? 'not right'}`).join('; ')}${rows.length > 5 ? ` and ${rows.length - 5} more` : ''}` : m;
  return status === 403 ? 'Your account may not do this' : status === 404 ? 'Not found, or this feature is switched off' : status === 429 ? 'Too many tries. Wait a little and try again' : status >= 500 ? `The server had a problem (${status}). Try again` : `This didn’t work (${status})`;
}
