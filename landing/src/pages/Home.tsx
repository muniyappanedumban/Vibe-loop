import { Fragment, useEffect, useState, type ReactNode } from 'react';
import { Linked } from '../components/Linked';
import { Link } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { ArrowLink, CtaBand, CtaLink, tileStyle } from '../components/ui';
import { AppPhone } from '../components/ThemedTour';
import { ShortAnswer } from '../components/Answers';
import { MapGraphic } from '../components/MapGraphic';
import { StoreBadges, storeState } from '../components/StoreBadges';
import { LearnRouteSection } from '../components/LearnRouteSection';
import { WebPromo } from '../components/WebPromo';
import { FEATURE_GROUPS, featureBySlug, type Feature } from '../content/features';
import { homeParts, On, ringOn, say, sectionOff, useSiteLook, withText } from '../lib/siteLook';
import { MADE_IN } from '../content/company';
import { SiteFestival } from '../components/SiteFestival';
import { SiteTagline } from '../components/SiteTagline';
import { WatchStrip } from '../components/WatchStrip';
import { SiteAd } from '../components/SiteAd';
import { SiteFaq } from '../content/faq';
import { LIVE_LANGUAGES } from '../content/languages';
import { LangPicker, PeopleCount } from '../components/SiteExtras';

type Ring = typeof import('../components/RingHome');
/** The new look's first screen and demos (landingRing, OFF): fetched only while it is on. Until they are here, or if they don't come, the present first screen stays. */
function useRing(on: boolean): Ring | null {
  const [ring, setRing] = useState<Ring | null>(null);
  useEffect(() => { let live = true; if (on) import('../components/RingHome').then(m => { if (live) setRing(m); }).catch(() => { delete document.documentElement.dataset.ring; }); return () => { live = false; }; }, [on]);
  return on ? ring : null;
}

function Spotlight({ f, tint, eyebrow, title, lead, points, cta }: { f: Feature; tint: string; eyebrow: string; title: string; lead: string; points: string[]; cta: { to: string; label: string } }) {
  const id = `spot-${f.slug}`;
  return (
    <article className="words__part" style={{ ['--spot-tint' as string]: tint }} aria-labelledby={id}>
      <span className="eyebrow"><Icon name={f.icon} size={16} /> {eyebrow}</span>
      <h3 id={id}>{title}</h3>
      <p><Linked text={lead} skip={`/features/${f.slug}`} /></p>
      <ul className="checks">{points.map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}</ul>
      <div className="btn-row"><CtaLink to={cta.to} id={`home_spot_${f.slug}`} variant="secondary">{cta.label} <Icon name="arrow" size={16} /></CtaLink></div>
    </article>
  );
}

