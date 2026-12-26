import { alertLogo } from '../lib/assistant';
import { useEffect, type ReactNode } from 'react';
import { Link, useLocation, type LinkProps } from 'react-router-dom';
import { Icon } from './Icon';
import type { Feature, Visual as VisualT } from '../content/features';
import { track } from '../lib/analytics';
import routesMeta from '../content/routes.json';
import { pathHidden, useSiteLook } from '../lib/siteLook';
import { skyShot } from '../lib/skyShots';

/** Sets title / description / robots on client-side navigation. The prerender step writes the same tags into static HTML. */
export function useSeo(path?: string) {
  const { pathname } = useLocation();
  const p = path ?? pathname;
  useEffect(() => {
    const m = routesMeta.find(r => r.path === p);
    document.title = m?.title ?? 'Page not found — LoopVib';
    const set = (sel: string, attr: string, val: string) => { const el = document.head.querySelector(sel); if (el) el.setAttribute(attr, val); };
    if (m) { set('meta[name="description"]', 'content', m.description); set('meta[property="og:title"]', 'content', m.title); set('meta[property="og:description"]', 'content', m.description); }
    set('meta[name="robots"]', 'content', m && m.index ? 'index,follow' : 'noindex,follow');
  }, [p]);
}

export function CtaLink({ to, id, children, variant = 'primary', size, className = '' }: { to: string; id: string; children: ReactNode; variant?: 'primary' | 'prism' | 'secondary' | 'ghost-night'; size?: 'sm'; className?: string }) {
  const { pathname } = useLocation();
  const cls = ['btn', variant !== 'secondary' && `btn--${variant}`, size && `btn--${size}`, className].filter(Boolean).join(' ');
  if (pathHidden(useSiteLook(), to)) return null;      // a page staff hid, or a product that is switched off
  return <Link to={to} className={cls} onClick={() => track({ name: 'cta_click', id, path: pathname })}>{children}</Link>;
}

/** A link to a page of this website. While that page is hidden (by staff, or its product is switched off) only the words stay; with `drop` nothing stays. */
export function SiteLink({ drop, ...p }: LinkProps & { drop?: boolean }) {
  return pathHidden(useSiteLook(), String(p.to)) ? (drop ? null : <>{p.children}</>) : <Link {...p} />;
}

export function ArrowLink({ to, children }: { to: string; children: ReactNode }) {
  if (pathHidden(useSiteLook(), to)) return null;
  return <Link to={to} className="link-arrow">{children}<Icon name="arrow" size={16} /></Link>;
}

export function Phone({ shot, eager, className = '' }: { shot: { src: string; alt: string }; eager?: boolean; className?: string }) {
  const src = skyShot(shot.src, useSiteLook()?.skyline === true);   // R190: the Skyline picture while the website's Skyline is on
  return (
    <div className={`phone ${className}`}>
      <picture>
        {src.endsWith('.jpg') && <source type="image/webp" srcSet={src.replace(/\.jpg$/, '.webp')} />}
        <img src={src} alt={shot.alt} width={390} height={844} loading={eager ? 'eager' : 'lazy'} decoding="async" fetchPriority={eager ? 'high' : 'auto'} />
      </picture>
    </div>
  );
}

/** A real app screenshot. */
export function Visual({ v, eager, className = '' }: { v: VisualT; eager?: boolean; className?: string }) {
  return <Phone shot={v} eager={eager} className={className} />;
}

/** Feature tile colours are stored as "<bg>" or "<bg>;--tile-ink:<icon colour>". */
export function tileStyle(tile: string) {
  const [bg, ink] = tile.split(';--tile-ink:');
  return { ['--tile' as string]: bg, ...(ink ? { ['--tile-ink' as string]: ink } : {}) } as React.CSSProperties;
}

