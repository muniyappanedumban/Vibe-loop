import { Link } from 'react-router-dom';
import { Icon } from './Icon';
import { DENDO_APPS, type Product } from '../content/company';

function StoreButton({ app, link }: { app: Product; link: Product['links'][number] }) {
  return (
    <a className="store-btn" href={link.href} target="_blank" rel="noopener noreferrer">
      <span className="store-btn__small">{link.store === 'App Store' ? 'Download on the' : 'Get it on'}</span>{' '}
      <span className="store-btn__big">{link.store}<span className="visually-hidden">: {app.name} (opens in a new tab)</span></span>
    </a>
  );
}

export function StoreButtons({ app }: { app: Product }) {
  return <div className="store-row">{app.links.map(l => <StoreButton key={l.href} app={app} link={l} />)}</div>;
}

export function ProductCard({ app }: { app: Product }) {
  return (
    <article className="card product-card">
      <div className="product-card__top">
        <img src={app.logo} alt="" width={56} height={56} loading="lazy" style={{ background: app.logoBg }} />
        <div><h3><Link to={`/products/${app.id}`} className="product-card__link">{app.name}</Link></h3><p className="product-card__kind">{app.kind}</p></div>
      </div>
      <p>{app.summary}</p>
      <ul className="checks" style={{ marginTop: 0 }}>{app.points.map(p => <li key={p}><Icon name="check" size={16} /><span className="small">{p}</span></li>)}</ul>
      <Link to={`/products/${app.id}`} className="link-arrow small">Explore {app.name} <Icon name="arrow" size={15} /></Link>
      <StoreButtons app={app} />
    </article>
  );
}

export function DendoFamily({ headingId = 'family-title', title = 'More from Dendo', intro, only }: { headingId?: string; title?: string; intro?: string; only?: (a: Product) => boolean }) {
  return (
    <section className="section section--alt" aria-labelledby={headingId}>
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">The Dendo family</span>
          <h2 id={headingId}>{title}</h2>
          <p>{intro ?? 'VibeLoop sits alongside the apps Dendo already runs for food delivery, rides and parcels — each one built in Dharmapuri, Tamil Nadu.'}</p>
        </div>
        <div className="grid grid--3">{DENDO_APPS.filter(only ?? (() => true)).map(a => <ProductCard key={a.id} app={a} />)}</div>
      </div>
    </section>
  );
}
