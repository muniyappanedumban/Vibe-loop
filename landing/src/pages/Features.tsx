import { useEffect, useState } from 'react';
import { Linked } from '../components/Linked';
import { On } from '../lib/siteLook';
import { Navigate, useParams } from 'react-router-dom';
import { PROMO_PAGES, WebPromo } from '../components/WebPromo';
import { Icon } from '../components/Icon';
import { CtaBand, CtaLink, Crumbs, FeatureCard, Visual, useSeo } from '../components/ui';
import { FEATURES, FEATURE_GROUPS, featureBySlug } from '../content/features';
import { Questions, ShortAnswer } from '../components/Answers';
import { ThemedTour } from '../components/ThemedTour';
import { pathHidden, ringOn, say, useSiteLook, withText } from '../lib/siteLook';


type Ring = typeof import('../components/RingFeature');
/** The Studio page's own sections (landingStudio, OFF): fetched only there and only while its switch is on. */
function useStudio(on: boolean) {
  const [part, setPart] = useState<typeof import('../components/RingStudio') | null>(null);
  useEffect(() => { let live = true; if (on) import('../components/RingStudio').then(m => { if (live) setPart(m); }).catch(() => undefined); return () => { live = false; }; }, [on]);
  return on ? part : null;
}
/** The new look's pictures and demos (landingRing, OFF): fetched only while it is on; if they don't come, the present page stays. */
function useRingParts(on: boolean): Ring | null {
  const [ring, setRing] = useState<Ring | null>(null);
  useEffect(() => { let live = true; if (on) import('../components/RingFeature').then(m => { if (live) setRing(m); }).catch(() => undefined); return () => { live = false; }; }, [on]);
  return on ? ring : null;
}

export function FeaturesIndex() {
  const look = useSiteLook(); const ring = useRingParts(ringOn(look));      // B30
  return (
    <>
      <Crumbs trail={[{ label: 'Features' }]} />
      <section className="container page-hero">
        <span className="eyebrow">Features</span>
        <h1>{say(look, "features.title", "Everything you can do on LoopVib.")}</h1>
        <p className="lead">{say(look, "features.lead", "Share in Glow, talk in Hush, make things in Create, watch videos, and gather in local groups \u2014 with privacy and wellbeing tools built into every part.")}</p>
      </section>
      <On part="tour">
      <section className="section section--alt section--tight" aria-labelledby="ftour">
        <div className="container"><h2 id="ftour" style={{ fontSize: '1.5rem', marginBottom: 'var(--s-3)' }}>{say(look, "home.tourTitle", "Real screens from LoopVib.")}</h2><p className="muted">Real screens from the app — tap any one to jump to that feature.</p></div>
        <ThemedTour />
      </section>
      </On>
      {FEATURE_GROUPS.filter(g => g.slugs.some(s => !look?.hideFeatures?.includes(s))).map(g => (
        <section key={g.title} className="section section--tight" aria-labelledby={`g-${g.title}`}>
          <div className="container">
            <h2 id={`g-${g.title}`} style={{ fontSize: '1.5rem', marginBottom: 'var(--s-5)' }}>{g.title}</h2>
            {ring ? <ring.RingTiles items={g.slugs.filter(s => !look?.hideFeatures?.includes(s)).map(s => withText(look, featureBySlug(s)!))} />
              : <div className="grid grid--3">{g.slugs.filter(s => !look?.hideFeatures?.includes(s)).map(s => <FeatureCard key={s} f={withText(look, featureBySlug(s)!)} />)}</div>}
          </div>
        </section>
      ))}
      <CtaBand title="Find your side of LoopVib." body="One account for Glow, Hush, short videos, stories and local groups." primary={{ to: '/signup', label: 'Join the loop', id: 'features_get_started' }} secondary={{ to: '/safety', label: 'Safety & privacy', id: 'features_safety' }} />
    </>
  );
}

