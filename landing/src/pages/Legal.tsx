import { useSiteLook } from '../lib/siteLook';
import { SupportMail } from '../components/SupportMail';
import { useBusinessName, useCompany } from '../lib/businessName';
import { usePublishedPolicy } from '../lib/legalPolicy';
import { FeaturePrivacy } from '../components/FeaturePrivacy';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Crumbs } from '../components/ui';
import { COMPANY, GRIEVANCE } from '../content/company';
import { analyticsAvailable, getConsent, setConsent, type Consent } from '../lib/analytics';

export const LEGAL_UPDATED = '3 December 2026';   // covers the R138/R123 sections (LoopVib ID, Emergency info, Verification documents)   // DRAFT of #389: the owner (with legal advice) approves the words; set the date of publishing

function LegalShell({ title, crumb, intro, updated = LEGAL_UPDATED, children }: { title: string; crumb: string; intro: string; updated?: string; children: React.ReactNode }) {
  return (
    <>
      <Crumbs trail={[{ label: crumb }]} />
      <section className="container page-hero" style={{ paddingBottom: 'var(--section-y)' }}>
        <span className="eyebrow">Legal</span>
        <h1>{title}</h1>
        <p className="caption" style={{ marginTop: 'var(--s-3)' }}>Last updated: {updated}</p>
        <p className="lead">{intro}</p>
        <div className="prose" style={{ marginTop: 'var(--s-6)' }}>{children}</div>
      </section>
    </>
  );
}

function GrievanceBlock() {
  const COMPANY_LEGAL = useBusinessName(); const co = useCompany(); const email = co.officerEmail || co.supportEmail;
  return (
    <address style={{ fontStyle: 'normal' }}>
      <strong>Grievance Officer:</strong> {co.officerName || `${GRIEVANCE.name}, ${GRIEVANCE.title}`}<br />
      {COMPANY_LEGAL}<br />
      {co.postalAddress ? <>{co.postalAddress}<br /></> : null}
      Email: <a href={`mailto:${email}?subject=${encodeURIComponent('Grievance — LoopVib')}`}>{email}</a> (subject line "Grievance — LoopVib")<br />
      We acknowledge complaints within {co.ackHours} hours and resolve them within {co.resolveDays} days of receipt.
    </address>
  );
}

function ContactBlock() {
  const COMPANY_LEGAL = useBusinessName(); const { supportEmail } = useCompany();
  return (
    <address style={{ fontStyle: 'normal' }}>
      {COMPANY_LEGAL}<br />
      Email: <a href={`mailto:${supportEmail}`}>{supportEmail}</a>
    </address>
  );
}

