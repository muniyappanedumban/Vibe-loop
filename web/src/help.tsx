/* Owner 28 Nov: a dedicated Help area for the Ads Manager — do / don't, how to get leads, FAQ, how delivery works,
   and a downloadable PDF guide (the browser's "Save as PDF" prints every section, expanded; no extra library).
   Replaces the short Support page (same /support route) — not a second help page. Wording is honest: reach and leads are
   estimates, never guaranteed; Hush chats/calls never carry ads. */
import { useState } from 'react';
const SUPPORT = 'support@dendo.store';

const DO = [
  ['Pick one clear goal', 'Reach, visits, messages, leads or installs — one per campaign makes results easy to read.'],
  ['Show the real thing', 'Your own photo or video of the product, shop or service works better than stock images.'],
  ['Say the price or offer', 'People in India compare quickly. "₹99 thali till 3 pm" beats "Great food!".'],
  ['Start small, then grow', 'Run ₹500–₹1,000 for 2–3 days, look at Reports, then add budget to what works.'],
  ['Target where you deliver', 'Use the location search: your PIN codes, or a radius around your shop.'],
  ['Answer leads the same day', 'Leads go cold fast. Turn on lead notices in Hush or Glow and reply within hours.'],
];
const DONT = [
  ['Promise guaranteed results', '"100% cure", "guaranteed returns" and similar claims are blocked by review.'],
  ['Use someone else\'s photos or logos', 'Copyright and trademark complaints stop the campaign.'],
  ['Ask for sensitive details', 'Lead forms can\'t ask for health, religion, caste, Aadhaar or bank details.'],
  ['Target teens', 'Ads never reach under-18s; restricted categories are adults-only.'],
  ['Spam the same ad', 'Frequency caps limit repeats — make 2–3 versions instead.'],
  ['Use ALL CAPS or clickbait', 'Shouting text and misleading buttons are sent back for changes.'],
];
const LEADS = [
  ['1 · Make a lead form', 'Ask only what you need (name + phone is often enough). Write why you\'re asking and how long you keep answers.'],
  ['2 · Put it where people are', 'Attach it to a campaign, share its web link or QR code, or let people join your Hush group or Town from the form (they tick a separate box).'],
  ['3 · Get notified', 'Each new lead arrives as a notice in Glow and Hush. Paid-per-lead campaigns charge only valid leads, at the price VibeLoop shows before you start.'],
  ['4 · Follow up and mark it', 'Mark each lead contacted, qualified or converted. Download Excel, PDF or CSV any time.'],
  ['5 · Learn and repeat', 'Reports show which placement and creative brought leads — keep the winners, stop the rest.'],
];
const HOW = [
  ['Eligible people', 'Only adults on Glow who match your location, language, interests and hours. Location uses the area people chose or an approximate (~1 km) point their app shares for that moment — never an exact address.'],
  ['Auction', 'Each ad slot runs a quick auction among eligible campaigns: your bid × how relevant the ad is predicted to be. A better ad can win with a lower bid.'],
  ['Pacing and caps', 'Spend is spread through the day; each person sees an ad only a few times (frequency cap); your daily cap and budget are never exceeded.'],
  ['Quality and safety', 'Every creative is reviewed. Hidden or reported ads lose delivery. Hush chats, calls and private spaces never carry ads.'],
  ['What you pay', 'Only for delivered results within your budget (views, clicks, valid leads or installs, depending on the goal), plus GST where applicable.'],
  ['Estimates are estimates', 'Reach, leads and install numbers before launch are forecasts from similar campaigns — never a promise.'],
];
const FAQ = [
  ['How soon does my ad go live?', 'After payment is confirmed by the provider and the creative passes review — usually within a day.'],
  ['Can I pause or edit?', 'Pause any time. Editing a creative sends it back for a quick review; spend stops until it\'s approved.'],
  ['What is the minimum budget?', 'It\'s shown on the Billing page and set by VibeLoop; it can change, and you always see it before paying.'],
  ['How do refunds work?', 'Unspent wallet balance and money charged for something that didn\'t deliver can be refunded — ask from Billing or email support.'],
  ['Why was my ad rejected?', 'The reviewer note says what to change. Fix it and submit again; nothing is charged for rejected ads.'],
  ['Can I target an exact address?', 'No. You can target states, PIN codes, a radius or a map area; people are matched on an approximate point only.'],
  ['Do ads show in Hush?', 'Only if VibeLoop switches on specific Hush placements, never inside chats, calls, Vault or payments.'],
  ['Can I download reports?', 'Yes — Reports and Leads have Excel, PDF and CSV downloads.'],
];

