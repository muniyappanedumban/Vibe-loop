// Campaign Mirror (41 decisions #32, features.campaignMirror, OFF): one campaign staff placed on the web, always labelled. The server
// decides; an OFF switch, an older server or no campaign draws nothing. No cookie and no visitor id; a tap is added to one plain number while staff have that switch on.
import type React from 'react';
import { useEffect, useRef, useState } from 'react';
import { config } from '../config';

export type Promo = { id: string; label: string; title: string; text: string; note: string; pictures: Picture[]; cta: { label: string; url: string } | null };
export const cleanPromo = (d: unknown): Promo | null => one((d as { item?: unknown } | null)?.item);
/** Every banner that is on, in the order staff gave. An older server sends one. */
export const cleanPromos = (d: unknown): Promo[] => { const xs = (d as { items?: unknown } | null)?.items; const all = (Array.isArray(xs) ? xs : [(d as { item?: unknown } | null)?.item]).map(one).filter((x): x is Promo => !!x); return all.filter((x, n) => all.findIndex(y => y.id === x.id) === n); };
const one = (v: unknown): Promo | null => { const i = v as Record<string, unknown> | null | undefined;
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
const count = (id: string, what: 'tap' | 'signup' | 'view') => { if (config.apiBaseUrl) fetch(`${config.apiBaseUrl}/public/promos/count`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, what }), credentials: 'omit', keepalive: true }).catch(() => undefined); };
export const promoTap = (id: string) => { try { sessionStorage.setItem(KEY, id); } catch { /* private window */ } count(id, 'tap'); };
export const promoSignup = () => { try { const id = sessionStorage.getItem(KEY); if (id) { sessionStorage.removeItem(KEY); count(id, 'signup'); } } catch { /* private window */ } };
export const PROMO_PAGES: readonly string[] = ['hush', 'glow', 'raji'];
/** page: which page asks. A product page shows only what staff put on it: no older "web" campaign is borrowed there. */
export function WebPromo({ page = 'home', title }: { page?: string; title?: string }) {
  const [ps, setPs] = useState<Promo[]>([]);
  useEffect(() => { if (!config.apiBaseUrl) return; const ctrl = new AbortController();
    const ask = (place: string) => fetch(`${config.apiBaseUrl}/public/promos/web?place=${place}${page === 'home' ? '' : `&page=${page}`}`, { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } })
      .then(r => r.ok ? r.json() : null).then(cleanPromos);
    ask('landing').then(x => x.length || page !== 'home' ? x : ask('web')).then(setPs).catch(() => undefined);      // this page's own place first, then the older "web" one, never both
    return () => ctrl.abort(); }, [page]);
  if (title) return ps.length ? <section className="section" aria-labelledby={`promo-${page}`}><div className="container"><h2 id={`promo-${page}`}>{title}</h2><ul className="banners">{ps.map(p => <Banner key={p.id} p={p} />)}</ul></div></section> : null;      // idea 12: a named slot, drawn only when staff put a story in it
  if (ps.length < 2) return ps[0] ? <One p={ps[0]} /> : null;
  return <section className="section" aria-label="From our brands and partners"><div className="container"><ul className="banners">{ps.map(p => <Banner key={p.id} p={p} />)}</ul></div></section>;
}

/** One plain number when half of it has been on the screen; the server adds it only while staff count what happens on the website. */
function useSeen(id: string) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => { const el = ref.current; if (!el || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); count(id, 'view'); } }, { threshold: 0.5 });
    io.observe(el); return () => io.disconnect(); }, [id]);
  return ref;
}
/** The picture opens the brand's own page. Without a working address it is only a picture. */
function Opens({ p, children }: { p: Promo; children: React.ReactNode }) {
  return p.cta ? <a href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer" onClick={() => promoTap(p.id)} aria-label={`${p.title}: ${p.cta.label} (opens a new tab)`}>{children}</a> : <>{children}</>;
}
function Banner({ p }: { p: Promo }) {
  const f = p.pictures[0]; const ref = useSeen(p.id);
  return <li className="card banners__one" ref={ref as React.RefObject<HTMLLIElement>}>{f ? <Opens p={p}><img src={config.apiBaseUrl + f.url} alt={f.alt} loading="lazy" decoding="async" /></Opens> : null}
    <span className="eyebrow">{p.label}</span><h3>{p.title}</h3>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
    {p.cta ? <p><a className="btn btn--ghost" href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer" onClick={() => promoTap(p.id)}>{p.cta.label}<span className="visually-hidden"> (opens a new tab)</span></a></p> : null}</li>;
}
function One({ p }: { p: Promo }) {
  const ref = useSeen(p.id);
  return <section className="section" aria-labelledby="webpromo-title" ref={ref}><div className="container">
    {p.pictures.length ? <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--s-4)', marginBottom: 'var(--s-5)' }}>{p.pictures.map(f => <figure key={f.url} style={{ flex: '1 1 16rem', maxWidth: p.pictures.length > 1 ? '22rem' : '44rem', margin: 0 }}><Opens p={p}><img src={config.apiBaseUrl + f.url} alt={f.alt} loading="lazy" decoding="async" style={{ width: '100%', maxHeight: '24rem', objectFit: 'contain', objectPosition: 'left', borderRadius: 20 }} /></Opens>{f.title ? <figcaption>{f.title}</figcaption> : null}</figure>)}</div> : null}
    <div className="section-head"><span className="eyebrow">{p.label}</span><h2 id="webpromo-title">{p.title}</h2>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
      {p.cta ? <p><a className="btn btn--ghost" href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer" onClick={() => promoTap(p.id)}>{p.cta.label}</a></p> : null}</div>
  </div></section>;
}
