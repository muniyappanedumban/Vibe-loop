import { useBusinessName } from '../lib/businessName';
// Public pages that Google Play asks for: account deletion (without the app) and standards against child sexual abuse and exploitation (CSAE).
// They say what the app and the server do today. Waiting times and what is kept: backend/app/routes_trust.py. DRAFT until the owner has approved the words.
import { Link } from 'react-router-dom';
import { Crumbs } from '../components/ui';
import { COMPANY } from '../content/company';

const mail = (subject: string) => `mailto:${COMPANY.email}?subject=${encodeURIComponent(subject)}`;

function Shell({ title, crumb, intro, children }: { title: string; crumb: string; intro: string; children: React.ReactNode }) {
  return (
    <>
      <Crumbs trail={[{ label: crumb }]} />
      <section className="container page-hero" style={{ paddingBottom: 'var(--section-y)' }}>
        <span className="eyebrow">VibeLoop</span>
        <h1>{title}</h1>
        <p className="lead">{intro}</p>
        <div className="prose" style={{ marginTop: 'var(--s-6)' }}>{children}</div>
      </section>
    </>
  );
}

export function DeleteAccount() {
  return (
    <Shell title="Delete your VibeLoop account" crumb="Delete your account" intro="You can ask for your VibeLoop account and its data to be deleted in the app, or by email without installing the app.">
      <h2>In the app</h2>
      <ol>
        <li>Open <strong>Settings</strong> and choose <strong>Delete account</strong>.</li>
        <li>Type your @ID to confirm. You are signed out on every device.</li>
      </ol>
      <h2>Without the app</h2>
      <p>Email <a href={mail('Delete my VibeLoop account')}>{COMPANY.email}</a> with the subject "Delete my VibeLoop account" and your @ID. Write from the email address of the account if you can. We check that the account is yours before we act. Never send us a password or a sign-in code.</p>
      <h2>When it happens</h2>
      <p>You are signed out and your account is hidden from everyone at once. There is a waiting time and a review before the account is erased, within the period the law allows; the app shows where your request stands. If you change your mind, sign in before then and cancel the deletion. Deletion can take longer while a safety check, a payment or a legal duty has to be finished first.</p>
      <h2>What is deleted</h2>
      <ul>
        <li>Your profile and contact details, and the photos and videos stored for your account.</li>
        <li>Your posts, comments and reactions, follows and friends, devices, sign-ins and settings.</li>
      </ul>
      <h2>What can be kept</h2>
      <ul>
        <li>Messages you sent stay in other people's chats, with the name "Deleted account".</li>
        <li>Payment, payout and tax records, for as long as the law requires, if you have any.</li>
        <li>Reports, safety decisions and security records, where they are needed for safety or by law.</li>
        <li>Backups, until they expire.</li>
      </ul>
      <p>See also our <Link to="/privacy">privacy policy</Link>.</p>
    </Shell>
  );
}

export function ChildSafety() {
  const COMPANY_LEGAL = useBusinessName();
  return (
    <Shell title="VibeLoop child safety standards" crumb="Child safety standards" intro={`These are the standards of VibeLoop, an app by ${COMPANY_LEGAL}, against child sexual abuse and exploitation (CSAE).`}>
      <h2>What we don't allow</h2>
      <p>VibeLoop doesn't allow child sexual abuse and exploitation in any form. This covers posts, profiles, comments, messages, groups, calls and links, and also drawn, edited or AI-made content. Nobody may:</p>
      <ul>
        <li>share, ask for, sell or link to child sexual abuse material (CSAM);</li>
        <li>sexualise a child, or groom, threaten or blackmail a child (sextortion);</li>
        <li>traffic a child, arrange abuse, or praise it or explain how to do it.</li>
      </ul>
      <h2>How to report it</h2>
      <ul>
        <li><strong>In the app:</strong> open the menu on a post and choose <strong>Report post</strong>, or open <strong>Helpdesk</strong>, choose <strong>Report something</strong>, then <strong>Child safety</strong>, to report a person, a message or anything else. Child safety reports are marked urgent.</li>
        <li><strong>Without the app:</strong> email <a href={mail('Child safety')}>{COMPANY.email}</a> with the subject "Child safety".</li>
      </ul>
      <p><strong>Please don't download, copy or send us the images or videos.</strong> Tell us the @ID and where you saw it.</p>
      <h2>If a child is in danger</h2>
      <p>In India, call <a href="tel:112">112</a> in an emergency or Childline on <a href="tel:1098">1098</a>. You can report online abuse at <a href="https://cybercrime.gov.in" rel="noreferrer">cybercrime.gov.in</a> or on <a href="tel:1930">1930</a>. Elsewhere, contact your local police.</p>
      <h2>What we do</h2>
      <ul>
        <li>People review these reports. When we have actual knowledge of CSAM, we remove it and take action against the account.</li>
        <li>We follow child safety laws. We report confirmed CSAM to the authorities as the law requires, and keep what the law requires us to keep.</li>
      </ul>
      <h2>Who can have an account</h2>
      <p>VibeLoop is for adults: you must be 18 or older to create an account. If you think a child has an account, please report it. See our <Link to="/terms">terms</Link> and <Link to="/privacy">privacy policy</Link>.</p>
      <h2>Child safety contact</h2>
      <p>{COMPANY_LEGAL}, email <a href={mail('Child safety')}>{COMPANY.email}</a>, subject "Child safety".</p>
    </Shell>
  );
}
