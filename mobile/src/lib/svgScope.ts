// Two pages of the web app can hold the same drawing. Their gradients then have the same id, the browser takes the first one, and when that page is hidden
// the second one stays without colour (Lift, 27 Dec: a white title on white). On the web every drawing therefore gets its own names. Pure; used by svgWeb.tsx.
const PAINT = ['fill', 'stroke', 'clipPath', 'mask', 'filter', 'marker', 'markerStart', 'markerMid', 'markerEnd'] as const;
/** `url(#x)` and `#x` point inside the same drawing; everything else stays. */
export const pointed = (v: unknown, scope: string): unknown => (typeof v !== 'string' ? v : v.replace(/^url\((["']?)#([^"')]+)\1\)/, `url(#${scope}$2)`));
export function scoped(p: Record<string, any>, scope: string, names: boolean): Record<string, any> {
  let out = p; const put = (k: string, v: unknown) => { if (v !== p[k]) { if (out === p) out = { ...p }; out[k] = v; } };
  for (const k of PAINT) if (p[k] !== undefined) put(k, pointed(p[k], scope));
  if (names && typeof p.id === 'string') put('id', scope + p.id);
  for (const k of ['href', 'xlinkHref']) if (typeof p[k] === 'string' && p[k][0] === '#') put(k, `#${scope}${p[k].slice(1)}`);
  return out;
}
