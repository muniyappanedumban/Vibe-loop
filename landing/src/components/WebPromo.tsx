// Campaign Mirror (41 decisions #32, features.campaignMirror, OFF): one campaign staff placed on the web, always labelled. The server
// decides; an OFF switch, an older server or no campaign draws nothing. No cookie and no visitor id; a tap is added to one plain number while staff have that switch on.
import { useEffect, useState } from 'react';
import { config } from '../config';

export type Promo = { id: string; label: string; title: string; text: string; note: string; pictures: Picture[]; cta: { label: string; url: string } | null };
export const cleanPromo = (d: unknown): Promo | null => { const i = (d as { item?: unknown } | null)?.item as Record<string, unknown> | null | undefined;
  if (!i || typeof i.title !== 'string' || !i.title.trim() || typeof i.label !== 'string' || !i.label.trim()) return null;
  const c = i.cta as Record<string, unknown> | null; const good = !!c && typeof c.label === 'string' && typeof c.url === 'string' && /^https:\/\//.test(c.url);
  return { id: String(i.id ?? ''), label: i.label, title: i.title, text: typeof i.text === 'string' ? i.text : '', note: typeof i.note === 'string' ? i.note : '', pictures: ownPictures(i), cta: good ? { label: c!.label as string, url: c!.url as string } : null }; };

/** The promotion's picture, or the pictures of its frames (5 at most). Only files of our own server: an address elsewhere would tell that server who visits. */
export type Picture = { url: string; alt: string; title: string };
export const ownPictures = (i: Record<string, unknown>): Picture[] => {
  const m = i.media as Record<string, unknown> | null | undefined; const all = [...(m ? [m] : []), ...(Array.isArray(i.frames) ? (i.frames as Record<string, unknown>[]) : [])]; const str = (v: unknown) => (typeof v === 'string' ? v : '');
  const own = all.filter(f => f && f.kind === 'image' && /^\/media\/[\w-]+\.(?:jpe?g|png|webp|gif)$/i.test(str(f.url))).map(f => ({ url: str(f.url), alt: str(f.alt), title: str(f.title) }));
  return own.filter((f, n) => own.findIndex(x => x.url === f.url) === n).slice(0, 5); };

/** Two plain numbers for one promotion: taps, and accounts made in this tab afterwards. The server counts only while staff have that switch on. */
const KEY = 'loopvib.promo';
const count = (id: string, what: 'tap' | 'signup') => { if (config.apiBaseUrl) fetch(`${config.apiBaseUrl}/public/promos/count`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, what }), credentials: 'omit', keepalive: true }).catch(() => undefined); };
export const promoTap = (id: string) => { try { sessionStorage.setItem(KEY, id); } catch { /* private window */ } count(id, 'tap'); };
export const promoSignup = () => { try { const id = sessionStorage.getItem(KEY); if (id) { sessionStorage.removeItem(KEY); count(id, 'signup'); } } catch { /* private window */ } };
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
    {p.pictures.length ? <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--s-4)', marginBottom: 'var(--s-5)' }}>{p.pictures.map(f => <figure key={f.url} style={{ flex: '1 1 16rem', maxWidth: p.pictures.length > 1 ? '22rem' : '44rem', margin: 0 }}><img src={config.apiBaseUrl + f.url} alt={f.alt} loading="lazy" decoding="async" style={{ width: '100%', maxHeight: '24rem', objectFit: 'contain', objectPosition: 'left', borderRadius: 20 }} />{f.title ? <figcaption>{f.title}</figcaption> : null}</figure>)}</div> : null}
    <div className="section-head"><span className="eyebrow">{p.label}</span><h2 id="webpromo-title">{p.title}</h2>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
      {p.cta ? <p><a className="btn btn--ghost" href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer" onClick={() => promoTap(p.id)}>{p.cta.label}</a></p> : null}</div>
  </div></section>;
}
