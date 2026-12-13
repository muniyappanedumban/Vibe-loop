import { useEffect } from 'react';
import { Icon } from '../components/Icon';
import { config } from '../config';
import { CtaLink, Crumbs } from '../components/ui';

/* LoopVib for Enterprise. Shown only while the admin has both switches on (enterprise, entRequestForm): see EnterpriseGate in App.tsx.
   The request form lives on the Ads Manager website (#/enterprise) and needs sign-in, so there is no open form here. */

const H2 = ({ id, children }: { id: string; children: React.ReactNode }) => <h2 id={id} style={{ fontSize: 'var(--fs-h2)', letterSpacing: 'var(--track-tight)', lineHeight: 1.1, marginBottom: 'var(--s-5)' }}>{children}</h2>;

/** Where the request form is; empty when this build has no Ads Manager website address. */
export const requestFormUrl = (adsManagerUrl: string) => (adsManagerUrl ? `${adsManagerUrl.replace(/#.*$/, '')}#/enterprise` : '');

export const ENTERPRISE_POINTS: [string, string][] = [
  ['Many brands, many branches', 'One company panel holds every brand and branch, so each outlet does not need its own account.'],
  ['People with set roles', 'Invite your team and give each person a role. A person who asks for a spend is never the one who approves it.'],
  ['Campaigns by brand, branch or area', 'Plan one campaign across branches and read the report by brand, branch or zone. Every campaign is reviewed like any other ad.'],
  ['Spending limits', 'A new company starts with a spending limit of ₹0. Our finance team sets the limit with you before anything can be spent.'],
  ['One bill, split by brand', 'Payments are made as one order and shown brand by brand, with a monthly invoice.'],
  ['The same ad rules', 'No ads in private spaces, no targeting of people under 18, and every ad clearly marked as an ad.'],
];

export function Enterprise() {
  useEffect(() => { const was = document.title; document.title = 'LoopVib for Enterprise'; return () => { document.title = was; }; }, []);
  const form = requestFormUrl(config.adsManagerUrl);
  return (
    <>
      <Crumbs trail={[{ label: 'Enterprise' }]} />
      <section className="container page-hero">
        <span className="eyebrow"><Icon name="megaphone" size={16} /> LoopVib for Enterprise</span>
        <h1>One panel for a company with many brands and branches.</h1>
        <p className="lead">For food chains, retail groups, travel companies and other businesses in India that run ads for many outlets. Send a request, our team reviews it, and your company panel opens in the Ads Manager.</p>
        <div className="btn-row">
          {form ? <a className="btn btn--prism" href={form} data-track="ent_request">Request company setup</a> : null}
          <CtaLink to="/contact?topic=advertising" id="ent_contact" variant={form ? 'secondary' : 'prism'}>Talk to our ads team</CtaLink>
        </div>
        {form ? <p className="muted" style={{ marginTop: 'var(--s-3)' }}>The request form opens on the Ads Manager website and asks you to sign in first.</p> : null}
      </section>
      <section className="section" aria-labelledby="ewhat">
        <div className="container">
          <H2 id="ewhat">What a company panel gives you</H2>
          <div className="grid grid--3">
            {ENTERPRISE_POINTS.map(([h, p]) => <article key={h} className="card"><h3><Icon name="shield" size={18} /> {h}</h3><p>{p}</p></article>)}
          </div>
        </div>
      </section>
      <section className="section section--alt" aria-labelledby="ehow">
        <div className="container">
          <H2 id="ehow">How to start</H2>
          <ol className="steps steps--4">
            <li><h3>Sign in</h3><p>Use your own account on the Ads Manager website. Company accounts are for adults.</p></li>
            <li><h3>Send the request</h3><p>Tell us the company name, the kind of business, and how many brands and branches you have. A GSTIN is optional.</p></li>
            <li><h3>We review it</h3><p>Our team approves it, asks for more details, or declines with a note. You can see the status where you sent it.</p></li>
            <li><h3>Your panel opens</h3><p>Add brands, branches and people. Spending starts only after a limit is set for your company.</p></li>
          </ol>
          <p className="muted" style={{ marginTop: 'var(--s-4)' }}>You can send up to three requests a day. Payments run in test mode until live payments are switched on.</p>
        </div>
      </section>
    </>
  );
}
