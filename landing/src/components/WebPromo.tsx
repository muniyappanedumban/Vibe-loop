// Campaign Mirror (41 decisions #32, features.campaignMirror, OFF): one campaign staff placed on the web, always labelled. The server
// decides; an OFF switch, an older server or no campaign draws nothing. No cookie, no visitor id, nothing counted.
import { useEffect, useState } from 'react';
import { config } from '../config';

export type Promo = { id: string; label: string; title: string; text: string; note: string; cta: { label: string; url: string } | null };
export const cleanPromo = (d: unknown): Promo | null => { const i = (d as { item?: unknown } | null)?.item as Record<string, unknown> | null | undefined;
  if (!i || typeof i.title !== 'string' || !i.title.trim() || typeof i.label !== 'string' || !i.label.trim()) return null;
  const c = i.cta as Record<string, unknown> | null; const good = !!c && typeof c.label === 'string' && typeof c.url === 'string' && /^https:\/\//.test(c.url);
  return { id: String(i.id ?? ''), label: i.label, title: i.title, text: typeof i.text === 'string' ? i.text : '', note: typeof i.note === 'string' ? i.note : '', cta: good ? { label: c!.label as string, url: c!.url as string } : null }; };

export const PROMO_PAGES: readonly string[] = ['hush', 'glow', 'raji'];
/** page: which page asks. A product page shows only what staff put on it: no older "web" campaign is borrowed there. */
export function WebPromo({ page = 'home' }: { page?: string }) {
  const [p, setP] = useState<Promo | null>(null);
  useEffect(() => { if (!config.apiBaseUrl) return; const ctrl = new AbortController();
    const ask = (place: string) => fetch(`${config.apiBaseUrl}/public/promos/web?place=${place}${page === 'home' ? '' : `&page=${page}`}`, { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } })
      .then(r => r.ok ? r.json() : null).then(cleanPromo);
    ask('landing').then(x => x ?? (page === 'home' ? ask('web') : null)).then(setP).catch(() => undefined);      // this page's own place first, then the older "web" one: one promotion, never two
    return () => ctrl.abort(); }, [page]);
  if (!p) return null;
  return <section className="section" aria-labelledby="webpromo-title"><div className="container">
    <div className="section-head"><span className="eyebrow">{p.label}</span><h2 id="webpromo-title">{p.title}</h2>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
      {p.cta ? <p><a className="btn btn--ghost" href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer">{p.cta.label}</a></p> : null}</div>
  </div></section>;
}
