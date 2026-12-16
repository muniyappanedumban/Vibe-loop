import { Icon } from '../components/Icon';
import { On, pathHidden, payShown, sectionOff, useSiteLook, useSiteOpen } from '../lib/siteLook';
import { skyShot } from '../lib/skyShots';
import { config } from '../config';
import { CtaBand, CtaLink, Crumbs, Faq, ShotGallery, Visual, SiteLink } from '../components/ui';

type Item = { icon: string; title: string; body: string; to?: string };
function ItemGrid({ items: all }: { items: Item[] }) {
  const look = useSiteLook(); const items = all.filter(i => !i.to || !pathHidden(look, i.to));
  return (
    <div className="grid grid--3">
      {items.map(i => {
        const inner = <><span className="card__icon"><Icon name={i.icon} size={22} /></span><h3>{i.title}</h3><p>{i.body}</p>{i.to && <span className="card__more" aria-hidden="true">Learn more <Icon name="arrow" size={15} /></span>}</>;
        return i.to ? <SiteLink key={i.title} to={i.to} className="card">{inner}</SiteLink> : <article key={i.title} className="card">{inner}</article>;
      })}
    </div>
  );
}
export const H2 = ({ id, children }: { id: string; children: React.ReactNode }) => <h2 id={id} style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginBottom: 'var(--s-6)' }}>{children}</h2>;

