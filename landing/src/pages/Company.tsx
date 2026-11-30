import { Link } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { CtaBand, CtaLink, Crumbs, Faq, Notice, ShotGallery, Visual } from '../components/ui';
import { DendoFamily, ProductCard } from '../components/DendoFamily';
import { COMPANY, DENDO_APPS, FOUNDER, MISSION } from '../content/company';
import { Linked } from '../components/Linked';
import { HELP_FAQ, HOME_FAQ } from '../content/faq';

const H2 = ({ id, children }: { id: string; children: React.ReactNode }) => <h2 id={id} style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginBottom: 'var(--s-6)' }}>{children}</h2>;

const SAFETY_GROUPS = [
  { icon: 'lock', title: 'Privacy controls', items: ['Private profile with Knocks (follow requests)', 'Choose who can message you', 'Show or hide your last-seen', 'Read receipts and typing on or off', 'Facets: different profile details for different audiences', 'Close-circle audiences for Blinks', 'Teen Space: stricter defaults for under-18 accounts', 'Accounts for people under 18 open only with verified consent of a parent'] },
  { icon: 'flag', title: 'Blocking & reporting', items: ['Block any account — they\'re removed from your Stream and search results', 'Report posts, comments, profiles and Hoods', 'Message requests keep strangers out of your inbox', 'Comment Guard: hide comments containing words you choose', 'Copyright reports for content that uses your work', 'Reports go to a moderation team with review tools'] },
  { icon: 'wellbeing', title: 'Wellbeing', items: ['See your daily time in the app', 'Daily time limit', 'Take-a-break reminders', 'Bedtime window', 'Quiet mode and a once-a-day digest'] },
  { icon: 'shield', title: 'Account security', items: ['Sign in with a one-time code to your phone or email — no password needed', 'Sign in on a new device with a rotating device code, or approve it from a device you trust', 'Two-step sign-in', 'Devices: see and sign out where you\'re signed in', 'Footprint: your account activity log', 'Standing: see if anything is affecting your account', 'New-device alerts'] },
  { icon: 'download', title: 'Your data', items: ['Glassview privacy dashboard showing what we hold about you', 'Download a copy of your data as a file (media files aren\'t included yet)', 'Delete your account, with a grace period to change your mind', 'Your consent records, kept and viewable'] },
  { icon: 'pin', title: 'Location', items: ['A place is only attached when you choose to tag one', 'Live location in Orbit is your choice and ends after the time you set'] },
];

export function Safety() {
  return (
    <>
      <Crumbs trail={[{ label: 'Safety' }]} />
      <section className="container page-hero page-hero--split">
        <div>
          <span className="eyebrow"><Icon name="shield" size={16} /> Safety, privacy & trust</span>
          <h1>You decide who sees you, and how VibeLoop fits into your day.</h1>
          <p className="lead">Privacy, safety and wellbeing controls are built into every part of VibeLoop — and they're always yours to change.</p>
        </div>
        <div style={{ display: 'grid', justifyItems: 'center' }}>
          <Visual v={{ mock: 'privacy', alt: 'Illustration of VibeLoop privacy settings' }} eager className="phone--sm" />
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="controls">
        <div className="container">
          <H2 id="controls">Your controls</H2>
          <div className="grid grid--3">
            {SAFETY_GROUPS.map(g => (
              <article key={g.title} className="card">
                <span className="card__icon"><Icon name={g.icon} size={22} /></span>
                <h3>{g.title}</h3>
                <ul className="checks" style={{ marginTop: 0 }}>{g.items.map(i => <li key={i}><Icon name="check" size={16} /><span className="small">{i}</span></li>)}</ul>
              </article>
            ))}
          </div>
        </div>
      </section>
      <section className="section" aria-labelledby="screens">
        <div className="container">
          <H2 id="screens">See the controls in the app</H2>
          <ShotGallery items={[
            { file: 'privacy-safety', title: 'Privacy & Safety', tag: 'Your rules', icon: 'shield', caption: 'Private account and Comment Guard.', to: '/features/glow' },
            { file: 'security', title: 'Login & security', tag: 'Protected', icon: 'lock', caption: 'Devices, activity and standing.', to: '/privacy' },
            { file: 'two-factor', title: 'Two-step sign-in', tag: '2FA', icon: 'lock', caption: 'A code on every new sign-in.', to: '/safety#controls' },
            { file: 'sos-lane', title: 'SOS Lane', tag: 'One tap', icon: 'alert', caption: 'Helplines 112, 1930 and 181.', to: '/help' },
            { file: 'hush-privacy', title: 'Hush privacy', tag: 'Ghost hours', icon: 'hush', caption: 'Control Whispers and last seen.', to: '/features/hush' },
            { file: 'hidden-vault', title: 'Hideaway', tag: 'PIN-locked', icon: 'vault', caption: 'Private chats, out of sight.', to: '/features/vault' },
            { file: 'wellbeing', title: 'Wellbeing', tag: 'Your time', icon: 'wellbeing', caption: 'Limits, breaks and bedtime.', to: '/features/wellbeing' },
            { file: 'notifications', title: 'Notifications', tag: 'Quiet hours', icon: 'bell', caption: 'Only the pings you want.', to: '/features/wellbeing' },
          ]} />
        </div>
      </section>

      <section className="section" aria-labelledby="enc">
        <div className="container container--narrow stack">
          <H2 id="enc">Security at VibeLoop</H2>
          <Notice tone="info" title="Staff access">VibeLoop's internal moderation tools are a separate, access-controlled system. They are not part of this website, and public accounts can't reach them.</Notice>
          <p className="muted">Nothing online is 100% secure, and we won't pretend otherwise. If you find a security problem, email <a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a> or use the <Link to="/contact?topic=safety">contact page</Link>.</p>
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="sos">
        <div className="container container--narrow stack">
          <H2 id="sos">If you're in danger</H2>
          <dl className="kv">
            <div><dt>Emergency (India)</dt><dd>Call <a href="tel:112">112</a></dd></div>
            <div><dt>Cyber crime helpline</dt><dd>Call <a href="tel:1930">1930</a></dd></div>
            <div><dt>Women helpline</dt><dd>Call <a href="tel:181">181</a></dd></div>
          </dl>
          <p className="muted">Inside the app, SOS Lane and Voiceup are in Help & Support.</p>
        </div>
      </section>
      <CtaBand title="Questions about safety?" body="Tell us what you're worried about, or report a problem." primary={{ to: '/contact?topic=safety', label: 'Contact us', id: 'safety_contact' }} secondary={{ to: '/privacy', label: 'Privacy', id: 'safety_privacy' }} />
    </>
  );
}