export function HelpCenter() {
  const [q, setQ] = useState(''); const m = (t: string[]) => !q.trim() || t.join(' ').toLowerCase().includes(q.trim().toLowerCase());
  const Sec = ({ id, title, rows, kind }: { id: string; title: string; rows: string[][]; kind?: 'do' | 'dont' | 'step' | 'faq' }) => {
    const hit = rows.filter(m); if (!hit.length) return null;
    return (
      <section className="help__sec rise" aria-labelledby={id}>
        <h2 id={id}>{title}</h2>
        {kind === 'faq' ? hit.map(([a, b]) => <details key={a} className="help__faq" open={!!q.trim()}><summary>{a}</summary><p>{b}</p></details>)
          : <div className={`help__grid help__grid--${kind ?? 'step'}`}>{hit.map(([a, b]) => <article key={a} className={`help__card help__card--${kind ?? 'step'}`}><b>{kind === 'do' ? '✓ ' : kind === 'dont' ? '✕ ' : ''}{a}</b><p>{b}</p></article>)}</div>}
      </section>
    );
  };
  return (
    <section className="page help">
      <div className="help__hero">
        <p className="help__eyebrow">Adforge · Help</p>
        <h1>Run ads that people actually want to see.</h1>
        <p className="help__lead">Short, honest guides: what to do, what to avoid, how to get leads and how delivery works.</p>
        <div className="row help__actions">
          {q.trim() && <span className="typing" aria-hidden="true"><i /><i /><i /></span>}<input className="help__search" value={q} onChange={e => setQ(e.target.value)} placeholder="Search help — e.g. refund, PIN code, leads" aria-label="Search help" />
          <button type="button" className="btn btn--primary" onClick={() => { document.querySelectorAll('.help details').forEach(d => d.setAttribute('open', '')); window.print(); }}>Download guide (PDF)</button>
        </div>
        <nav className="help__toc" aria-label="On this page"><a href="#/support" onClick={e => { e.preventDefault(); document.getElementById('h-do')?.scrollIntoView({ behavior: 'smooth' }); }}>Do &amp; don't</a>
          <a href="#/support" onClick={e => { e.preventDefault(); document.getElementById('h-leads')?.scrollIntoView({ behavior: 'smooth' }); }}>Get leads</a>
          <a href="#/support" onClick={e => { e.preventDefault(); document.getElementById('h-how')?.scrollIntoView({ behavior: 'smooth' }); }}>How delivery works</a>
          <a href="#/support" onClick={e => { e.preventDefault(); document.getElementById('h-faq')?.scrollIntoView({ behavior: 'smooth' }); }}>FAQ</a></nav>
      </div>
      <Sec id="h-do" title="Do" rows={DO} kind="do" />
      <Sec id="h-dont" title="Don't" rows={DONT} kind="dont" />
      <Sec id="h-leads" title="Get leads, step by step" rows={LEADS} />
      <Sec id="h-how" title="How delivery works" rows={HOW} />
      <Sec id="h-faq" title="Questions" rows={FAQ} kind="faq" />
      <section className="help__sec help__contact"><h2>Still stuck?</h2><p>Email <a href={`mailto:${SUPPORT}?subject=Ads%20Manager%20help`}>{SUPPORT}</a> with your campaign name or invoice number. We reply on working days.</p></section>
    </section>
  );
}