export function Creators() {
  return (
    <>
      <Crumbs trail={[{ label: 'Creators' }]} />
      <section className="container page-hero page-hero--split">
        <div>
          <span className="eyebrow"><Icon name="creator" size={16} /> For creators</span>
          <h1>Make it, test it, then let it glow.</h1>
          <p className="lead">LoopVib gives creators a place to try ideas with a small group before publishing, a profile that shows their best work, and easy ways to collaborate with other creators.</p>
          <div className="btn-row">
            <CtaLink to="/signup?role=creator" id="creators_signup" variant="prism">Join as a creator</CtaLink>
            <CtaLink to="/features/loops" id="creators_loops" variant="secondary">See drafts</CtaLink>
          </div>
        </div>
        <div style={{ display: 'grid', justifyItems: 'center' }}>
          <Visual v={{ src: '/screens/new-loop.jpg', alt: 'Starting a new test in LoopVib: title, opening hook, template, group size and minimum score' }} eager className="phone--sm" />
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="ct">
        <div className="container">
          <H2 id="ct">Your creator toolkit</H2>
          <ItemGrid items={[
            { icon: 'loops', title: 'Drafts', body: 'Share a draft with a few people you pick, read their reactions and a score, then release, rework or archive it.', to: '/features/loops' },
            { icon: 'user', title: 'Profile that works for you', body: 'Your posts, a cover image, pinned posts and Facets that show the right side of you to each audience.', to: '/features/personas' },
            { icon: 'people', title: 'Collabs and vouches', body: 'Tag collaborators on a post and collect vouches from people you\'ve worked with.', to: '/features/glow' },
            { icon: 'studio', title: 'Create', body: 'Camera, Vibe Lenses, captions with #tags and @mentions, and drafts to finish later.', to: '/features/vibe-studio' },
            { icon: 'dial', title: 'Statsight insights', body: 'See how your posts and videos are landing with your audience.', to: '/features/loops' },
            { icon: 'echo', title: 'Voice replies', body: 'Hear your audience — fans can react to your posts with short voice clips.', to: '/features/echo' },
          ]} />
        </div>
      </section>
      <section className="section" aria-labelledby="cscreens">
        <div className="container">
          <H2 id="cscreens">A creator's day in LoopVib</H2>
          <ShotGallery items={[
            { file: 'create-studio', title: '1. Make it', tag: 'Vibe Lenses', icon: 'studio', caption: 'Shoot, add a lens, caption.', to: '/features/vibe-studio' },
            { file: 'new-loop', title: '2. Test it', tag: 'Score', icon: 'loops', caption: 'A small group reacts first.', to: '/features/loops' },
            { file: 'drift', title: '3. Get discovered', tag: 'Find', icon: 'glow', caption: 'Released to Glow and Find.', to: '/features/glow' },
            { file: 'vibemoji', title: '4. Feel the reaction', tag: '1,000 VibeMoji', icon: 'moods', caption: 'Reactions, emoji and voice replies.', to: '/features/echo' },
          ]} />
        </div>
      </section>

      <section className="section section--alt" aria-labelledby="promise">
        <div className="container container--narrow stack">
          <H2 id="promise">Our promise to creators</H2>
          <p className="muted">You own what you make. Your test audiences are yours to choose. And we will never sell you a promise of reach, followers or income — how a post does depends on your audience, not on a guarantee from us.</p>
        </div>
      </section>
      <On part="faq">
      <section className="section" aria-labelledby="cfaq">
        <div className="container container--narrow">
          <H2 id="cfaq">Creator questions</H2>
          <Faq items={[
            { q: 'Do I need a special account to be a creator?', a: <p>No. Every LoopVib account can post, use drafts and collaborate.</p> },
            { q: 'Who sees a draft I\'m testing?', a: <p>Only the people you invite. It isn't public until you release it.</p> },
            { q: 'Can I keep my work life separate?', a: <p>Yes — use Facets to show a work face to people on your work list and a different face to everyone else.</p> },
          ]} />
        </div>
      </section>
      </On>
      <CtaBand title="Start making on LoopVib." body="Create your account, then open drafts." primary={{ to: '/signup?role=creator', label: 'Join as a creator', id: 'creators_cta' }} secondary={{ to: '/contact?topic=creators', label: 'Talk to us', id: 'creators_contact' }} />
    </>
  );
}

export function Business() {
  const look = useSiteLook();
  return (
    <>
      <Crumbs trail={[{ label: 'Business' }]} />
      <section className="container page-hero page-hero--split">
        <div>
        <span className="eyebrow"><Icon name="store" size={16} /> For businesses</span>
        <h1>Meet your customers where they already hang out.</h1>
        <p className="lead">Local shops, studios, venues and brands can use LoopVib to share what they do, build a community in a <SiteLink to="/features/hoods" className="inline-link">local group</SiteLink> and work with <SiteLink to="/creators" className="inline-link">creators</SiteLink>. Our partnerships team will help you get set up.</p>
        <div className="btn-row">
          <CtaLink to="/contact?topic=business" id="business_contact" variant="prism">Talk to our team</CtaLink>
          <CtaLink to="/features/hoods" id="business_hoods" variant="secondary">See local groups</CtaLink>
        </div>
        </div>
        <div style={{ display: 'grid', justifyItems: 'center' }}>
          <Visual v={{ src: '/screens/new-hood.jpg', alt: 'Starting a local group in LoopVib: name, about and open or secret' }} eager className="phone--sm" />
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="bhow">
        <div className="container">
          <H2 id="bhow">How businesses use LoopVib</H2>
          <ItemGrid items={[
            { icon: 'glow', title: 'Show up in Glow', body: 'Share posts about your products, services and moments so people can discover you in Find.', to: '/features/glow' },
            { icon: 'hoods', title: 'Build a local group', body: 'Give regulars a community with topic rooms, a notice board for announcements and your own house rules.', to: '/features/hoods' },
            { icon: 'people', title: 'Work with creators', body: 'Collaborate with creators on posts and videos, with both names on the work.', to: '/creators' },
            { icon: 'loops', title: 'Test before you launch', body: 'Use drafts to get reactions from a small group before a campaign goes public.', to: '/features/loops' },
            { icon: 'persona', title: 'Keep work and personal apart', body: 'Use Facets so customers see your work face and friends see the rest.', to: '/features/personas' },
            { icon: 'megaphone', title: 'Advertise with Ads Manager', body: payShown(look, 'ad_topup') ? 'Set up a business account in the app, fund an ad wallet and promote your posts — with GST invoices and lead forms.' : 'Set up a business account in the app, plan campaigns and collect leads with your own forms.', to: '/advertisers' },
            { icon: 'spark', title: 'Festival posters', body: 'Make Diwali, Pongal, Onam or Eid offers and event invitations on your own photos with Festcraft.', to: '/features/festcraft' },
          ]} />
        </div>
      </section>
      <section className="section" aria-labelledby="bscreens">
        <div className="container">
          <H2 id="bscreens">Set up in minutes</H2>
          <ShotGallery items={[
            { file: 'new-hood', title: 'Start your local group', tag: 'Community', icon: 'hoods', caption: 'Open or secret, your rules.', to: '/features/hoods' },
            { file: 'create-studio', title: 'Share your first post', tag: 'Posts', icon: 'studio', caption: 'Photos, videos and polls.', to: '/features/vibe-studio' },
            { file: 'new-loop', title: 'Test a campaign', tag: 'Drafts', icon: 'loops', caption: 'Feedback before launch.', to: '/features/loops' },
            { file: 'drift', title: 'Get discovered', tag: 'Find', icon: 'glow', caption: 'Found through #tags and local groups.', to: '/features/glow' },
          ]} />
        </div>
      </section>

      <CtaBand title="Let's grow together." body="Tell us about your business and what you want to achieve." primary={{ to: '/contact?topic=business', label: 'Contact our team', id: 'business_cta' }} secondary={{ to: '/advertisers', label: 'Advertising', id: 'business_ads' }} />
    </>
  );
}

export function Advertisers() {
  const look = useSiteLook(); const sky = look?.skyline === true;   // R190: the Skyline desktop pictures while the website's Skyline is on
  const adsOpen = useSiteOpen('adsPortal'); const adsUrl = adsOpen && !sectionOff(look, 'adsWeb') ? config.adsManagerUrl : '';   // the button goes when the admin closes that website
  return (
    <>
      <Crumbs trail={[{ label: 'Advertisers' }]} />
      <section className="container page-hero">
        <span className="eyebrow"><Icon name="megaphone" size={16} /> Vibe Ads</span>
        <h1>Advertising that respects the people you reach.</h1>
        <p className="lead">Run ads yourself with the LoopVib <strong>Ads Manager</strong> inside the app: set up a business account, get verified and plan campaigns — with clear rules about where ads appear and who they reach.</p>
        <div className="btn-row">
          {adsUrl ? <a className="btn btn--prism" href={adsUrl} data-track="ads_open_web">Open Ads Manager on the web</a> : null}
          <CtaLink to="/contact?topic=advertising" id="ads_contact" variant={adsUrl ? 'secondary' : 'prism'}>Talk to our ads team</CtaLink>
        </div>
      </section>
      <On part="adsWeb">
      <section className="section" aria-labelledby="aweb">
        <div className="container">
          <H2 id="aweb">Ads Manager on the web</H2>
          <p className="lead">The same Ads Manager as in the app, on a bigger screen — for shop owners, creators and agencies who plan campaigns at a desk.</p>
          <div className="grid grid--3">
            {[
              ['One LoopVib account', 'Sign in with the LoopVib account you already use. There is no separate advertiser password, and two-step sign-in works here too.'],
              ['Campaigns end to end', 'Draft, pick a post or your profile, choose an objective, audience (state, district, PIN code, language, interests) and budget in ₹, then submit for review.'],
              ...(payShown(look, 'ad_topup') ? [['Prepaid ad wallet', 'Top up in rupees through a licensed payment provider. The wallet is credited only after the provider confirms the payment — never on a screenshot.']] : []),
              ['Leads and app installs', 'Consent-based lead forms with a receipt for the person who answers, and app-install campaigns that count an install only when it is verified.'],
              ['GST invoices', 'Add your GSTIN for tax invoices with input credit. Monthly statements and invoices stay in Billing.'],
              ['Teams and agencies', 'Invite colleagues with roles, switch between the businesses you manage, and keep each client separate.'],
            ].map(([h, p]) => <article key={h} className="card"><h3><Icon name="megaphone" size={18} /> {h}</h3><p>{p}</p></article>)}
          </div>
          <div className="grid grid--2" style={{ marginTop: 'var(--s-6)' }}>
            {[
              ['ads-web-create', 'Create: ad campaign, post to Glow, app installs or a lead form'],
              ...(payShown(look, 'ad_topup') ? [['ads-web-billing', 'Billing: prepaid ₹ wallet, GSTIN and tax invoices']] : []),
            ].map(([f, cap]) => (
              <figure key={f} className="card" style={{ padding: 0, overflow: 'hidden', margin: 0 }}>
                <picture><source srcSet={skyShot(`/screens/${f}.jpg`, sky).replace(/\.jpg$/, '.webp')} type="image/webp" /><img src={skyShot(`/screens/${f}.jpg`, sky)} alt={`Ads Manager on the web — ${cap}`} loading="lazy" width={1366} height={860} style={{ width: '100%', height: 'auto', display: 'block' }} /></picture>
                <figcaption className="muted" style={{ padding: 'var(--s-3) var(--s-4)' }}>{cap}</figcaption>
              </figure>))}
          </div>
          <p className="muted" style={{ marginTop: 'var(--s-4)' }}>Screens from Ads Manager on the web. Payments there run in test mode until LoopVib switches on live payments.</p>
        </div>
      </section>
      </On>
      <section className="section section--alt" aria-labelledby="arules">
        <div className="container">
          <H2 id="arules">Our advertising rules</H2>
          <div className="grid grid--2">
            {[
              ['No ads in private spaces', 'No ads inside Hush conversations or calls, and none in Hideaway.'],
              ['No targeting of minors', 'Ads are never targeted at people under 18.'],
              ['No sensitive-category targeting', 'No targeting by health, religion, caste, sexuality, political views or other sensitive traits.'],
              ['Every campaign reviewed', 'Campaigns are reviewed before they run, and any ad that breaks the rules is removed.'],
              ['Clearly labelled', 'Ads are always marked as ads.'],
              ['Honest reporting', 'You pay only for what you approve, and reports are based on real delivery data.'],
            ].map(([h, p]) => <article key={h} className="card"><h3><Icon name="shield" size={18} /> {h}</h3><p>{p}</p></article>)}
          </div>
          <p className="muted" style={{ marginTop: 'var(--s-5)' }}>Private spaces stay private: read about <SiteLink to="/features/hush" className="inline-link">Hush</SiteLink>, <SiteLink to="/features/vault" className="inline-link">Hideaway</SiteLink> and our <SiteLink to="/safety" className="inline-link">safety controls</SiteLink>. Running a local business? See <SiteLink to="/business" className="inline-link">LoopVib for business</SiteLink>.</p>
        </div>
      </section>
      <section className="section" aria-labelledby="ajourney">
        <div className="container">
          <H2 id="ajourney">How it works</H2>
          <ol className="steps steps--4">
            <li><h3>Set up your business</h3><p>Create a business account in Ads Manager and start verification — you can draft campaigns while it's reviewed.</p></li>
            <li><h3>Set your budget</h3><p>{payShown(look, 'ad_topup') ? 'Ads are paid from an ad wallet. You can add money once you\'re verified. Billing keeps your spend limit and invoices.' : 'Choose how much a campaign may use and for how many days. Billing keeps your spend limit and invoices.'}</p></li>
            <li><h3>Build a campaign</h3><p>Pick a post to promote, choose an objective and an audience within our rules — adults-only where required.</p></li>
            <li><h3>Review, run, measure</h3><p>Campaigns are reviewed before they run. Track delivery and collect Leads from your lead forms.</p></li>
          </ol>
        </div>
      </section>
    </>
  );
}