/** Every part by what it is for, small enough to see them all. A part that isn't open to everyone yet carries a mark, explained once below. */
export function PartPanels({ look, h: H = 'h3' }: { look: ReturnType<typeof useSiteLook>; h?: 'h2' | 'h3' }) {
  const groups = FEATURE_GROUPS.map(g => ({ title: g.title, parts: g.slugs.filter(s => !look?.hideFeatures?.includes(s)).map(s => withText(look, featureBySlug(s)!)) })).filter(g => g.parts.length);
  return <>
    <div className="parts">{groups.map(g => <section key={g.title} className="parts__panel" aria-label={g.title}><H>{g.title}</H><ul>{g.parts.map(f => <li key={f.slug}>
      <Link to={`/features/${f.slug}`} className="parts__link"><span className="card__icon" style={tileStyle(f.tile)}><Icon name={f.icon} size={18} /></span><span><strong>{f.name}{f.soon ? <span className="parts__soon">Not for everyone yet</span> : null}</strong><span>{f.tagline}</span></span></Link></li>)}</ul></section>)}</div>
    {groups.some(g => g.parts.some(f => f.soon)) ? <p className="fine" style={{ marginTop: 'var(--s-4)' }}>"Not for everyone yet" means: it works today, but only for some people. If you don't see it in the app, it is not on for you.</p> : null}
  </>;
}

export default function Home() {
  const look = useSiteLook();      // B30: staff's words (admin Websites → landing text), else the text as built
  const glow = featureBySlug('glow')!, hush = featureBySlug('hush')!, loops = featureBySlug('loops')!, hoods = featureBySlug('hoods')!, raji = featureBySlug('raji')!, myDay = featureBySlug('my-day')!;
  // The main parts: beside each other, or one at a time behind tabs in the new look.
  const spots: { off: string; f: Feature; show: ReactNode }[] = [
    { off: 'glow', f: glow, show: <Spotlight f={glow} tint="rgb(43 217 168 / 0.25)" eyebrow="Glow" title={say(look, "home.glowTitle", "Be seen \u2014 on your terms.")}
      lead={say(look, "home.glowLead", "Glow is the public side of LoopVib. Post photos, short videos, thoughts and polls, then open Find to discover creators, tags and local groups you'd never have stumbled on.")}
      points={['Posts: photos, short videos, thoughts and polls', 'Find: a discovery grid with search and #tags', 'Private profiles with follow requests', 'You choose who can comment']} cta={{ to: '/features/glow', label: 'Explore Glow' }} /> },
    { off: 'hush', f: hush, show: <Spotlight f={hush} tint="rgb(15 95 110 / 0.25)" eyebrow="Hush" title={say(look, "home.hushTitle", "The quiet side, for the people who matter.")}
      lead={say(look, "home.hushLead", "Hush has its own space and its own tab bar. Chat one-to-one or in groups, send voice notes and files, and call friends \u2014 without your followers in the room.")}
      points={['Message requests keep strangers out of your inbox', 'Voice notes, photos, video, files and polls', '1:1 voice and video calls', 'Read receipts, typing and chat lock — your choice']} cta={{ to: '/features/hush', label: 'Explore Hush' }} /> },
    { off: 'glow', f: loops, show: <Spotlight f={loops} tint="rgb(91 76 245 / 0.22)" eyebrow="Videos & Create" title={say(look, "home.loopsTitle", "Try it small before you go big.")}
      lead={say(look, "home.loopsLead", "Drafts lets you share a draft with a small, private group, see their reactions and a score, then release it when it's ready. The video feed is where short videos live.")}
      points={['Invite a small group to react to a draft', 'See reactions and a score', 'Release, rework or archive', 'Lenses, captions and drafts in Create']} cta={{ to: '/features/loops', label: 'Explore videos' }} /> },
    { off: 'hush', f: hoods, show: <Spotlight f={hoods} tint="rgb(255 194 61 / 0.25)" eyebrow="Local groups" title={say(look, "home.hoodsTitle", "Your crowd, with house rules.")}
      lead={say(look, "home.hoodsLead", "Start a local group for your club, your city or your obsession. Talk in topic rooms, pin notices to the board, and set house rules everyone accepts before joining.")}
      points={['Open or secret local groups, with invite codes', 'Topic rooms and a notice board', 'Owner and moderator roles', 'Approve new members if you want to']} cta={{ to: '/features/hoods', label: 'Explore local groups' }} /> },
    { off: 'raji', f: raji, show: <Spotlight f={raji} tint="rgb(47 107 255 / 0.25)" eyebrow="RAJI" title={say(look, "home.rajiTitle", "Your personal agent, 24/7.")}
      lead={say(look, "home.rajiLead", "Ask by typing or speaking. RAJI sets reminders, helps you write, translates and finds the right page. It is not on for everyone yet.")}
      points={['Asks before it sends, posts or pays, unless you made a rule', 'Indian languages, and mixed ones like Hinglish', 'See and delete everything it remembers', 'Switch it on or off for yourself at any time']} cta={{ to: '/features/raji', label: 'Meet RAJI' }} /> },
    { off: 'myDay', f: myDay, show: <Spotlight f={myDay} tint="rgb(34 185 140 / 0.25)" eyebrow="My Day" title={say(look, "home.myDayTitle", "Move, eat, rest. One calm page.")}
      lead={say(look, "home.myDayLead", "Walks, food, water, habits and reminders together. It is not on for everyone yet.")}
      points={['Your health notes stay on your phone', 'Your place is read only between Start and Stop', 'No ads on any My Day page', 'Delete all of it in one tap']} cta={{ to: '/features/my-day', label: 'See My Day' }} /> },
  ];
  const ring = useRing(ringOn(look));
  // The parts below the first screen by name: staff order and hide them (admin Websites → Parts of the home page; lib/siteLook.ts homeParts).
  const part: Record<string, ReactNode> = {
    inside: <>
      {/* E. Ecosystem */}
      <section className="section" aria-labelledby="eco-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Inside LoopVib</span>
            <h2 id="eco-title">{say(look, "home.ecoTitle", "One loop. Every side of you.")}</h2>
            <p>Each part of LoopVib does one job well, and they work together — share a Glow post into a Hush chat, or take a local group conversation private.</p>
          </div>
          <PartPanels look={look} />
        </div>
      </section>
    </>,
    main: <>
      {/* F–I. The main parts in words; the screens are on the Features page */}
      <section className="section section--alt" aria-labelledby="parts-title"><div className="container">
      <div className="section-head"><span className="eyebrow">The main parts</span><h2 id="parts-title">{say(look, "home.partsTitle", "What you can do with LoopVib.")}</h2></div>
      {ring ? <ring.RingTabs tabs={spots.filter(x => !sectionOff(look, x.off)).map(x => ({ key: x.f.slug, name: x.f.name, show: x.show }))} />
        : <div className="words">{spots.map(x => <On key={x.f.slug} part={x.off}><>{x.show}</></On>)}</div>}
      </div></section>
    </>,
    who: <>
      {/* J–L. Creators, business, advertisers */}
      <section className="section" aria-labelledby="who-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Beyond the scroll</span>
            <h2 id="who-title">{say(look, "home.whoTitle", "For makers, local businesses and brands.")}</h2>
            <p>Whether you create, run a business or advertise, there's a place for you on LoopVib.</p>
          </div>
          <div className="grid grid--3">
            <On part="glow">
            <article className="card">
              <div className="card__top"><span className="card__icon"><Icon name="creator" size={22} /></span></div>
              <h3>Creators</h3>
              <p>Test ideas in drafts, build a profile that shows your best work, collaborate with other creators and collect vouches.</p>
              <ArrowLink to="/creators">Explore creator tools</ArrowLink>
            </article>
            </On>
            <article className="card">
              <div className="card__top"><span className="card__icon" style={{ ['--tile' as string]: '#ffc23d', ['--tile-ink' as string]: '#0a0a0f' }}><Icon name="store" size={22} /></span></div>
              <h3>Businesses</h3>
              <p>Share what you do in Glow, build a local group for your regulars and team up with creators. Our partnerships team will help you start.</p>
              <ArrowLink to="/business">For businesses</ArrowLink>
            </article>
            <On part="ads">
            <article className="card">
              <div className="card__top"><span className="card__icon" style={{ ['--tile' as string]: '#3d30e0' }}><Icon name="megaphone" size={22} /></span></div>
              <h3>Advertisers</h3>
              <p>Every campaign reviewed, no targeting of minors or sensitive categories, and no ads in private chats, calls or Vault.</p>
              <ArrowLink to="/advertisers">Learn about advertising</ArrowLink>
            </article>
            </On>
          </div>
        </div>
      </section>
    </>,
    safety: <>
      {/* M. Safety */}
      <section className="section section--night" aria-labelledby="safety-title">
        <div className="container">
          <div>
            <span className="eyebrow"><Icon name="shield" size={16} /> Safety, privacy & wellbeing</span>
            <h2 id="safety-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>{(ring ? say(look, 'home.safetyTitle', 'You keep the last word.') : say(look, "home.safetyTitle", "Your rules, built in \u2014 not bolted on."))}</h2>
            <ul className="checks">
              {['A Glassview privacy dashboard that shows exactly what we hold about you', 'Private profile, who-can-message-you and last-seen controls', 'Block and report from any profile, post or chat', 'Daily limits, break reminders, bedtime and quiet mode', 'Two-step sign-in and a list of your signed-in devices', 'Download your data or delete your account (with a grace period)', 'Location is only attached when you tag a place yourself'].map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}
            </ul>
            <div className="btn-row" style={{ marginTop: 'var(--s-6)' }}><CtaLink to="/safety" id="home_safety" variant="ghost-night">Explore safety and privacy <Icon name="arrow" size={16} /></CtaLink></div>
          </div>
        </div>
      </section>
    </>,
    travel: <>
      {/* Travel guide */}
      <section className="section section--alt" aria-labelledby="travel-title">
        <div className="container spot">
          <div className="spot__media spot__media--map"><MapGraphic /></div>
          <div>
            <span className="eyebrow"><Icon name="pin" size={16} /> Travel guide</span>
            <h2 id="travel-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>{say(look, "home.travelTitle", "Plan the trip where your people already are.")}</h2>
            <p className="lead">{say(look, "home.travelLead", "Pick a place in India and LoopVib shows the practical facts: an area guide, real places, and a day plan ordered by distance.")}</p>
            <ul className="checks">
              {['An area guide with current alerts for the place', 'Real places, with a card for each one', 'Official links for tickets and permits, never a made-up price or rating', 'Day plans ordered by distance from the middle of the area', 'Travel never reads your phone\'s location: you pick the place'].map(t => <li key={t}><Icon name="check" size={18} /><span>{t}</span></li>)}
            </ul>
            <p className="fine"><Icon name="info" size={15} /> Travel is being switched on area by area in India.</p>
            <div className="btn-row" style={{ marginTop: 'var(--s-5)' }}><CtaLink to="/features/travel" id="home_travel" variant="primary">Explore the Travel guide <Icon name="arrow" size={16} /></CtaLink></div>
          </div>
        </div>
      </section>
    </>,
    ads: <>
      {/* Ads Manager */}
      <On part="adsApp">
      <section className="section" aria-labelledby="adworks-title">
        <div className="container">
          <div className="section-head section-head--center">
            <span className="eyebrow"><Icon name="megaphone" size={16} /> Ads Manager</span>
            <h2 id="adworks-title">{say(look, "home.adsTitle", "Reach the right town, not the whole country.")}</h2>
            <p>{say(look, "home.adsLead", "Ads Manager is where a business advertises on LoopVib. Create a campaign, choose who should see it and follow the rules everyone can read.")}</p>
          </div>
          <div className="grid grid--3">
            {([['Create', 'A sponsored post, an app install campaign or a lead form.'], ['Choose who sees it', 'Audiences built only from what people chose to share.'], ['Clear rules', 'What is never allowed is written down for every advertiser.']] as const).map(([h, p]) => <article key={h} className="card"><h3>{h}</h3><p>{p}</p></article>)}
          </div>
          <div className="btn-row btn-row--center"><CtaLink to="/advertisers" id="home_adworks" variant="primary">Advertise on LoopVib <Icon name="arrow" size={16} /></CtaLink><CtaLink to="/business" id="home_business" variant="secondary">For businesses</CtaLink></div>
        </div>
      </section>
      </On>
    </>,
    learn: <>
      <LearnRouteSection />
    </>,
    offers: <>
      <WebPromo />
      <WebPromo page="local" title="Made in Dharmapuri" />
    </>,
    how: <>
      {/* N. How it works */}
      <section className="section" aria-labelledby="how-title">
        <div className="container">
          <div className="section-head section-head--center">
            <span className="eyebrow">How it works</span>
            <h2 id="how-title">{say(look, "home.howTitle", "From hello to your first loop.")}</h2>
            <p>You can read everything on this site without an account.</p>
          </div>
          <ol className="steps steps--4">
            <li><h3>Create an account</h3><p>Pick your name and a unique @ID.</p></li>
            <li><h3>Set your audience</h3><p>Choose a public or private profile, who can message you, and your Facets.</p></li>
            <li><h3>Find your people</h3><p>Follow creators in Glow, add friends to your group, join local groups.</p></li>
            <li><h3>Create and connect</h3><p>Share posts and stories, test videos, and keep the private stuff in Hush.</p></li>
          </ol>
        </div>
      </section>
    </>,
    values: <>
      {/* O. Built around (no testimonials exist yet, so none are shown) */}
      <section className="section section--alt" aria-labelledby="values-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Built around</span>
            <h2 id="values-title">{say(look, "home.valuesTitle", "Promises we design around.")}</h2>
          </div>
          <div className="grid grid--3">
            {[
              ['Public and private, kept apart', 'Glow and Hush are separate spaces with separate controls, so what you post publicly and what you say privately each stay in their own place.'],
              ['Made in India, for India', 'Crafted in Dharmapuri, Tamil Nadu, for Indian users and Indian networks.'],
              ['Your time matters', 'Wellbeing tools are built in, not bolted on: limits, breaks, bedtime and quiet mode.'],
            ].map(([h, p]) => <article className="card" key={h}><h3>{h}</h3><p>{p}</p></article>)}
          </div>
        </div>
      </section>
    </>,
    lang: <>
      {/* Languages (R100: English only until a language is native-reviewed) */}
      <section className="section" aria-labelledby="lang-title">
        <div className="container container--narrow">
          <div>
            <span className="eyebrow"><Icon name="globe" size={16} /> Your language</span>
            <h2 id="lang-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>{say(look, "home.langTitle", "Made for India, in English.")}</h2>
            <p className="lead" style={{ marginTop: 'var(--s-4)' }}>{say(look, "home.langLead", "LoopVib is in English. Posts you make offline send themselves when you're back online.")}</p>
            {/* R100 (owner, 2 Dec): English only for launch; a language is listed here only once it is reviewed by a native speaker and switched on. */}
            <ul className="lang-chips" aria-label="App languages">
              {LIVE_LANGUAGES.map(([l, code]) => <li key={code} lang={code}>{l}</li>)}
            </ul>
            <LangPicker look={look} />
            <PeopleCount look={look} />
          </div>
        </div>
      </section>
    </>,
    faq: <>
      {/* P. FAQ */}
      <section className="section" aria-labelledby="faq-title">
        <div className="container container--narrow">
          <div className="section-head">
            <span className="eyebrow">FAQ</span>
            <h2 id="faq-title">{(ring ? say(look, 'home.faqTitle', 'Good to know') : say(look, "home.faqTitle", "Still curious?"))}</h2>
          </div>
          <SiteFaq look={look} page="home" />
          <p className="muted" style={{ marginTop: 'var(--s-5)' }}>More in the <Link to="/help">help centre</Link>.</p>
        </div>
      </section>
    </>,
    get: <>
      {/* Get the app */}
      <section className="section section--night" aria-labelledby="get-title">
        <div className="container getapp">
          <div>
            <span className="eyebrow"><Icon name="download" size={16} /> Get the app</span>
            <h2 id="get-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>{say(look, "home.getTitle", "LoopVib for Android and iPhone.")}</h2>
            <p className="lead" style={{ color: '#d9d5f2' }}>{say(look, "home.getLead", "One account opens Glow and Hush, in Light, Dark or Glass.")}</p>
            <StoreBadges night />
          </div>
        </div>
      </section>
    </>,
    join: <>
      {/* Q. Final CTA */}
      <CtaBand title={(ring ? say(look, 'home.joinTitle', 'Your people are one loop away.') : say(look, "home.joinTitle", "Your loop is waiting."))} body={say(look, "home.joinLead", "One app for both sides of your social life. Come say hello.")}
        primary={{ to: '/signup', label: 'Join the loop', id: 'final_get_started' }} secondary={{ to: '/features', label: "See what's inside", id: 'final_explore' }} />
    </>,
  };
  return (
    <>
      {/* C. Hero */}
      {ring ? <ring.RingHero look={look} /> :
      <section className="hero" aria-labelledby="hero-title">
        <svg className="orbit" viewBox="0 0 520 520" aria-hidden="true">
          <circle cx="200" cy="260" r="150" stroke="rgb(124 108 255 / 0.5)" />
          <circle cx="320" cy="260" r="150" stroke="rgb(43 217 168 / 0.35)" />
          <circle cx="410" cy="150" r="10" fill="#ffb21e" stroke="none" />
        </svg>
        <div className="container hero__inner">
          <div>
            <span className="pill"><span className="pill__dot" aria-hidden="true" /> {MADE_IN}</span>
            <SiteFestival />
            <SiteTagline />
            <h1 id="hero-title">{look?.texts?.["home.heroTitle"] || <><span className="h1-line">Post loud.</span> <span className="h1-line">Talk quiet.</span> <span className="h1-line prism-text">Stay in the loop.</span></>}</h1>
            <p className="lead">{say(look, "home.heroLead", "LoopVib puts both sides of your social life in one app: Glow, where you show up for everyone, and Hush, where you talk to the few who matter. Short videos, stories and local groups fill in the rest \u2014 built India-first.")}</p>
            <div className="btn-row">
              <CtaLink to="/signup" id="hero_get_started" variant="prism">Join the loop</CtaLink>
              <CtaLink to="/features" id="hero_explore" variant="ghost-night">See what's inside</CtaLink>
              <a className="btn btn--ghost-night" href={storeState(look).play} rel="noopener" target="_blank">Get the Android app</a>
            </div>
          </div>
          <div>
            <div className="phones">
              <AppPhone file="hush-privacy" look="dark" alt="Hush privacy settings in LoopVib, Dark look: who can message you, last seen and read receipts" />
              <AppPhone file="make" look="light" alt="The New post screen in LoopVib, Light look: a post, a Thought or a story" eager />
              <AppPhone file="my-day" look="glass" alt="My Day in LoopVib, Glass look: walks, food and water, habits and reminders" />
            </div>
            <p className="phones-caption">Real screens, in the Dark, Light and Glass looks.</p>
          </div>
        </div>
      </section>}
      {ring ? <ring.RingDemos look={look} /> : null}

      <ShortAnswer path="/" />
      <WatchStrip />
      <SiteAd />

      {homeParts(look).map(k => <Fragment key={k}>{part[k]}</Fragment>)}
    </>
  );
}