export function FeatureCard({ f }: { f: Feature }) {
  return (
    <Link to={`/features/${f.slug}`} className="card">
      <div className="card__top">
        <span className="card__icon" style={tileStyle(f.tile)}><Icon name={f.icon} size={22} /></span>
      </div>
      <h3>{f.name}</h3>
      <p>{f.tagline}</p>
      {f.soon ? <p className="fine">Not on for everyone yet</p> : null}
      <span className="card__more" aria-hidden="true">Learn more <Icon name="arrow" size={15} /></span>
    </Link>
  );
}

export function Faq({ items }: { items: { id?: string; q: string; a: ReactNode }[] }) {
  return (
    <div className="faq">
      {items.map(it => (
        <details key={it.q} data-q={it.id}>
          <summary>{it.q}<Icon name="plus" size={20} /></summary>
          <div className="faq__a">{it.a}</div>
        </details>
      ))}
    </div>
  );
}

export function Crumbs({ trail }: { trail: { to?: string; label: string }[] }) {
  return (
    <nav className="crumbs container" aria-label="Breadcrumb">
      <ol>
        <li><Link to="/">Home</Link></li>
        {trail.map((t, i) => <li key={t.label}>{t.to && i < trail.length - 1 ? <Link to={t.to}>{t.label}</Link> : <span aria-current="page">{t.label}</span>}</li>)}
      </ol>
    </nav>
  );
}

export function Notice({ tone = 'info', title, children, live }: { tone?: 'info' | 'warn' | 'error' | 'success'; title?: string; children?: ReactNode; live?: boolean }) {
  const icon = tone === 'success' ? 'check' : tone === 'info' ? 'info' : 'alert';
  return (
    <div className={`notice notice--${tone}`} role={live ? (tone === 'error' ? 'alert' : 'status') : undefined}>
      {alertLogo() && <img src="/favicon.png" alt="LoopVib" width={20} height={20} style={{ borderRadius: 'var(--r-sm)' }} />}
      <Icon name={icon} size={20} />
      <div>{title && <strong>{title}</strong>}{children && <div className={title ? 'small muted' : 'small'}>{children}</div>}</div>
    </div>
  );
}

export function CtaBand({ title, body, primary, secondary }: { title: string; body: string; primary: { to: string; label: string; id: string }; secondary?: { to: string; label: string; id: string } }) {
  return (
    <section className="section" aria-labelledby="cta-title">
      <div className="container">
        <div className="cta-band">
          <h2 id="cta-title">{title}</h2>
          <p>{body}</p>
          <div className="btn-row">
            <CtaLink to={primary.to} id={primary.id} variant="prism">{primary.label}</CtaLink>
            {secondary && <CtaLink to={secondary.to} id={secondary.id} variant="ghost-night">{secondary.label}</CtaLink>}
          </div>
        </div>
      </div>
    </section>
  );
}



/** A grid of real app screens, each with a highlight tag, a short caption and a link to the page that explains it. */
export type Shot = { file: string; title: string; caption: string; tag?: string; icon?: string; to?: string };
export function ShotStage({ it, eager }: { it: Shot; eager?: boolean }) {
  return (
    <span className="shot-stage">
      <span className="shot-glow" aria-hidden="true" />
      <Visual v={{ src: `/screens/${it.file}.jpg`, alt: `${it.title} in LoopVib: ${it.caption}` }} eager={eager} />
      {it.tag && <span className="shot-tag" aria-hidden="true">{it.icon && <Icon name={it.icon} size={14} />}{it.tag}</span>}
    </span>
  );
}
export function ShotGallery({ items: all }: { items: Shot[] }) {
  const look = useSiteLook(); const items = all.filter(i => !i.to || !pathHidden(look, i.to));
  return (
    <div className="shot-grid">
      {items.map(it => (
        <figure key={it.title} className="shot">
          <Link to={it.to ?? '/features'} className="shot-link">
            <ShotStage it={it} />
            <figcaption><strong>{it.title}</strong><span>{it.caption}</span><span className="shot-more" aria-hidden="true">Learn more <Icon name="arrow" size={14} /></span></figcaption>
          </Link>
        </figure>
      ))}
    </div>
  );
}