export function Privacy() {
  const pub = usePublishedPolicy('privacy');   // the admin-published version; the text below is the offline fallback
  if (pub) return (
    <LegalShell title={pub.title || 'Privacy policy'} crumb="Privacy" intro={pub.summary}>
      <PlainPolicy text={pub.body} />
    </LegalShell>
  );
  return (
    <LegalShell title="Privacy policy" crumb="Privacy" intro={`This policy explains what information the LoopVib app and this website collect, why, and the choices you have. LoopVib is provided by ${COMPANY.name} ("we", "us").`}>
      <h2>1. Who is responsible for your data</h2>
      <p>{COMPANY.name} is the Data Fiduciary for personal data processed through LoopVib. This policy is published under the Information Technology Act, 2000, the Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011, and the Digital Personal Data Protection Act, 2023. Our Grievance Officer's details are at the end of this policy.</p>

      <h2>2. What we collect</h2>
      <h3>Information you give us</h3>
      <ul>
        <li><strong>Account details:</strong> your email address, mobile number, date of birth, @ID and display name, and a password if your account has one (stored only in hashed form).</li>
        <li><strong>Profile:</strong> profile and cover photos, bio and any Facet details you choose to add.</li>
        <li><strong>Your content:</strong> the posts, stories, videos, Moods, voice replies, comments, messages, files and Vault items you create.</li>
        <li><strong>Places:</strong> your location, only when you allow it: for example to tag a place, find things nearby, send a place in a chat, or share your live location for a time you choose in Orbit.</li>
        <li><strong>Messages to us:</strong> what you send when you contact support or report something.</li>
      </ul>
      <h3>Information created when you use LoopVib</h3>
      <ul>
        <li>Your reactions, follows, saves, group and local group memberships.</li>
        <li>Settings such as privacy choices, feed settings and wellbeing preferences, and time spent in the app (shown only to you).</li>
        <li>IP address and device information in short-lived security logs, used to keep accounts safe and to limit abuse.</li>
        <li>If you make a payment, the order ID from the payment provider. We do not store card details.</li>
      </ul>

      <h2>3. How we use it</h2>
      <ul>
        <li>To run LoopVib: create your account, show your content to the audience you choose, deliver messages and calls.</li>
        <li>To keep people safe: detect spam and abuse, act on reports, and protect accounts (for example two-step sign-in).</li>
        <li>To support you when you contact us.</li>
        <li>To meet legal obligations, such as responding to lawful requests from authorities.</li>
      </ul>
      <p>We do not sell your personal data.</p>

      <h2>4. Consent</h2>
      <p>We process your personal data on the basis of the consent you give when you create an account and choose your settings, and for the other lawful uses allowed by Indian law (for example, responding to a legal obligation or a medical emergency). You can withdraw consent at any time by changing your settings or deleting your account; this does not affect processing that already took place.</p>

      <h2>5. Who can see what</h2>
      <ul>
        <li><strong>Glow</strong> content is visible to the audience you choose — everyone, followers, or approved followers if your profile is private.</li>
        <li><strong>Hush</strong> messages and calls are visible only to the people in the conversation.</li>
        <li><strong>Stories and Moods</strong> are shown to the audience you choose and disappear after their time is up.</li>
        <li><strong>Vault</strong> items are visible only to you.</li>
        <li><strong>Facets</strong> show each person only the profile details meant for them.</li>
      </ul>

      <h2>6. Sharing with others</h2>
      <p>We share personal data only with service providers that help us run LoopVib (such as hosting, storage, notifications and payments), under contracts that limit their use of it; with other teams of ours where needed to provide the service; and with authorities when the law requires it.</p>
      <p>LoopVib data is stored on servers located in India.</p>

      <h2>7. How long we keep it</h2>
      <p>We keep your information while your account is active. Stories and Moods expire automatically. Security logs are short-lived. When you delete your account, you are signed out and your account is hidden at once, and it enters a waiting time in which you can change your mind; after that, and after a review, your account and content are deleted within the period the law allows, except where we must keep something by law.</p>

      <h2>8. Your rights and choices</h2>
      <ul>
        <li><strong>See your data:</strong> the Glassview privacy dashboard in the app shows what we hold about you.</li>
        <li><strong>Download it:</strong> use Download my data in your account settings.</li>
        <li><strong>Correct it:</strong> edit your profile and settings at any time.</li>
        <li><strong>Delete it:</strong> delete individual content, or your whole account from your account settings or <Link to="/delete-account">without the app</Link>.</li>
        <li><strong>Control your audience:</strong> private profile, who can message you, last seen, read receipts, Facets, blocking.</li>
        <li><strong>Withdraw consent:</strong> change your settings or delete your account at any time.</li>
        <li><strong>Nominate:</strong> you may nominate a person to exercise your rights if you die or become unable to do so — email us to register a nominee.</li>
        <li><strong>Grievance redressal:</strong> contact our Grievance Officer below. If you're not satisfied with our response, you may approach the Data Protection Board of India.</li>
      </ul>

      <h2>9. Children</h2>
      <p>LoopVib is for adults. You must be at least 18 years old to create an account or use LoopVib. We ask for your date of birth when you sign up. If we learn that someone under 18 has an account, we will act on it.</p>
      <p>A parent or guardian who thinks their child has an account can contact our Grievance Officer to have it reviewed or deleted.</p>

      <h2>10. Security</h2>
      <p>We use access controls, hashed passwords, two-step sign-in and monitoring to protect your data. No online service can be completely secure, so please use a strong password and turn on two-step sign-in.</p>
      <p>If a personal data breach occurs, we will inform affected users and the Data Protection Board of India as required by law.</p>

      <h2>11. This website</h2>
      <p>This website does not set cookies or load third-party trackers. If you use the contact form, your name, email and message are used only to reply to you. See the <Link to="/cookies">cookie policy</Link>.</p>

      <FeaturePrivacy />

      <h2>12. Changes to this policy</h2>
      <p>If we make important changes, we'll let you know in the app or on this page before they take effect.</p>

      <h2>13. Grievance Officer</h2>
      <p>For privacy questions, requests or complaints, contact our Grievance Officer:</p>
      <GrievanceBlock />
    </LegalShell>
  );
}

