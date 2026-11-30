import { Link, Navigate, useParams } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { CtaBand, Crumbs } from '../components/ui';
import { ProductCard, StoreButtons } from '../components/DendoFamily';
import { ProductGraphic } from '../components/ProductGraphic';
import { DENDO_APPS } from '../content/company';
import { PRODUCT_PAGES, productPage } from '../content/products';

const H2 = ({ id, children }: { id: string; children: React.ReactNode }) => <h2 id={id} style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginBottom: 'var(--s-6)' }}>{children}</h2>;

export function ProductsIndex() {
  return (
    <>
      <Crumbs trail={[{ label: 'Dendo apps' }]} />
      <section className="container page-hero">
        <span className="eyebrow">The Dendo family</span>
        <h1>Everyday apps, built as one family.</h1>
        <p className="lead">Food delivery, rides, parcels and social — every Dendo app is built as a complete system, so customers, restaurants, riders, drivers and creators each get the tools they need.</p>
      </section>
      <section className="section section--alt" aria-labelledby="food">
        <div className="container">
          <H2 id="food">Food delivery</H2>
          <div className="grid grid--3">{DENDO_APPS.filter(a => a.id.startsWith('dendo')).map(a => <ProductCard key={a.id} app={a} />)}</div>
        </div>
      </section>
      <section className="section" aria-labelledby="rides">
        <div className="container">
          <H2 id="rides">Rides and parcels</H2>
          <div className="grid grid--3">{DENDO_APPS.filter(a => a.id.startsWith('nxa')).map(a => <ProductCard key={a.id} app={a} />)}</div>
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="social">
        <div className="container grid grid--2" style={{ alignItems: 'center' }}>
          <div className="stack">
            <span className="eyebrow">Social</span>
            <H2 id="social">VibeLoop</H2>
            <p className="lead">The newest Dendo app: Glow for sharing with everyone, Hush for talking with the few who matter, plus Loops, Blinks and Hoods.</p>
            <div className="btn-row"><Link to="/" className="btn btn--prism">Discover VibeLoop</Link><Link to="/features" className="btn">All features</Link></div>
          </div>
          <ProductGraphic kind="order-flow" label="How Dendo apps connect people: from a restaurant, through a rider, to you" />
        </div>
      </section>
    </>
  );
}

export function ProductDetail() {
  const { slug = '' } = useParams();
  const page = productPage(slug);
  const app = DENDO_APPS.find(a => a.id === slug);
  if (!page || !app) return <Navigate to="/404" replace />;
  const pairs = page.pairsWith.map(id => DENDO_APPS.find(a => a.id === id)).filter(Boolean);
  return (
    <>
      <Crumbs trail={[{ to: '/products', label: 'Dendo apps' }, { label: app.name }]} />
      <section className="container product-hero">
        <div>
          <img className="product-hero__logo" src={app.logo} alt="" width={72} height={72} style={{ background: app.logoBg }} />
          <p className="eyebrow" style={{ marginTop: 'var(--s-4)' }}>{app.kind} · by Dendo</p>
          <h1>{app.name}</h1>
          <p className="lead" style={{ marginTop: 'var(--s-3)', fontWeight: 600, color: 'var(--ink)' }}>{page.tagline}</p>
          <p className="lead" style={{ marginTop: 'var(--s-3)' }}>{app.summary}</p>
          <div style={{ marginTop: 'var(--s-5)' }}><StoreButtons app={app} /></div>
          {page.where && <p className="caption" style={{ marginTop: 'var(--s-4)', display: 'flex', gap: 'var(--s-2)', alignItems: 'center' }}><Icon name="pin" size={15} /> {page.where}</p>}
        </div>
        <ProductGraphic kind={page.graphic} label={`Illustration of how ${app.name} works`} />
      </section>

      <section className="section section--alt" aria-labelledby="pstory">
        <div className="container container--narrow stack">
          <span className="eyebrow">The story</span>
          <H2 id="pstory">Why {app.name} exists</H2>
          {page.story.map(p => <p key={p.slice(0, 20)} className="lead">{p}</p>)}
        </div>
      </section>

      <section className="section" aria-labelledby="pfeat">
        <div className="container">
          <H2 id="pfeat">Features</H2>
          <div className="grid grid--3">
            {page.Glints.map(h => (
              <article key={h.title} className="card">
                <span className="card__icon"><Icon name={h.icon} size={22} /></span>
                <h3>{h.title}</h3><p>{h.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--alt" aria-labelledby="phow">
        <div className="container">
          <H2 id="phow">How it works</H2>
          <ol className="steps steps--4">{page.steps.map(s => <li key={s.title}><h3>{s.title}</h3><p>{s.body}</p></li>)}</ol>
          <h3 style={{ marginTop: 'var(--s-7)', fontSize: '1.1rem' }}>Made for</h3>
          <ul className="chip-row">{page.forWho.map(w => <li key={w}>{w}</li>)}</ul>
        </div>
      </section>

      <section className="section" aria-labelledby="ppairs">
        <div className="container">
          <H2 id="ppairs">Works with</H2>
          <div className="grid grid--3">{pairs.map(a => <ProductCard key={a!.id} app={a!} />)}</div>
        </div>
      </section>

      <CtaBand title={`Get ${app.name}.`} body={`${app.name} is published by Dendo on the official app stores. VibeLoop only shows it here: you order and pay inside ${app.name}, with its own account.`}
        primary={{ to: '/products', label: 'All Dendo apps', id: `product_${app.id}_all` }} secondary={{ to: '/about', label: 'About Dendo', id: `product_${app.id}_about` }} />
    </>
  );
}

export const PRODUCT_SLUGS = PRODUCT_PAGES.map(p => p.id);
