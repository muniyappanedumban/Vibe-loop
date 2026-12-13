import { Link } from 'react-router-dom';
import { On } from '../lib/siteLook';
import { Icon } from '../components/Icon';
import { CtaBand, CtaLink, Crumbs, Faq, Notice, ShotGallery } from '../components/ui';
import { ProductCard } from '../components/ProductCard';
import { StoreBadges } from '../components/StoreBadges';
import { COMPANY, OTHER_APPS, MISSION } from '../content/company';
import { HELP_FAQ, HOME_FAQ } from '../content/faq';
import { say, useSiteLook } from '../lib/siteLook';

const H2 = ({ id, children }: { id: string; children: React.ReactNode }) => <h2 id={id} style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginBottom: 'var(--s-6)' }}>{children}</h2>;

const SAFETY_GROUPS = [
  { icon: 'lock', title: 'Privacy controls', items: ['Private profile with Knocks (follow requests)', 'Choose who can message you', 'Show or hide your last-seen', 'Read receipts and typing on or off', 'Facets: different profile details for different audiences', 'Close-circle audiences for Blinks', 'For adults only: you must be 18 or older to create an account'] },
  { icon: 'flag', title: 'Blocking & reporting', items: ['Block any account — they\'re removed from your Stream and search results', 'Report posts, people and messages, with a Child safety option in Voiceup', 'Message requests keep strangers out of your inbox', 'Comment Guard: hide comments containing words you choose', 'Copyright reports for content that uses your work', 'Reports go to a moderation team with review tools'] },
  { icon: 'wellbeing', title: 'Wellbeing', items: ['See your daily time in the app', 'Daily time limit', 'Take-a-break reminders', 'Bedtime window', 'Quiet mode and a once-a-day digest'] },
  { icon: 'shield', title: 'Account security', items: ['Sign in with a one-time code to your phone or email — no password needed', 'Sign in on a new device with a rotating device code, or approve it from a device you trust', 'Two-step sign-in', 'Devices: see and sign out where you\'re signed in', 'Footprint: your account activity log', 'Standing: see if anything is affecting your account', 'New-device alerts'] },
  { icon: 'download', title: 'Your data', items: ['Glassview privacy dashboard showing what we hold about you', 'Download a copy of your data as a file (media files aren\'t included yet)', 'Delete your account, with a grace period to change your mind', 'Your consent records, kept and viewable'] },
  { icon: 'pin', title: 'Location', items: ['A place is only attached when you choose to tag one', 'Live location in Orbit is your choice and ends after the time you set'] },
];

export function Safety() {
  const look = useSiteLook();      // B30
  return (
    <>
      <Crumbs trail={[{ label: 'Safety' }]} />
      <section className="container page-hero">
        <div>
          <span className="eyebrow"><Icon name="shield" size={16} /> Safety, privacy & trust</span>
          <h1>{say(look, "company.privacyTitle", "You decide who sees you, and how VibeLoop fits into your day.")}</h1>
          <p className="lead">Privacy, safety and wellbeing controls are built into every part of VibeLoop — and they're always yours to change.</p>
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
            { file: 'security', title: 'Guardrail', tag: 'Protected', icon: 'lock', caption: 'Devices, activity and standing.', to: '/privacy' },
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
          <p className="muted">Inside the app, SOS Lane and Report something are in Helpdesk.</p>
        </div>
      </section>
      <CtaBand title="Questions about safety?" body="Tell us what you're worried about, or report a problem." primary={{ to: '/contact?topic=safety', label: 'Contact us', id: 'safety_contact' }} secondary={{ to: '/privacy', label: 'Privacy', id: 'safety_privacy' }} />
    </>
  );
}