/** The same words in the Terms and on their own page. */
function HouseRuleList() {
  return <>
      <p>Be kind and respect others. You must not post, share or send content that:</p>
      <ul>
        <li>Harasses, bullies, threatens or impersonates anyone.</li>
        <li>Is obscene, pornographic, paedophilic, or harmful to children.</li>
        <li>Is hateful or promotes enmity on the basis of religion, caste, race, gender or any other identity.</li>
        <li>Invades someone's privacy, including their body or private information, or is shared without consent.</li>
        <li>Infringes copyright, trademarks or other rights — rights holders can report it through the app.</li>
        <li>Is knowingly false or misleading, or promotes gambling, scams or illegal activity.</li>
        <li>Threatens the unity, integrity, security or sovereignty of India, or public order.</li>
        <li>Contains viruses or code meant to disrupt any system.</li>
      </ul>
      <p>You must also not spam, buy or fake engagement, access accounts or data that aren't yours, or interfere with LoopVib.</p>
  </>;
}

/** Own addresses for two parts of the Terms people look for (27 Dec): the words are the ones of the Terms, nothing new is promised here. */
export function HouseRules() {
  return (
    <LegalShell title="House rules" crumb="House rules" intro="What is not allowed on LoopVib, in one place. The rules are part of our Terms.">
      <HouseRuleList />
      <h2>If somebody breaks them</h2>
      <p>Report the post, message or account in the app, or write to our <Link to="/grievance">Grievance Officer</Link>. We may remove content, limit features, or suspend or close accounts that break the rules or the law.</p>
      <p>If content shows you in a state of nudity or a sexual act, or impersonates you, report it to us and we will act on it within 24 hours.</p>
      <h2>If we made a mistake</h2>
      <p>You can see your account standing in the app and contact us if you think a decision was wrong.</p>
      <p>The whole agreement: <Link to="/terms">Terms of service</Link>. About children: <Link to="/child-safety">Child safety standards</Link>.</p>
    </LegalShell>
  );
}
export function Grievance() {
  return (
    <LegalShell title="Grievance Officer" crumb="Grievance Officer" intro="The person who answers complaints about LoopVib: content, accounts, privacy and decisions.">
      <GrievanceBlock />
      <h2>What helps us answer faster</h2>
      <ul>
        <li>The name or the LoopVib ID of the account it is about.</li>
        <li>A link to the post or page, or the day and the place where you saw it.</li>
        <li>What you want us to do.</li>
      </ul>
      <p>Never send a password, a code or your full card number.</p>
      <h2>Other ways</h2>
      <p>You can report content and accounts in the app. Questions that are not a complaint: <Link to="/contact">Contact</Link>. What is not allowed: <Link to="/house-rules">House rules</Link>.</p>
    </LegalShell>
  );
}