export function FeatureDetail() {
  const { slug = '' } = useParams();
  const look = useSiteLook(); const ring = useRingParts(ringOn(look)); const built = featureBySlug(slug); const f = built ? withText(look, built) : built;      // B30: staff's tagline/summary
  const studio = useStudio(ringOn(look) && slug === 'vibe-studio' && look?.live?.landingStudio === true);
  useSeo(f ? `/features/${f.slug}` : '/404');
  if (!f) return <Navigate to="/404" replace />;
  const related = f.related.filter(s => !pathHidden(look, `/features/${s}`)).map(featureBySlug).filter(Boolean);
  return (
    <>
      <Crumbs trail={[{ to: '/features', label: 'Features' }, { label: f.name }]} />
      <section className={`container page-hero ${f.visuals[0] || ring ? 'page-hero--split' : ''}`}>
        <div>
          <span className="eyebrow"><Icon name={f.icon} size={16} /> {f.name}</span>
          <h1>{f.tagline}</h1>
          <p className="lead"><Linked text={f.summary} skip={`/features/${f.slug}`} /></p>
          {f.soon ? <p className="fine"><Icon name="info" size={15} /> {f.name} is not on for everyone yet. If you don't see it in the app yet, it has not reached you.</p> : null}
          <p className="muted" style={{ marginTop: 'var(--s-4)' }}><strong>Who it's for:</strong> {f.whoFor}</p>
          <div className="btn-row">
            <CtaLink to="/signup" id={`feature_${f.slug}_get_started`} variant="prism">Join the loop</CtaLink>
            <CtaLink to="/features" id={`feature_${f.slug}_all`} variant="secondary">All features</CtaLink>
          </div>
        </div>
        {f.visuals[0] && <div style={{ display: 'grid', justifyItems: 'center' }}>
          <Visual v={f.visuals[0]} eager className="phone--sm" />
        </div>}
        {ring && !f.visuals[0] ? <div className="ring-pic"><ring.Scene slug={f.slug} eager /></div> : null}
      </section>
      {ring ? <ring.FeatureDemo key={f.slug} slug={f.slug} look={look} /> : null}
      {studio ? <studio.StudioParts look={look} /> : null}
      <ShortAnswer path={`/features/${f.slug}`} />
      {PROMO_PAGES.includes(f.slug) ? <WebPromo key={f.slug} page={f.slug} /> : null}

      <section className="section section--alt" aria-labelledby="how">
        <div className="container">
          <h2 id="how" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', marginBottom: 'var(--s-6)' }}>How it works</h2>
          <ol className={`steps ${f.steps.length >= 4 ? 'steps--4' : ''}`}>{f.steps.map(s => <li key={s}><p style={{ marginTop: 0, color: 'var(--ink)' }}>{s}</p></li>)}</ol>
        </div>
      </section>

      <section className="section" aria-labelledby="controls">
        <div className="container grid grid--2" style={{ alignItems: 'start' }}>
          <div>
            <h2 id="controls" style={{ fontSize: '1.6rem' }}>Your controls</h2>
            <ul className="checks">{f.controls.map(c => <li key={c}><Icon name="check" size={18} /><span>{c}</span></li>)}</ul>
          </div>
          <div className="stack">
            <h2 style={{ fontSize: '1.6rem' }}>Privacy & safety</h2>
            <p className="muted"><Linked text={f.safety} skip={`/features/${f.slug}`} /></p>
          </div>
        </div>
      </section>

      <Questions path={`/features/${f.slug}`} title={`Questions about ${f.name}`} />

      <section className="section section--alt" aria-labelledby="related">
        <div className="container">
          <h2 id="related" style={{ fontSize: '1.6rem', marginBottom: 'var(--s-5)' }}>Related features</h2>
          <div className="grid grid--3">{related.filter(r => !look?.hideFeatures?.includes(r!.slug)).map(r => <FeatureCard key={r!.slug} f={withText(look, r!)} />)}</div>
        </div>
      </section>
      {ringOn(look) ? <CtaBand title={say(look, 'home.joinTitle', 'Your people are one loop away.')} body={say(look, 'home.joinLead', 'One app for both sides of your social life. Come say hello.')} primary={{ to: '/signup', label: 'Join the loop', id: `feature_${f.slug}_end` }} /> : null}
    </>
  );
}

export const FEATURE_SLUGS = FEATURES.map(f => f.slug);