export function About() {
  const look = useSiteLook();      // B30
  return (
    <>
      <Crumbs trail={[{ label: 'About' }]} />
      <section className="container page-hero page-hero--split">
        <div>
          <span className="eyebrow">About</span>
          <h1>{say(look, "company.aboutTitle", "VibeLoop is crafted in Dharmapuri.")}</h1>
          <p className="lead">We are a team from {COMPANY.home}, building since {COMPANY.founded}: everyday apps for South India — rides, parcels — and now VibeLoop, a social app for both sides of your life.</p>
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
        <div className="container container--narrow">
          <div className="stack">
            <H2 id="story">Our story</H2>
            <p className="muted">It started at home, in Dharmapuri, with apps that bring a whole town's everyday services together — first food delivery, then rides.</p>
            <p className="muted">Next came <a className="inline-link" href="#nxa">Nxa Ride</a>, bringing cabs, autos, bikes and EV rides — plus parcel delivery — into one app, with its own partner app for drivers.</p>
            <p className="muted">VibeLoop is the newest: a social app that helps people stay close to each other, keeping <Link className="inline-link" to="/features/glow">the public</Link> and <Link className="inline-link" to="/features/hush">the private</Link> apart.</p>
          </div>
        </div>
      </section>

      <On part="otherApps">
      <section className="section" aria-labelledby="nxa">
        <div className="container grid grid--2" style={{ alignItems: 'center' }}>
          <div className="stack">
            <span className="eyebrow">Nxa Ride</span>
            <H2 id="nxa">Getting around, made simple.</H2>
            <p className="muted">Nxa Ride is our ride and parcel app. Riders book cabs, autos, bikes or electric vehicles and see an upfront fare estimate before they book. The same app sends parcels, packages and documents with real-time tracking.</p>
            <p className="muted">Drivers use Nxa Ride Partner: they choose their own hours, get ride requests in their city with one tap, and follow built-in navigation to every pickup and drop.</p>
          </div>
          <div className="grid">{OTHER_APPS.filter(a => a.id.startsWith('nxa')).map(a => <ProductCard key={a.id} app={a} />)}</div>
        </div>
      </section>
      </On>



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
              <div className="org__fact"><dt><span className="org__ic"><Icon name="mail" size={20} /></span>Email</dt><dd><a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a><small>Support, partnerships and press</small></dd></div>
            </dl>
            <div className="org__products">
              <p className="org__label">Products</p>
              <ul>
                <li><Link to="/" className="org__prod"><img src="/vibeloop-mark.svg" alt="" width={40} height={40} /><span><b>VibeLoop</b><small>Social</small></span></Link></li>
                {OTHER_APPS.map(a => (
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
  const look = useSiteLook();      // B30
  return (
    <>
      <Crumbs trail={[{ label: 'Help' }]} />
      <section className="container page-hero">
        <span className="eyebrow"><Icon name="help" size={16} /> Help</span>
        <h1>{say(look, "company.helpTitle", "How can we help?")}</h1>
        <p className="lead">Quick answers below. If you don't find what you need, get in touch.</p>
        <div className="btn-row"><CtaLink to="/contact?topic=support" id="help_contact" variant="primary">Contact support</CtaLink></div>
      </section>
      <section className="section" aria-labelledby="start">
        <div className="container">
          <H2 id="start">New here? Start in four steps</H2>
          <ol className="steps">
            {[['Create your account', 'Sign up with your phone number and email, then pick your @ID.', '/signup'], ['Set your privacy', 'Choose who can message you and who sees your posts.', '/safety#controls'], ['Find your people', 'Search by exact @ID, or join a Hood for your town or interest.', '/features/hoods'], ['Post or stay quiet', 'Share a Drop on Glow, or keep it to a Hush chat.', '/features']].map(([h, p, to]) => (
              <li key={h}><h3>{h}</h3><p>{p}</p><Link className="inline-link" to={to}>Show me</Link></li>
            ))}
          </ol>
        </div>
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
              ['/features/vault', 'vault', 'Vault', 'Your private keep inside Hush. Other members can’t see it.'],
              ['/features/echo', 'echo', 'Echo voice reactions', 'React to a Drop with a 10-second voice clip.'],
              ['/features/feed-dial', 'dial', 'Streamdial', 'Turn parts of your Glow Stream up or down.'],
              ['/safety#controls', 'lock', 'Account & security', 'Two-step sign-in, your devices, account activity and account standing.'],
              ['/privacy', 'download', 'Your data', 'Download your data, delete your account and how we handle information.'],
              ['/features/travel', 'pin', 'Travel guide & Vibe Map', 'Area guides, real places, official links and day plans.'],
              ['/advertisers', 'megaphone', 'Glow Adworks', 'Campaigns, audiences, ad rules and billing for advertisers.'],
              ['/business', 'store', 'Business accounts', 'Set up a business profile and manage your team.'],
              ['/help#get-the-app', 'download', 'Get the app', 'Where to download VibeLoop for Android and iPhone.'],
              ['/products', 'store', 'Our other apps', 'Help with Nxa Ride and Nxa Ride Partner.'],
            ].map(([to, icon, h, p]) => (
              <Link key={to} to={to} className="card"><span className="card__icon"><Icon name={icon} size={22} /></span><h3>{h}</h3><p>{p}</p><span className="card__more" aria-hidden="true">Open <Icon name="arrow" size={15} /></span></Link>
            ))}
          </div>
        </div>
      </section>
      <section className="section section--night" aria-labelledby="get-the-app">
        <div className="container container--narrow">
          <H2 id="get-the-app">Get the app</H2>
          <StoreBadges night />
        </div>
      </section>
      <On part="faq">
      <section className="section" aria-labelledby="hfaq">
        <div className="container container--narrow">
          <H2 id="hfaq">Frequently asked questions</H2>
          <Faq items={[...HOME_FAQ, ...HELP_FAQ]} />
        </div>
      </section>
      </On>
    </>
  );
}