export function Terms() {
  const pub = usePublishedPolicy('terms');   // the admin-published version; the text below is the offline fallback
  if (pub) return (
    <LegalShell title={pub.title || 'Terms of service'} crumb="Terms" intro={pub.summary}>
      <PlainPolicy text={pub.body} />
    </LegalShell>
  );
  return (
    <LegalShell title="Terms of service" crumb="Terms" intro={`These terms are an agreement between you and ${COMPANY.name} for your use of LoopVib. By creating an account or using LoopVib, you agree to them.`}>
      <h2>1. Who can use LoopVib</h2>
      <p>You must be at least 18 years old. You must give accurate account details and keep your password safe. You're responsible for activity on your account.</p>

      <h2>2. Your content</h2>
      <p>You own what you post. By posting on LoopVib, you give us a non-exclusive, royalty-free licence to host, store, display and share your content only as needed to operate LoopVib and show it to the audience you choose. This licence ends when you delete the content or your account, except where others have already shared it within LoopVib or we must keep it by law.</p>

      <h2>3. House rules</h2>
      <HouseRuleList />

      <h2>4. Local groups and communities</h2>
      <p>Local group owners and moderators set house rules for their local group and can approve members. These terms still apply in every local group, and we can act on any local group that breaks them.</p>

      <h2>5. Safety and enforcement</h2>
      <p>We act as an intermediary under the Information Technology Act, 2000 and follows the Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021. You can report content and accounts in the app or to our Grievance Officer. We may remove content, limit features, or suspend or close accounts that break these terms or the law. You can see your account standing in the app and contact us if you think we made a mistake.</p>
      <p>If content shows you in a state of nudity or a sexual act, or impersonates you, report it to us and we will act on it within 24 hours.</p>

      <h2>6. Paid features</h2>
      <p>If LoopVib offers paid features, prices and terms will be shown before you pay. Payments are processed by our payment providers; we do not store card details. Cancellations and refunds are covered by the <Link to="/refund">refund and cancellation policy</Link>; paid features are digital and nothing is shipped (see <Link to="/shipping">delivery</Link>).</p>

      <h2>7. Advertising</h2>
      <p>The first version of the LoopVib app doesn't show ads. If that changes, we'll update these terms first, and ads will be clearly labelled. Ads are never placed inside Hush conversations or calls or in Vault, and are never targeted at people under 18 or based on sensitive traits.</p>

      <h2>8. Ending your account</h2>
      <p>You can delete your account at any time from your account settings. Deletion has a grace period in which you can change your mind.</p>

      <h2>9. Disclaimers and liability</h2>
      <p>LoopVib is provided "as is". We work hard to keep it available and safe, but we can't promise it will always be uninterrupted or error-free. To the extent allowed by law, we are not liable for indirect or consequential losses, or for content posted by other users.</p>

      <h2>10. Indemnity</h2>
      <p>If you break these terms or the law and someone makes a claim against us because of it, you agree to cover the reasonable losses that result, to the extent allowed by law.</p>

      <h2>11. Disputes and governing law</h2>
      <p>If you have a problem, please contact our Grievance Officer first — most issues can be resolved quickly. These terms are governed by the laws of India, and the courts at <CourtCity /> have exclusive jurisdiction, subject to any rights you have under the Consumer Protection Act, 2019.</p>

      <h2>12. Changes</h2>
      <p>We may update these terms. If changes are important, we'll tell you in the app or on this page before they take effect.</p>

      <h2>13. Grievance Officer</h2>
      <GrievanceBlock />
    </LegalShell>
  );
}

export function Cookies() {
  const [consent, setC] = useState<Consent>('unset');
  useEffect(() => setC(getConsent()), []);
  const available = analyticsAvailable();
  return (
    <LegalShell title="Cookie policy" crumb="Cookies" intro="This website doesn't set any cookies and doesn't load advertising or third-party tracking scripts.">
      <h2>What we store in your browser</h2>
      <p>A few small settings are saved in your browser's local storage, only on your device, and never sent to us:</p>
      <ul>
        <li><code>vl-theme</code> — whether you chose the light or dark theme.</li>
        <li><code>vl-announce-dismissed:…</code> — that you closed an announcement.</li>
        <li><code>vl-analytics-consent</code> — your analytics choice, if you make one.</li>
      </ul>
      <p>You can clear these at any time in your browser settings.</p>
      <h2>Analytics</h2>
      {available ? (
        <div className="stack">
          <p>With your permission we count page views, button clicks and whether forms were sent — never names, emails, message text or location. It's off unless you turn it on.</p>
          <div className="btn-row" role="group" aria-label="Analytics preference">
            <button type="button" className={`btn ${consent === 'granted' ? 'btn--primary' : ''}`} aria-pressed={consent === 'granted'} onClick={() => { setConsent('granted'); setC('granted'); }}>Allow analytics</button>
            <button type="button" className={`btn ${consent !== 'granted' ? 'btn--primary' : ''}`} aria-pressed={consent !== 'granted'} onClick={() => { setConsent('denied'); setC('denied'); }}>No analytics</button>
          </div>
          <p className="caption" role="status">Current choice: {consent === 'granted' ? 'analytics allowed' : 'no analytics'}.</p>
        </div>
      ) : (
        <p>This website does not collect analytics.</p>
      )}
      <h2>The LoopVib app</h2>
      <p>How the app handles your data is described in our <Link to="/privacy">privacy policy</Link>.</p>
      <h2>Contact</h2>
      <ContactBlock />
    </LegalShell>
  );
}

