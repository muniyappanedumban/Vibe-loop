import { Linked } from '../components/Linked';
import { Link } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { ArrowLink, CtaBand, CtaLink, Faq, FeatureCard, Visual } from '../components/ui';
import { DendoFamily } from '../components/DendoFamily';
import { ScreenTour } from '../components/ScreenTour';
import { ECOSYSTEM, featureBySlug, type Feature } from '../content/features';
import { HOME_FAQ } from '../content/faq';
import { LIVE_LANGUAGES } from '../content/languages';

const shot = (file: string, alt: string) => ({ src: `/screens/${file}.jpg`, alt });

const VALUES = [
  { icon: 'glow', label: 'Show up as you are' },
  { icon: 'hush', label: 'Keep your people close' },
  { icon: 'hoods', label: 'Find your crowd' },
  { icon: 'studio', label: 'Make something' },
  { icon: 'shield', label: 'Set your own limits' },
];

function Spotlight({ f, flip, tint, eyebrow, title, lead, points, cta }: {
  f: Feature; flip?: boolean; tint: string; eyebrow: string; title: string; lead: string; points: string[]; cta: { to: string; label: string };
}) {
  const id = `spot-${f.slug}`;
  return (
    <section className={`section ${flip ? 'section--alt' : ''}`} aria-labelledby={id}>
      <div className={`container spot ${flip ? 'spot--flip' : ''}`}>
        <div className="spot__media" style={{ ['--spot-tint' as string]: tint }}>
          {f.visuals.slice(0, 2).map(v => <Visual key={v.alt} v={v} />)}
        </div>
        <div>
          <span className="eyebrow"><Icon name={f.icon} size={16} /> {eyebrow}</span>
          <h2 id={id}>{title}</h2>
          <p className="lead"><Linked text={lead} skip={`/features/${f.slug}`} /></p>
          <ul className="checks">{points.map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}</ul>
          <div className="btn-row"><CtaLink to={cta.to} id={`home_spot_${f.slug}`} variant="secondary">{cta.label} <Icon name="arrow" size={16} /></CtaLink></div>
        </div>
      </div>
    </section>
  );
}

