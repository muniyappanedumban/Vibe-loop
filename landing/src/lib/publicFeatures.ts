// R138/R123: privacy-policy sections that describe a feature appear only while that feature is on (public GET /app-config, no sign-in).
// Built pages and any failure show nothing extra: a section never appears for a feature that is off. One request per page load.
import { useEffect, useState } from 'react';
import { config } from '../config';

let pending: Promise<Record<string, unknown>> | null = null;
function load(): Promise<Record<string, unknown>> {
  if (!config.apiBaseUrl) return Promise.resolve({});
  pending ??= fetch(`${config.apiBaseUrl}/app-config`, { credentials: 'omit' })
    .then(r => (r.ok ? r.json() : null)).then(j => (j && typeof j.features === 'object' && j.features ? j.features as Record<string, unknown> : {}))
    .catch(() => ({}));
  return pending;
}
/** Strict: a feature counts as on only when the server says exactly true. */
export const isOn = (f: Record<string, unknown>, k: string) => f[k] === true;
export function usePublicFeatures(): Record<string, unknown> {
  const [f, setF] = useState<Record<string, unknown>>({});
  useEffect(() => { let live = true; load().then(v => { if (live) setF(v); }); return () => { live = false; }; }, []);
  return f;
}