/** Money pages, added 27 November 2026 because payment gateways check for them on the merchant's website.
 *  They describe how the product works today: every payment is a one-off payment link (no mandates, so nothing renews
 *  by itself), a plan or membership runs to the end of its paid period, finance staff send refunds through the payment
 *  provider, and advertising refunds are credited to the ad wallet. Everything sold is digital.
 *  The review time, the "when we refund" list and the ad-wallet balance wording are the owner's commitments:
 *  change them here if the policy changes, and bump MONEY_UPDATED. */
export const MONEY_UPDATED = '27 November 2026';

function CourtCity() { return <>{useCompany().courtCity}</>; }

/** vl5tab: the owner's refund policy (Admin > Company & legal details), as plain React text: blank lines split paragraphs,
 *  "# " lines become headings, "- " lines list items. No HTML is ever injected. */
function PlainPolicy({ text }: { text: string }) {
  return <>{text.split(/\n\s*\n/).map((b, i) => {
    const lines = b.split('\n').map(l => l.trim()).filter(Boolean);
    if (lines.length === 1 && /^#{1,6}\s/.test(lines[0])) return <h2 key={i}>{lines[0].replace(/^#+\s*/, '')}</h2>;
    if (lines.every(l => /^[-*]\s/.test(l))) return <ul key={i}>{lines.map((l, j) => <li key={j}>{l.replace(/^[-*]\s*/, '')}</li>)}</ul>;
    return <p key={i}>{lines.join(' ').replace(/\*\*|__/g, '')}</p>;
  })}</>;
}

export function Refunds() {
  const COMPANY_LEGAL = useBusinessName(); const co = useCompany();
  if (co.refundText) return (
    <LegalShell title="Refund and cancellation policy" crumb="Refunds" updated={co.refundUpdatedAt ? new Date(co.refundUpdatedAt).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' }) : MONEY_UPDATED} intro={`This page explains how paid LoopVib features are cancelled and when you get money back. LoopVib is provided by ${COMPANY_LEGAL} ("we", "us").`}>
      <PlainPolicy text={co.refundText} />
    </LegalShell>
  );
  return (
    <LegalShell title="Refund and cancellation policy" crumb="Refunds" updated={MONEY_UPDATED} intro={`This page explains how paid LoopVib features are cancelled and when you get money back. LoopVib is provided by ${COMPANY_LEGAL} ("we", "us").`}>
      <h2>1. What you can pay for</h2>
      <p>Most of LoopVib is free. Paid features are optional, and every one of them is digital. Depending on what is available to your account, you can pay for:</p>
      <ul>
        <li>a LoopVib plan, for a week, a month or a year;</li>
        <li>a creator membership, for 30 days;</li>
        <li>tips and gifts for creators;</li>
        <li>digital items from a creator's store;</li>
        <li>advertising: money a business account adds to its ad wallet and spends on campaigns and Spark Boosts.</li>
      </ul>
      <p>The price is shown before you pay. Prices are in Indian rupees (₹).</p>

      <h2>2. No automatic payments</h2>
      <p>LoopVib does not take automatic payments. Every payment is a one-time payment that you approve yourself. A plan or a membership covers one period and continues only if you choose to pay for the next period. If you do nothing, it ends when the period ends and you are not charged again.</p>

      <h2>3. Cancelling</h2>
      <ul>
        <li><strong>Plans and memberships:</strong> you can stop at any time by not paying for the next period. You keep access until the end of the period you have paid for.</li>
        <li><strong>Advertising:</strong> a business account can pause or cancel a campaign, or stop a Spark Boost, at any time. Only what was delivered before it stopped is taken from the ad wallet. The rest stays in the wallet.</li>
        <li><strong>Tips and gifts:</strong> these go to the creator when your payment is confirmed, so they cannot be cancelled afterwards.</li>
        <li><strong>Store items:</strong> a digital item is yours when your payment is confirmed, so the order cannot be cancelled afterwards.</li>
      </ul>

      <h2>4. When we refund</h2>
      <ul>
        <li><strong>You were charged twice for the same thing.</strong> We refund the extra payment in full.</li>
        <li><strong>You paid and did not get what you paid for</strong> because of a fault on our side. We either deliver it or refund you in full.</li>
        <li><strong>A store item is faulty or is not what its description said.</strong> Tell us within 7 days of paying.</li>
        <li><strong>Advertising was charged by mistake,</strong> for example because of a delivery fault. We credit the amount back to the ad wallet.</li>
        <li><strong>Any other case</strong> where Indian law gives you the right to a refund.</li>
      </ul>
      <p>If money left your bank account but the payment did not go through, your bank normally returns it by itself within 5 to 7 working days. If it does not come back, write to us and we will follow it up with our payment provider.</p>
      <p>If a payment was made from your account without your permission, tell us and your bank at once. We will investigate it with our payment provider.</p>

      <h2>5. When we do not refund</h2>
      <ul>
        <li>The part of a plan or membership period that has already started. You keep access until it ends.</li>
        <li>Tips and gifts that have reached a creator.</li>
        <li>Store items that were delivered as described.</li>
        <li>Advertising that has already been delivered.</li>
        <li>Paid features on an account we removed for breaking the <Link to="/terms">terms of service</Link>, as far as the law allows.</li>
      </ul>

      <h2>6. How to ask for a refund</h2>
      <p>Email <SupportMail subject="Refund request: LoopVib" />, or raise a support ticket in the app. Tell us your @ID, the date and amount of the payment, and the payment reference shown by your bank or UPI app.</p>
      <p>We review each request and tell you the result, normally within 7 working days.</p>

      <h2>7. How refunds are paid</h2>
      <p>Approved refunds are sent back through our payment provider to the payment method you used, for example UPI, card or net banking. After we send a refund, banks usually take 5 to 7 working days to show it. We do not pay refunds in cash or to a different account.</p>
      <p>Advertising works differently. A refund for a campaign is credited to the business account's ad wallet, where it can be used for other campaigns. If you stop advertising and want unused wallet balance returned to the payment method you used, email us and we will review the request.</p>

      <h2>8. Changes to this policy</h2>
      <p>If we make important changes, we will show them in the app or on this page before they take effect. The policy that applied when you paid covers that payment.</p>

      <h2>9. Contact</h2>
      <ContactBlock />
      <p>If you are not satisfied with our reply, you can write to our Grievance Officer:</p>
      <GrievanceBlock />
    </LegalShell>
  );
}

export function Delivery() {
  const COMPANY_LEGAL = useBusinessName();
  return (
    <LegalShell title="Shipping and delivery" crumb="Delivery" updated={MONEY_UPDATED} intro={`Everything sold on LoopVib is digital. ${COMPANY_LEGAL} does not ship physical goods for LoopVib, so there are no shipping charges, no delivery addresses and no courier.`}>
      <h2>How paid features are delivered</h2>
      <ul>
        <li>Plans, memberships and store items are added to your LoopVib account when our payment provider confirms your payment. This normally takes a few minutes.</li>
        <li>Tips and gifts are passed to the creator when your payment is confirmed.</li>
        <li>Ad wallet top-ups appear in the business account's wallet when the payment is confirmed. A campaign starts after it passes review. A Spark Boost starts as soon as it is created.</li>
        <li>Business accounts get a monthly tax invoice in the app for what they spent on advertising.</li>
      </ul>
      <h2>If something you paid for does not arrive</h2>
      <p>If a paid feature has not appeared in your account 24 hours after a successful payment, email <SupportMail /> with your @ID and the payment reference. If we cannot deliver it, we refund it under the <Link to="/refund">refund and cancellation policy</Link>.</p>
      <h2>Where LoopVib is available</h2>
      <p>LoopVib is offered in India, and prices are in Indian rupees (₹).</p>
      <h2>Contact</h2>
      <ContactBlock />
    </LegalShell>
  );
}

export function NotFound() {
  const look = useSiteLook();
  return (
    <section className="container page-hero" style={{ paddingBlock: 'var(--section-y)' }}>
      <span className="eyebrow">404</span>
      <h1>We couldn't find that page.</h1>
      <p className="lead">It may have moved, or the link may be wrong.</p>
      <div className="btn-row"><Link to="/" className="btn btn--primary">Go to the home page</Link><Link to="/help" className="btn">Get help</Link>{look?.live?.landingSearch === true ? <Link to="/find" className="btn">Search</Link> : null}</div>
    </section>
  );
}