export function About() {
  return (
    <>
      <Crumbs trail={[{ label: 'About' }]} />
      <section className="container page-hero page-hero--split">
        <div>
          <span className="eyebrow">About</span>
          <h1>VibeLoop is a product of Dendo.</h1>
          <p className="lead">Dendo is a technology company from {COMPANY.home}, founded in {COMPANY.founded}. We build everyday apps for South India — food delivery, rides, parcels — and now VibeLoop, a social app for both sides of your life.</p>
        </div>
        <div style={{ display: 'grid', justifyItems: 'center' }}>
          <img src="/brands/proudly-from-dharmapuri.png" alt="Proudly from Dharmapuri" width={360} height={170} style={{ maxWidth: '100%', background: '#fff', borderRadius: 'var(--r-lg)', padding: 'var(--s-4)', border: '1px solid var(--line)' }} />
        </div>
      </section>

      <section className="section section--tight" aria-labelledby="mission">
        <div className="container">
          <div className="mission">
            <span className="eyebrow">Our mission</span>
            <p id="mission" className="mission__text">{MISSION}</p>
          </div>
        </div>
      </section>

      <section className="section section--alt" aria-labelledby="story">
        <div className="container grid grid--2" style={{ alignItems: 'start' }}>
          <div className="stack">
            <H2 id="story">The Dendo story</H2>
            <p className="muted">Dendo started at home: Dharmapuri was the first town Dendo served. It began with food delivery from local restaurants — <a className="inline-link" href="#apps">a customer app, an app for restaurant partners and an app for delivery partners</a>, all working together.</p>
            <p className="muted">Next came <a className="inline-link" href="#nxa">Nxa Ride</a>, bringing cabs, autos, bikes and EV rides — plus parcel delivery — into one app, with its own partner app for drivers.</p>
            <p className="muted">VibeLoop is the newest member of the family: a social app that helps people stay close to each other, keeping <Link className="inline-link" to="/features/glow">the public</Link> and <Link className="inline-link" to="/features/hush">the private</Link> apart.</p>
          </div>
          <ol className="timeline" aria-label="The Dendo family of apps">
            <li><h3>Dendo — food delivery</h3><p>Local restaurants, delivered. Built first for Dharmapuri.</p></li>
            <li><h3>Partner apps</h3><p>Dendo Restaurant Partner and Dendo Delivery Partner give restaurants and riders their own tools.</p></li>
            <li><h3>Nxa Ride</h3><p>Cabs, autos, bikes, EVs and parcels, with Nxa Ride Partner for drivers.</p></li>
            <li><h3>VibeLoop</h3><p>Glow, Hush, Loops and Hoods — Dendo's social app.</p></li>
          </ol>
        </div>
      </section>

      <section className="section" aria-labelledby="nxa">
        <div className="container grid grid--2" style={{ alignItems: 'center' }}>
          <div className="stack">
            <span className="eyebrow">Nxa Ride</span>
            <H2 id="nxa">Getting around, made simple.</H2>
            <p className="muted">Nxa Ride is Dendo's ride and parcel app. Riders book cabs, autos, bikes or electric vehicles and see an upfront fare estimate before they book. The same app sends parcels, packages and documents with real-time tracking.</p>
            <p className="muted">Drivers use Nxa Ride Partner: they choose their own hours, get ride requests in their city with one tap, and follow built-in navigation to every pickup and drop.</p>
          </div>
          <div className="grid">{DENDO_APPS.filter(a => a.id.startsWith('nxa')).map(a => <ProductCard key={a.id} app={a} />)}</div>
        </div>
      </section>

      <DendoFamily headingId="apps" title="Dendo food delivery" intro="Three apps that work together: one for customers, one for restaurants and one for delivery partners. All published by Dendo on the official stores." only={a => a.id.startsWith('dendo')} />

      <section className="section" aria-labelledby="next">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">Future & innovation</span>
            <H2 id="next">Where we're heading</H2>
          </div>
          <div className="grid grid--3">
            {[
              ['One family of everyday apps', 'Food, rides, parcels and now social — built to work for the same people, in the same towns.'],
              ['Built for more of India', 'Growing across metro, tier-2 and tier-3 cities in South India, starting from home.'],
              ['Cleaner journeys', 'Electric vehicles are already part of Nxa Ride, alongside cabs, autos and bikes.'],
              ['Your language, your network', 'Designing for Indian languages and for mobile networks that aren\'t always fast.'],
              ['Privacy by design', 'VibeLoop keeps public and private spaces apart, with controls for who sees what.'],
              ['Wellbeing built in', 'Daily limits, break reminders, bedtime and quiet mode in VibeLoop from day one.'],
            ].map(([h, p]) => <article key={h} className="card"><h3>{h}</h3><p>{p}</p></article>)}
          </div>
        </div>
      </section>

      {FOUNDER && (
        <>
          <section className="section section--night" aria-labelledby="founder">
            <div className="container founder">
              <div className="founder__card">
                {FOUNDER.photo
                  ? <img src={FOUNDER.photo} alt={`${FOUNDER.name}, ${FOUNDER.role}`} width={160} height={160} className="founder__photo" />
                  : <span className="founder__mono" aria-hidden="true">{FOUNDER.name.split(' ').map(w => w[0]).join('')}</span>}
                <p className="founder__name">{FOUNDER.name}</p>
                <p className="founder__role">{FOUNDER.role}</p>
                {FOUNDER.education.map(e => <p key={e} className="founder__edu"><Icon name="creator" size={15} /> {e}</p>)}
                <p className="founder__edu"><Icon name="spark" size={15} /> Founded Dendo in {COMPANY.founded}</p>
                <div className="founder__built">
                  <p className="founder__label">Products built</p>
                  <ul>{FOUNDER.built.map(([name, to]) => <li key={name}><Link to={to}>{name}</Link></li>)}</ul>
                </div>
              </div>
              <div className="stack">
                <span className="eyebrow">Meet the founder</span>
                <h2 id="founder" style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1 }}>{FOUNDER.headline}</h2>
                <p className="lead" style={{ color: '#d9d5f2' }}>{FOUNDER.intro}</p>
                <ol className="chapters">
                  {FOUNDER.chapters.map(c => (
                    <li key={c.title}><h3>{c.title}</h3><p><Linked text={c.body} /></p></li>
                  ))}
                </ol>
              </div>
            </div>
          </section>

          <section className="section" aria-labelledby="philosophy">
            <div className="container">
              <div className="section-head">
                <span className="eyebrow">Philosophy</span>
                <H2 id="philosophy">How we build at Dendo</H2>
                <p>Six principles that run through every Dendo product, from the first food order in Dharmapuri to VibeLoop.</p>
              </div>
              <ol className="principles">
                {FOUNDER.philosophy.map(p => <li key={p.title}><h3>{p.title}</h3><p>{p.body}</p></li>)}
              </ol>
            </div>
          </section>

          <section className="section section--alt" aria-labelledby="innovations">
            <div className="container">
              <div className="section-head">
                <span className="eyebrow">Innovations & features</span>
                <H2 id="innovations">What Dendo has built</H2>
                <p>Ideas that started as engineering choices and became features people use.</p>
              </div>
              <div className="grid grid--4">
                {FOUNDER.innovations.map(i => (
                  <Link key={i.title} to={i.to} className="card">
                    <h3>{i.title}</h3><p>{i.body}</p>
                    <span className="card__more" aria-hidden="true">Explore <Icon name="arrow" size={15} /></span>
                  </Link>
                ))}
              </div>
            </div>
          </section>
        </>
      )}

      <section className="section section--alt" aria-labelledby="org">
        <div className="container">
          <div className="section-head">
            <span className="eyebrow">At a glance</span>
            <H2 id="org">Organisation details</H2>
          </div>
          <div className="org">
            <dl className="org__facts">
              <div className="org__fact"><dt><span className="org__ic"><Icon name="store" size={20} /></span>Organisation</dt><dd>{COMPANY.name}</dd></div>
              <div className="org__fact"><dt><span className="org__ic"><Icon name="spark" size={20} /></span>Founded</dt><dd>{COMPANY.founded}<small>{COMPANY.home}</small></dd></div>
              <div className="org__fact"><dt><span className="org__ic"><Icon name="user" size={20} /></span>Founder</dt><dd><a href="#founder">Muniyappan Edumban</a><small>B.Tech · M.Tech</small></dd></div>
              <div className="org__fact"><dt><span className="org__ic"><Icon name="mail" size={20} /></span>Email</dt><dd><a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a><small>Support, partnerships and press</small></dd></div>
            </dl>
            <div className="org__products">
              <p className="org__label">Products</p>
              <ul>
                <li><Link to="/" className="org__prod"><img src="/vibeloop-mark.svg" alt="" width={40} height={40} /><span><b>VibeLoop</b><small>Social</small></span></Link></li>
                {DENDO_APPS.map(a => (
                  <li key={a.id}><Link to={`/products/${a.id}`} className="org__prod"><img src={a.logo} alt="" width={40} height={40} style={{ background: a.logoBg }} /><span><b>{a.name}</b><small>{a.kind}</small></span></Link></li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}

export function Help() {
  return (
    <>
      <Crumbs trail={[{ label: 'Help' }]} />
      <section className="container page-hero">
        <span className="eyebrow"><Icon name="help" size={16} /> Help</span>
        <h1>How can we help?</h1>
        <p className="lead">Quick answers below. If you don't find what you need, get in touch.</p>
        <div className="btn-row"><CtaLink to="/contact?topic=support" id="help_contact" variant="primary">Contact support</CtaLink></div>
      </section>
      <section className="section section--alt" aria-labelledby="topics">
        <div className="container">
          <H2 id="topics">Browse help topics</H2>
          <div className="grid grid--3">
            {[
              ['/features/hush', 'hush', 'Messages & calls', 'Message requests, voice notes, calls and chat privacy.'],
              ['/features/glow', 'glow', 'Posting & discovery', 'Drops, Roam, comments and who can see your posts.'],
              ['/safety', 'shield', 'Safety & privacy', 'Blocking, reporting, privacy settings and your data.'],
              ['/features/wellbeing', 'wellbeing', 'Wellbeing', 'Limits, breaks, bedtime and quiet mode.'],
              ['/creators', 'creator', 'Creators', 'Looplab, creator profiles, collabs, vouches and insights.'],
              ['/features/hoods', 'hoods', 'Communities', 'Creating, joining and moderating Hoods.'],
              ['/features/blinks', 'blinks', 'Blinks & Moods', 'Disappearing moments, close-circle audiences, Glints and Squad updates.'],
              ['/features/vibe-studio', 'studio', 'Creating posts', 'Vibeworks, Vibe Lenses, captions, #tags, @mentions and drafts.'],
              ['/features/personas', 'persona', 'Facets & profile', 'Public, inner-circle and work faces, private profile and Knocks (follow requests).'],
              ['/features/vault', 'vault', 'Vault', 'Your private keep inside Hush — only you can see it.'],
              ['/features/echo', 'echo', 'Echo voice reactions', 'React to a Drop with a 10-second voice clip.'],
              ['/features/feed-dial', 'dial', 'Streamdial', 'Turn parts of your Glow Stream up or down.'],
              ['/safety#controls', 'lock', 'Account & security', 'Two-step sign-in, your devices, account activity and account standing.'],
              ['/privacy', 'download', 'Your data', 'Download your data, delete your account and how we handle information.'],
              ['/products', 'store', 'Other Dendo apps', 'Help with Dendo food delivery, Nxa Ride and the partner apps.'],
            ].map(([to, icon, h, p]) => (
              <Link key={to} to={to} className="card"><span className="card__icon"><Icon name={icon} size={22} /></span><h3>{h}</h3><p>{p}</p><span className="card__more" aria-hidden="true">Open <Icon name="arrow" size={15} /></span></Link>
            ))}
          </div>
        </div>
      </section>
      <section className="section" aria-labelledby="hfaq">
        <div className="container container--narrow">
          <H2 id="hfaq">Frequently asked questions</H2>
          <Faq items={[...HOME_FAQ, ...HELP_FAQ]} />
        </div>
      </section>
    </>
  );
}