export default function Home() {
  const glow = featureBySlug('glow')!, hush = featureBySlug('hush')!, loops = featureBySlug('loops')!, hoods = featureBySlug('hoods')!;
  return (
    <>
      {/* C. Hero */}
      <section className="hero" aria-labelledby="hero-title">
        <svg className="orbit" viewBox="0 0 520 520" aria-hidden="true">
          <circle cx="200" cy="260" r="150" stroke="rgb(124 108 255 / 0.5)" />
          <circle cx="320" cy="260" r="150" stroke="rgb(43 217 168 / 0.35)" />
          <circle cx="410" cy="150" r="10" fill="#d4ff3f" stroke="none" />
        </svg>
        <div className="container hero__inner">
          <div>
            <span className="pill"><span className="pill__dot" aria-hidden="true" /> A product of Dendo · crafted in Dharmapuri, Tamil Nadu</span>
            <h1 id="hero-title"><span className="h1-line">Post loud.</span> <span className="h1-line">Talk quiet.</span> <span className="h1-line prism-text">Stay in the loop.</span></h1>
            <p className="lead">VibeLoop puts both sides of your social life in one app: Glow, where you show up for everyone, and Hush, where you talk to the few who matter. Loops, Blinks and Hoods fill in the rest — built India-first.</p>
            <div className="btn-row">
              <CtaLink to="/signup" id="hero_get_started" variant="prism">Join the loop</CtaLink>
              <CtaLink to="/features" id="hero_explore" variant="ghost-night">See what's inside</CtaLink>
            </div>
          </div>
          <div>
            <div className="phones">
              <Visual v={{ mock: 'hush', alt: 'Illustration of Hush, VibeLoop\'s private chats' }} />
              <Visual v={shot('onboarding', 'The Glow welcome screen in VibeLoop: Share your world. Let it glow.')} eager />
              <Visual v={{ mock: 'loops', alt: 'Illustration of Looplab with Loop Score rings' }} />
            </div>
          </div>
        </div>
      </section>

      {/* D. Value strip */}
      <section className="values" aria-label="What VibeLoop is for">
        <div className="container">
          <ul>{VALUES.map(v => <li key={v.label}><Icon name={v.icon} size={22} />{v.label}</li>)}</ul>
        </div>
      </section>

      {/* E. Ecosystem */}
      <section className="section" aria-labelledby="eco-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Inside VibeLoop</span>
            <h2 id="eco-title">One loop. Every side of you.</h2>
            <p>Each part of VibeLoop does one job well, and they work together — share a Glow post into a Hush chat, or take a Hood conversation private. Every card shows where that part stands today.</p>
          </div>
          <div className="grid grid--3">
            {ECOSYSTEM.map(s => <FeatureCard key={s} f={featureBySlug(s)!} />)}
          </div>
        </div>
      </section>

      {/* Inside the app: moving strip of real screens */}
      <section className="section section--alt" aria-labelledby="tour-title">
        <div className="container">
          <div className="section-head section-head--center">
            <span className="eyebrow">Inside the app</span>
            <h2 id="tour-title">Real screens from VibeLoop.</h2>
            <p>Hover or tap any screen to learn more.</p>
          </div>
        </div>
        <ScreenTour />
      </section>

      {/* F–I. Spotlights */}
      <Spotlight f={glow} tint="rgb(43 217 168 / 0.25)" eyebrow="Glow" title="Be seen — on your terms."
        lead="Glow is the public side of VibeLoop. Post photos, short videos, thoughts and polls, then browse Roam to find creators, tags and Hoods you'd never have stumbled on."
        points={['Drops: photos, short videos, thoughts and polls', 'Roam: a discovery grid with search and #tags', 'Private profiles with Knocks (follow requests)', 'You choose who can comment']} cta={{ to: '/features/glow', label: 'Explore Glow' }} />

      <Spotlight f={hush} flip tint="rgb(15 95 110 / 0.25)" eyebrow="Hush" title="The quiet side, for the people who matter."
        lead="Hush has its own space and its own tab bar. Chat one-to-one or in groups, send voice notes and files, and call friends — without your Fans in the room."
        points={['Message requests keep strangers out of your inbox', 'Voice notes, photos, video, files and polls', '1:1 voice and video calls', 'Read receipts, typing and chat lock — your choice']} cta={{ to: '/features/hush', label: 'Explore Hush' }} />

      <Spotlight f={loops} tint="rgb(91 76 245 / 0.22)" eyebrow="Loops & Vibeworks" title="Try it small before you go big."
        lead="Looplab lets you share a draft with a small, private group, see their reactions and a Loop Score, then release it when it's ready. Flicks is where short videos live."
        points={['Invite a small group to react to a draft', 'See reactions and a Loop Score', 'Release, rework or archive', 'Lenses, captions and drafts in Vibeworks']} cta={{ to: '/features/loops', label: 'Explore Loops' }} />

      <Spotlight f={hoods} flip tint="rgb(255 194 61 / 0.25)" eyebrow="Hoods" title="Your crowd, with house rules."
        lead="Start a Hood for your club, your city or your obsession. Talk in topic rooms, pin notices to the board, and set house rules everyone accepts before joining."
        points={['Open or secret Hoods, with invite codes', 'Topic rooms and a notice board', 'Owner and moderator roles', 'Approve new members if you want to']} cta={{ to: '/features/hoods', label: 'Explore Hoods' }} />

      {/* J–L. Creators, business, advertisers */}
      <section className="section" aria-labelledby="who-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Beyond the scroll</span>
            <h2 id="who-title">For makers, local businesses and brands.</h2>
            <p>Whether you create, run a business or advertise, there's a place for you on VibeLoop.</p>
          </div>
          <div className="grid grid--3">
            <article className="card">
              <div className="card__top"><span className="card__icon"><Icon name="creator" size={22} /></span></div>
              <h3>Creators</h3>
              <p>Test ideas in Looplab, build a profile that shows your best work, collaborate with other creators and collect vouches.</p>
              <ArrowLink to="/creators">Explore creator tools</ArrowLink>
            </article>
            <article className="card">
              <div className="card__top"><span className="card__icon" style={{ ['--tile' as string]: '#ffc23d', ['--tile-ink' as string]: '#0a0a0f' }}><Icon name="store" size={22} /></span></div>
              <h3>Businesses</h3>
              <p>Share what you do in Glow, build a Hood for your regulars and team up with creators. Our partnerships team will help you start.</p>
              <ArrowLink to="/business">For businesses</ArrowLink>
            </article>
            <article className="card">
              <div className="card__top"><span className="card__icon" style={{ ['--tile' as string]: '#3d30e0' }}><Icon name="megaphone" size={22} /></span></div>
              <h3>Advertisers</h3>
              <p>Every campaign reviewed, no targeting of minors or sensitive categories, and no ads in private chats, calls or Vault.</p>
              <ArrowLink to="/advertisers">Learn about advertising</ArrowLink>
            </article>
          </div>
        </div>
      </section>

      {/* M. Safety */}
      <section className="section section--night" aria-labelledby="safety-title">
        <div className="container spot">
          <div className="spot__media" style={{ ['--spot-tint' as string]: 'rgb(34 185 140 / 0.25)' }}>
            <Visual v={{ mock: 'privacy', alt: 'Illustration of VibeLoop privacy settings' }} />
            <Visual v={shot('wellbeing', 'The Wellbeing screen in VibeLoop with daily limit, break reminders and bedtime')} />
          </div>
          <div>
            <span className="eyebrow"><Icon name="shield" size={16} /> Safety, privacy & wellbeing</span>
            <h2 id="safety-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>Your rules, built in — not bolted on.</h2>
            <ul className="checks">
              {['A Glassview privacy dashboard that shows exactly what we hold about you', 'Private profile, who-can-message-you and last-seen controls', 'Block and report from any profile, post or chat', 'Daily limits, break reminders, bedtime and quiet mode', 'Two-step sign-in and a list of your signed-in devices', 'Download your data or delete your account (with a grace period)', 'Location is only attached when you tag a place yourself'].map(p => <li key={p}><Icon name="check" size={18} /><span>{p}</span></li>)}
            </ul>
            <div className="btn-row" style={{ marginTop: 'var(--s-6)' }}><CtaLink to="/safety" id="home_safety" variant="ghost-night">Explore safety and privacy <Icon name="arrow" size={16} /></CtaLink></div>
          </div>
        </div>
      </section>

      {/* N. How it works */}
      <section className="section" aria-labelledby="how-title">
        <div className="container">
          <div className="section-head section-head--center">
            <span className="eyebrow">How it works</span>
            <h2 id="how-title">From hello to your first loop.</h2>
            <p>You can read everything on this site without an account.</p>
          </div>
          <ol className="steps steps--4">
            <li><h3>Create an account</h3><p>Pick your name and a unique @ID.</p></li>
            <li><h3>Set your audience</h3><p>Choose a public or private profile, who can message you, and your Facets.</p></li>
            <li><h3>Find your people</h3><p>Follow creators in Glow, add friends to your Squad, join Hoods.</p></li>
            <li><h3>Create and connect</h3><p>Post Drops and Blinks, test Loops, and keep the private stuff in Hush.</p></li>
          </ol>
        </div>
      </section>

      {/* O. Built around (no testimonials exist yet, so none are shown) */}
      <section className="section section--alt" aria-labelledby="values-title">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Built around</span>
            <h2 id="values-title">Promises we design around.</h2>
          </div>
          <div className="grid grid--3">
            {[
              ['Public and private, kept apart', 'Glow and Hush are separate spaces with separate controls, so what you post publicly and what you say privately each stay in their own place.'],
              ['Made in India, for India', 'Crafted in Dharmapuri, Tamil Nadu, for Indian users, Indian networks and, over time, more Indian languages.'],
              ['Your time matters', 'Wellbeing tools are built in, not bolted on: limits, breaks, bedtime and quiet mode.'],
            ].map(([h, p]) => <article className="card" key={h}><h3>{h}</h3><p>{p}</p></article>)}
          </div>
        </div>
      </section>

      {/* Languages (R100: English only until a language is native-reviewed) */}
      <section className="section" aria-labelledby="lang-title">
        <div className="container spot">
          <div className="spot__media" style={{ ['--spot-tint' as string]: 'rgb(15 95 110 / 0.25)' }}>
            <Visual v={shot('outbox', 'The VibeLoop Outbox: posts made offline wait here and send themselves when you are back online')} />
          </div>
          <div>
            <span className="eyebrow"><Icon name="globe" size={16} /> Your language</span>
            <h2 id="lang-title" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginTop: 'var(--s-3)' }}>Made for India. English first.</h2>
            <p className="lead" style={{ marginTop: 'var(--s-4)' }}>VibeLoop starts in English. Indian languages come one at a time, each switched on only after a native speaker has reviewed it — never machine translation alone. VibeLoop is designed for Indian users and for everyday mobile networks — anything you create offline waits in your Outbox and sends itself when you're back online.</p>
            {/* R100 (owner, 2 Dec): English only for launch; a language is listed here only once it is reviewed by a native speaker and switched on. */}
            <ul className="lang-chips" aria-label="App languages">
              {LIVE_LANGUAGES.map(([l, code]) => <li key={code} lang={code}>{l}</li>)}
            </ul>
          </div>
        </div>
      </section>

      <DendoFamily />

      {/* P. FAQ */}
      <section className="section" aria-labelledby="faq-title">
        <div className="container container--narrow">
          <div className="section-head">
            <span className="eyebrow">FAQ</span>
            <h2 id="faq-title">Still curious?</h2>
          </div>
          <Faq items={HOME_FAQ} />
          <p className="muted" style={{ marginTop: 'var(--s-5)' }}>More in the <Link to="/help">help centre</Link>.</p>
        </div>
      </section>

      {/* Q. Final CTA */}
      <CtaBand title="Your loop is waiting." body="One app for both sides of your social life. Come say hello."
        primary={{ to: '/signup', label: 'Join the loop', id: 'final_get_started' }} secondary={{ to: '/features', label: "See what's inside", id: 'final_explore' }} />
    </>
  );
}
