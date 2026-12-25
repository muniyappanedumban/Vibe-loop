import { between, firstFormProblem } from './simpleModel';
import { CostStats, LiveAd, PickOwn, RulesCard, useSimple } from './simple';
import { SpecialCard } from './special';
import { SupportMail } from './supportMail';
import { firstPicture } from './firstPicture';
import { AdEffectsPick } from './adEffects';
import { mayOpen } from './roleMenu';
import { HolidayNote } from './holidays';
import { useEffect, useRef, useState, type FormEvent, type MouseEvent, useMemo } from 'react';
import { sameTry } from './sameTry';
import { pageOn } from './roleMenu';
import { brandSwitchOn, savedBrand, saveBrand, current, byBrand, ALL } from './brandModel';
import { Logo } from './brand';
import { GoogleSignIn } from './googleSignIn';
import { QrSignIn } from './qrSignIn';
import { CompanySignInButton } from './sso';
import { Icon } from './icons';
import { defaultName } from './optional';
import { Tickets } from './support';
import { feeText, quoteBody, shownRange, type Quote } from './quote';
import { WINDOWS, hasWindows, winTiles, type Win, type WinReport } from './windows';
import { LookPick, WhatWorked } from './levels';
import { NEW_FORMATS, bannerProblem, ctaFor, eventProblem, formatLabel, formatOn } from './adFormats';
import { leadRow } from './csv';
import { LeadChatBtn } from './leadChat';
import { ForgotPassword } from './forgot';
import { MagicPicture } from './magicPicture';
import { StudioCreatives, StudioPick } from './trust';
import { OutcomeBilling } from './outcomes';
import { DeliveryCard } from './delivery';
import { AppealBox, AudienceReport, NotCharged } from './portal';
import { Bundles, SameCampaign } from './same';
import { movedText, movedWhy } from './portalModel';
import { useKept } from './kept';
import { autosaveOn, draftKey, findDraft, keepDraft } from './draftModel';
import { MOTION_KEY, applyMotion } from './motion/runtime';
import { BUCKETS, audienceText, bucketStep, type Audience } from './audience';
import { deviceName, endsHere, sortSessions, type Ses } from './sessions';
import { priceWords } from './outcomeModel';
import { goalsOffered, isGoalResults, canArchive, goalHint, goalLabel, pkgSummary, resultView, returnView, type GoalResults, type Pkg } from './goals';
import { addressProblem, birthText, countriesLabel, INDIA_ONLY, notOnlyIndia, indianMobile, isPin, joinAddress, taxIdProblem, type IndianAddress } from './india';
import {
  api, ApiError, download, CATEGORIES, CTAS, FORMATS, TEXT_STYLES, PLACEMENTS, PLACE_LABEL, HUSH_PLACEMENTS, placeNames, WEB_APP_URL, day, fromIstInput, mediaSrc, uploadMedia, num, rupees, saveBlob, setToken, toCsv, toIstInput, when,
  type Advertiser, type Billing, type Campaign, type Creative, type Invoice, type Lead, type Report,
  dayOf } from './api';
import { toXlsx, printPdf } from './exporters';
import { withDiffs, type Version } from './versionDiff';
import { STAGES, STAGE_LABEL, canSetStage, hasStages, stageError, stageOf, stagePill, type Stage } from './leadStage';
import { dailyRows } from './csv';
import { LookPicker } from './looks';
import { AdWords, AskAd, Cost, FreeFacts, LinkHelp, PayPick, RunAgain, SayStatus, VersionDates, WordsOn, useAllowed } from './freeAds';
import { NO_WORDS, PROFILE_BUTTONS, byKind, rulesOf, wordsBody, wordsForm, wordsProblem, firstWay, chooseWay, type Allowed, type WordsForm } from './freeAdsModel';
import { SizeGuide, CaptionChecks, readAsDataUrl, type SizeKey } from './creativeTools';
import { NEW_VERSION, changeNote, formOf, type VersionForm } from './creativeModel';
import { AlertLogo, CopyButton, Empty, ErrorBox, Field, FormError, Gate, Loading, Stat, StatesMissing, Status, useAction, useLoad } from './ui';
import { BRAND_STOP, GUIDE, clampStop, findStop, guideLabel, guideOn } from './guide21';
import { TargetingExtra, emptyExtra, extraToTargeting, type ExtraTargeting } from './extra';
import { go, useRoute } from './router';
import { ReachPanel, VersionsCard } from './adTools';
import { ariaSort, counter, filterChips, filterRows, nextSort, sortRows, type Sort, type SortKey } from './tableSort';
import { accepts, budgetProblem, bulkAllowed, canEditBudget, delivered, hiddenNote, inRange, istDay, linePath, mayHaveRun, pacing, sumByDay, totals, withBudget, type Bulk, type Day, type Range } from './dashboard';
import { refundSteps } from './refundSteps';
import { afterAnswer, cleanIdentifier, isCode, type SignInAnswer, type SignInStep } from './signinFlow';
import { ask, askText } from './ask';
import { BudgetChange } from './budgetChange';
import { HoldCard, loadOptions, Open } from './shop';
import { noTimes, peopleText, placeText, shows, timesOut, timesText } from './shopModel';
import { AutoTopup, BusinessEvents, PublicPage } from './bizTools';
import { payShown } from './payShown';
import { BusinessApi } from './bizApi';
import { onDevSite } from './devModel';


// ================= sign in (shared LoopVib identity) =================
/** One whole literal server call per campaign action (path written out in full), so the r236 API map names every route (vibeloop4). */
const CAMPAIGN_ACTION = {
  pause: (id: string) => api(`/business/campaigns/${id}/pause`, { method: 'POST' }),
  resume: (id: string) => api(`/business/campaigns/${id}/resume`, { method: 'POST' }),
  archive: (id: string) => api(`/business/campaigns/${id}/archive`, { method: 'POST' }),
  unarchive: (id: string) => api(`/business/campaigns/${id}/unarchive`, { method: 'POST' }),
  cancel: (id: string) => api(`/business/campaigns/${id}/cancel`, { method: 'POST' }),
  submit: (id: string) => api(`/business/campaigns/${id}/submit`, { method: 'POST' }),
} as const;
type CampaignAction = keyof typeof CAMPAIGN_ACTION;
/** R169 InsightFlow: the kinds of numbers on this page (server METRIC_KINDS). */
const KIND_NOTE = 'Counted by LoopVib: impressions, clicks, views, completions, reach and spend. Linked to your ad by our rules: leads, installs and sales. Worked out in advance: quotes and audience sizes.';

export function SignIn() {
  const name = onDevSite(useRoute(), location.hostname) ? 'for Business' : 'Ads Manager';   // the developer website says its own name
  const [step, setStep] = useState<SignInStep>({ kind: 'ask', method: 'code' });
  const [ident, setIdent] = useState(''); const [password, setPassword] = useState(''); const [code, setCode] = useState('');
  const a = useAction(); const [forgot, setForgot] = useState(false); const [qr, setQr] = useState(false);
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  const done = (r: SignInAnswer) => { const n = afterAnswer(r); if ('token' in n) setToken(n.token, n.refreshToken); else if ('step' in n) { setCode(''); setStep(n.step); } else throw new Error(n.error); };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    a.run(async () => {
      if (step.kind === 'mfa') return done(await api<SignInAnswer>('/auth/mfa/verify', { method: 'POST', body: { ticket: step.ticket, code: code.trim() } }));
      if (step.kind === 'code') return done(await api<SignInAnswer>('/auth/otp/verify', { method: 'POST', body: { identifier: step.identifier, code: code.trim() } }));
      const id = cleanIdentifier(ident);
      if (step.method === 'password') return done(await api<SignInAnswer>('/auth/login', { method: 'POST', body: { email: id, password } }));
      await api('/auth/otp/request', { method: 'POST', body: { identifier: id } }); setCode(''); setStep({ kind: 'code', identifier: id });
    });
  };
  const restart = () => { setStep({ kind: 'ask', method: 'code' }); setCode(''); };
  if (forgot) return <main className="auth" id="main"><ForgotPassword back={() => setForgot(false)} /></main>;
  if (qr) return <main className="auth" id="main"><div className="auth__glow" aria-hidden /><QrSignIn done={r => { done(r); setQr(false); }} back={() => setQr(false)} /></main>;
  const title = step.kind === 'mfa' ? 'Enter your 2-step code' : step.kind === 'code' ? 'Enter the code we sent' : name === 'for Business' ? 'Sign in to manage keys, messages and billing' : 'Sign in to advertise on Glow';
  return (
    <main className="auth" id="main">
      <div className="auth__glow" aria-hidden />
      <form data-mscreen="SignIn" className="card auth__card rise" onSubmit={submit} aria-labelledby="auth-h">
        <p className="brand brand--lg"><Logo size={36} /> <span>LoopVib <b>{name}</b></span></p>
        <h1 id="auth-h">{title}</h1>
        <p className="muted">{step.kind === 'code' ? `If ${step.identifier} belongs to a LoopVib account, a 6-digit code is on its way.` : 'Use your LoopVib account. There is no separate ' + (name === 'for Business' ? 'business' : 'advertiser') + ' password.'}</p>
        {step.kind === 'mfa' ? (
          <Field label="6-digit code or backup code"><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" required autoFocus /></Field>
        ) : step.kind === 'code' ? (
          <Field label="6-digit code"><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" maxLength={8} required autoFocus /></Field>
        ) : (<>
          <Field label={step.method === 'code' ? 'Email, phone or @handle' : 'Email or @handle'}><input value={ident} onChange={e => setIdent(e.target.value)} autoComplete="username" required autoFocus /></Field>
          {step.method === 'password' && <Field label="Password"><input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /></Field>}
        </>)}
        <FormError err={a.err} />
        <button className="btn btn--primary btn--block" disabled={a.busy || (step.kind === 'code' && !isCode(code))}>
          {a.busy ? 'Please wait…' : step.kind === 'ask' ? (step.method === 'code' ? 'Send me a code' : 'Sign in') : 'Verify'}</button>
        {step.kind === 'ask'
          ? <button type="button" className="btn btn--link" onClick={() => setStep({ kind: 'ask', method: step.method === 'code' ? 'password' : 'code' })}>{step.method === 'code' ? 'Use a password instead' : 'Email me a code instead'}</button>
          : <button type="button" className="btn btn--link" onClick={restart}>Start again</button>}
        {step.kind === 'ask' && step.method === 'password' && <button type="button" className="btn btn--link" onClick={() => setForgot(true)}>Forgot password?</button>}
        {step.kind === 'ask' && name === 'for Business' && cfg.data?.features?.qrPair === true && <button type="button" className="btn btn--block" onClick={() => setQr(true)}>Sign in with a QR code</button>}
        {step.kind === 'ask' && <GoogleSignIn run={a.run} done={done} />}
        {step.kind === 'ask' && <CompanySignInButton run={a.run} done={done} />}
        <p className="muted small">New to LoopVib? <a href={`${WEB_APP_URL}?space=glow`}>Open Glow on the web</a> to create an account, then come back here.{' '}
          {name === 'for Business' ? 'Then add your business with its GSTIN or PAN.' : 'Hush stays ad-free — advertising runs on Glow only.'}</p>
      </form>
    </main>
  );
}

// ================= business account =================
const EMPTY_ADV = { businessName: '', legalName: '', email: '', phone: '', category: '', website: '', address: '', taxId: '', representative: '' };
export function Onboard({ done }: { done: () => void }) {
  const [f, setF] = useState(EMPTY_ADV); const a = useAction();
  const [addr, setAddr] = useState<IndianAddress>({ line: '', city: '', state: '', pin: '' });
  const states = useLoad(() => api<{ code: string; name: string }[]>('/geo/states'), []);
  // Business accounts are for adults. A person whose date of birth is missing gives it here, once; before, the page only said "Edit profile", which this website does not have.
  const birth = useLoad(() => api<{ canSet: boolean }>('/me/birth-date').catch(() => null), []), [born, setBorn] = useState(''), needsBirth = birth.data?.canSet === true;
  const simple = useSimple(); const [whole, setWhole] = useState(false); const short = simple && !whole;
  const set = (k: keyof typeof EMPTY_ADV) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const phone = indianMobile(f.phone), taxErr = taxIdProblem(f.taxId), addrErr = addressProblem(addr);
  return (
    <section data-mscreen="Onboard" className="page narrow">
      <h1>Create your business account</h1>
      <p className="muted">{short ? 'Four lines are enough to look around and make your first ad. For adults (18+) with a business in India. Your papers are asked before the first payment.' : 'For adults (18+) only, businesses in India. Staff review your business before you can add funds or submit campaigns. Verification is a review, not a purchase.'}</p>
      <form className="card grid2" onSubmit={e => { e.preventDefault(); a.run(async () => {
        const first = short ? firstFormProblem(f, addr.city, phone) : null; if (first) throw new Error(first);
        if (phone === null) throw new Error('Enter a 10-digit Indian mobile number.');
        if (taxErr) throw new Error(taxErr); if (!short && addrErr) throw new Error(addrErr);      // the short form asks for the town only
        if (needsBirth) {
          if (!born) throw new Error('Enter your date of birth. Business accounts are for adults.');
          if (!await ask(`Is ${birthText(born)} your date of birth? It can be set once.`, 'Yes, it is right')) return;
          await api('/me/birth-date', { method: 'PUT', body: { birthDate: born } }); birth.reload();
        }
        await api('/business/account', { method: 'POST', body: { ...f, category: f.category || undefined, phone, taxId: f.taxId.trim().toUpperCase(), address: joinAddress(addr) } }); done(); }); }}>
        <Field label="Business name *"><input value={f.businessName} onChange={set('businessName')} required minLength={2} maxLength={120} /></Field>
        {short ? null : <Field label="Legal name"><input value={f.legalName} onChange={set('legalName')} maxLength={160} /></Field>}
        <Field label="Business email *"><input type="email" value={f.email} onChange={set('email')} required /></Field>
        <Field label="Mobile number" hint={phone === null ? 'A 10-digit Indian mobile number' : 'India (+91)'}><div className="row nowrap"><span className="prefix" aria-hidden="true">+91</span><input type="tel" inputMode="numeric" autoComplete="tel-national" aria-invalid={phone === null} value={f.phone} onChange={set('phone')} maxLength={16} placeholder="98765 43210" /></div></Field>
        {short ? null : <Field label="Category"><select value={f.category} onChange={set('category')}><option value="">Choose one</option>{CATEGORIES.map(c => <option key={c} value={c}>{c[0].toUpperCase() + c.slice(1)}</option>)}</select></Field>}
        {short ? null : <Field label="Website" hint="https:// only"><input type="url" value={f.website} onChange={set('website')} pattern="https://.*" /></Field>}
        {short ? null : <Field label="Address"><input value={addr.line} onChange={e => setAddr({ ...addr, line: e.target.value })} maxLength={200} autoComplete="street-address" /></Field>}
        <Field label="City or town"><input value={addr.city} onChange={e => setAddr({ ...addr, city: e.target.value })} maxLength={60} autoComplete="address-level2" /></Field>
        {short ? null : <Field label="State or union territory"><select value={addr.state} onChange={e => setAddr({ ...addr, state: e.target.value })}><option value="">Choose…</option>{(states.data ?? []).map(s => <option key={s.code} value={s.name}>{s.name}</option>)}</select><StatesMissing q={states} /></Field>}
        {short ? null : <Field label="PIN code" hint={addr.pin && !isPin(addr.pin) ? '6 digits' : undefined}><input inputMode="numeric" autoComplete="postal-code" value={addr.pin} onChange={e => setAddr({ ...addr, pin: e.target.value.replace(/\D/g, '').slice(0, 6) })} aria-invalid={!!addr.pin && !isPin(addr.pin)} /></Field>}
        {short ? null : <Field label="GSTIN or PAN" hint={taxErr ?? undefined}><input value={f.taxId} onChange={set('taxId')} maxLength={15} aria-invalid={!!taxErr} style={{ textTransform: 'uppercase' }} /></Field>}
        {short ? null : <Field label="Authorised representative"><input value={f.representative} onChange={set('representative')} maxLength={120} /></Field>}
        {needsBirth ? <Field label="Your date of birth *" hint="Only LoopVib sees it. It can be set once."><input type="date" value={born} max={new Date().toISOString().slice(0, 10)} min="1900-01-01" onChange={e => setBorn(e.target.value)} required /></Field> : null}
        <div className="span2"><FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy}>{a.busy ? 'Creating…' : short ? 'Start' : 'Create business account'}</button>{short ? <button type="button" className="btn btn--link" onClick={() => setWhole(true)}>Fill in everything now</button> : null}</div>
      </form>
    </section>
  );
}

type Brand = { id: string; name: string; verified?: boolean; status: string; website?: string };
/** Vibe Reach A01 (#490): several brands under one business. Hidden on servers without /business/brands. */
function Brands() {
  const q = useLoad(() => api<Brand[]>('/business/brands').catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null as unknown as Brand[]; throw e; }), []);
  const a = useAction(); const [name, setName] = useState(''); const [edit, setEdit] = useState<{ id: string; name: string } | null>(null);
  if (q.data === null && !q.loading) return null;
  return (
    <div data-mscreen="Brands" className="card">
      <h2 style={{ marginTop: 0 }}>Brands</h2>
      <p className="muted small">Run ads under different brand names from this business. “Verified by LoopVib” appears only after LoopVib checks a brand — it can't be bought.</p>
      <Gate q={q}>{rows => <>{rows.length ? <ul className="list">{rows.map(b => <li key={b.id}>
        {edit?.id === b.id ? <span className="row"><input value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} aria-label="Brand name" maxLength={120} />
          <button className="btn" disabled={a.busy || edit.name.trim().length < 2} onClick={() => a.run(async () => { await api(`/business/brands/${b.id}`, { method: 'PUT', body: { name: edit.name.trim(), website: b.website ?? '' } }); setEdit(null); q.reload(); })}>Save</button>
          <button className="btn btn--link" onClick={() => setEdit(null)}>Cancel</button></span>
          : <><b>{b.name}</b> {b.verified ? <span className="pill pill--ok">verified by LoopVib</span> : null} <Status s={b.status} />
            {b.status !== 'archived' && <> <button className="btn btn--link" onClick={() => setEdit({ id: b.id, name: b.name })}>Rename</button>
              <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(`Archive brand “${b.name}”? Running campaigns keep their records.`, 'Archive')) a.run(async () => { await api(`/business/brands/${b.id}/archive`, { method: 'POST' }); q.reload(); }); }}>Archive</button></>}</>}
      </li>)}</ul> : <p className="small">No extra brands yet — ads show your business name.</p>}</>}</Gate>
      <form className="row" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/business/brands', { method: 'POST', body: { name: name.trim() } }); setName(''); q.reload(); }); }}>
        <input value={name} onChange={e => setName(e.target.value)} placeholder="New brand name" aria-label="New brand name" minLength={2} maxLength={120} required />
        <button className="btn" disabled={a.busy}>Add brand</button></form>
      <FormError err={a.err} />
    </div>
  );
}

// R26 (server 4408d346): the type follows the owner's account mode and is never chosen here; no rule differs by type yet.
const ADV_TYPE = { normal: 'Regular account', professional: 'Professional account' } as const;
export function Profile({ adv, advId = null }: { adv: Advertiser; advId?: string | null }) {
  return (
    <section data-mscreen="Profile" className="page">
      <h1>Business profile</h1>
      <div className="card">
        <p><Status s={adv.status} /> {adv.reviewNote && <span className="muted">— {adv.reviewNote}</span>}</p>
        {advId && <p className="row" data-advertiser-id><span>Advertiser ID <b className="mono">{advId}</b></span> <CopyButton text={advId} label="Copy Advertiser ID" /> <span className="muted small">Share it with LoopVib support or your agency so they find your account.</span></p>}
        <dl className="dl">
          {([['Business', adv.businessName], ['Advertiser type', adv.advertiserType ? ADV_TYPE[adv.advertiserType] : ''], ['Legal name', adv.legalName], ['Email', adv.email], ['Phone', adv.phone], ['Category', adv.category], ['Website', adv.website],
            ['Address', adv.address], ['Tax ID', adv.can && !adv.can.includes('billing.read') ? 'Shown to people who manage billing' : adv.taxId], ['Representative', adv.representative], ['Created', when(adv.at)]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v || '—'}</dd></div>)}
        </dl>
        {adv.status !== 'verified' && <p className="muted small">Verification is done by LoopVib staff. To change details or ask about the review, email <SupportMail />.</p>}
      </div>
      <SpecialCard />
      <Brands />
    </section>
  );
}

// ================= dashboard =================
export function Dashboard({ adv }: { adv: Advertiser }) {
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  return (
    <section data-mscreen="Dashboard" className="page">
      <div className="page__head"><h1>{adv.businessName}</h1>{mayOpen(adv.can, '/campaigns/new') && <div className="row"><Open part="offer"><button className="btn" onClick={() => go('/offer')}>Make an offer</button></Open><Open part="festival"><button className="btn" onClick={() => go('/festivals')}>Festival planner</button></Open><Open part="easy"><button className="btn" onClick={() => go('/easy')}>Easy ad</button></Open><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>New campaign</button></div>}</div>
      {adv.status !== 'verified' && <div className="notice">Your business is <b>{adv.status}</b>. You can draft campaigns now; adding funds and submitting wait for staff verification.</div>}
      <Gate q={q}>{cs => {
        const live = cs.filter(c => c.status === 'active' || c.status === 'approved');
        const spent = cs.reduce((s, c) => s + c.spent, 0), t = delivered(cs);
        return (<>
          <div className="stats">
            <Stat label="Ad wallet" value={rupees(adv.wallet)} note="Prepaid top-ups (added once the payment provider confirms) and any promo credit; it pays for ads only" />
            <Stat label="Running / scheduled" value={live.length} />
            <Stat label="Total spend" value={rupees(spent)} />
            <Stat label="Impressions" value={num(t.impressions)} note={[`Clicks ${num(t.clicks)}`, t.ctr && `Click rate ${t.ctr}`, hiddenNote(t.hidden)].filter(Boolean).join(' · ')} />
          </div>
          {live.length ? <Pacing cs={live} /> : null}
          <DailyTrend cs={cs} />
          <h2>Recent campaigns</h2>
          {cs.length ? <CampaignTable cs={cs.slice(0, 5)} minBudget={adv.policy?.minBudget} onChanged={q.reload} /> : <Empty title="No campaigns yet"><p>Start with a draft. Nothing is charged until it's approved and starts delivering.</p><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>New campaign</button></Empty>}
        </>);
      }}</Gate>
    </section>
  );
}

/** R113: spend against budget for each running campaign, beside how much of its schedule has passed (the campaign's own fields). */
function Pacing({ cs }: { cs: Campaign[] }) {
  const now = Date.now();
  return (<>
    <h2>Spend pacing</h2>
    <ul className="pacing">{cs.map(c => { const p = pacing(c, now); const text = `Spent ${rupees(c.spent)} of ${rupees(c.budget)} (${p.spentPct}%) · ${p.timePct}% of the schedule passed${c.dailyCap ? ` · daily cap ${rupees(c.dailyCap)}` : ''}`;
      return <li key={c.id}><div className="row"><a href={`#/campaigns/${c.id}`}>{c.name}</a><span className="grow" /><span className={`small pace--${p.state}`}>{p.state === 'ahead' ? 'Spending ahead of schedule' : p.state === 'behind' ? 'Spending behind schedule' : 'On pace'}</span></div>
        <div className="bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={p.spentPct} aria-valuetext={text} aria-label={`${c.name} spend`}>
          <i style={{ width: `${p.spentPct}%` }} /><b className="bar__time" style={{ left: `${p.timePct}%` }} aria-hidden="true" /></div>
        <p className="muted small">{text}</p></li>; })}</ul>
  </>);
}

const RANGES: [Range, string][] = [['7', 'Last 7 days'], ['30', 'Last 30 days'], ['all', 'Lifetime']];
/** R113: daily impressions, clicks and spend, added up from each delivering campaign's own report (/business/campaigns/{id}/report;
 *  the server has no account-wide daily endpoint). At most 20 campaigns are read, and the page says so. */
export function DailyTrend({ cs, full = false }: { cs: Campaign[]; full?: boolean }) {
  const withDelivery = cs.filter(c => c.impressions == null ? mayHaveRun(c) : c.impressions > 0 || c.spent > 0 || (c.clicks ?? 0) > 0), read = withDelivery.slice(0, 20);
  const ids = read.map(c => c.id).join(',');
  const q = useLoad(() => Promise.all(read.map(c => api<Report>(`/business/campaigns/${c.id}/report`).then(r => r.byDay ?? []).catch(() => null))), [ids]);
  const [range, setRange] = useState<Range | 'own'>('30'); const [from, setFrom] = useState(''), [to, setTo] = useState('');      // full (Reports): dates of your own, and what a click cost
  if (!read.length) return null;
  const lists = q.data ?? [], failed = lists.filter(x => x == null).length;
  const all = sumByDay(lists.filter((x): x is Day[] => x != null)), days = range === 'own' ? between(all, from, to) : inRange(all, range, Date.now()), t = totals(days);
  const partial = read.some((c, i) => lists[i] != null && c.impressions === null);      // only what the server hides: fixed-price and per-result charges never appear in the days (vibeloop8)
  return (<>
    <h2>Daily delivery</h2>
    <div className="tabs" role="tablist" aria-label="Date range">{([...RANGES, ...(full ? [['own', 'Choose dates'] as const] : [])] as [Range | 'own', string][]).map(([k, label]) => <button key={k} type="button" role="tab" id={`rng-${k}`} aria-selected={range === k} aria-controls="rng-panel" className={range === k ? 'on' : ''} onClick={() => setRange(k)}>{label}</button>)}</div>
    {range === 'own' ? <div className="row"><Field label="From"><input type="date" value={from} max={istDay(Date.now())} onChange={e => setFrom(e.target.value)} /></Field><Field label="To"><input type="date" value={to} max={istDay(Date.now())} onChange={e => setTo(e.target.value)} /></Field></div> : null}
    <div id="rng-panel" role="tabpanel" aria-labelledby={`rng-${range}`} key={range} aria-busy={q.loading}>
      {q.loading && !q.data ? <Loading rows={2} /> : <>
        <div className="stats">
          <Stat label="Impressions" value={num(t.impressions)} />
          <Stat label="Clicks" value={num(t.clicks)} note={t.impressions ? `Click rate ${(t.clicks / t.impressions * 100).toFixed(2)}%` : undefined} />
          <Stat label="Spend" value={rupees(t.spend)} />{full ? <CostStats t={t} /> : null}
        </div>
        {days.length ? <LineChart days={days} /> : <Empty title={partial ? 'No days to show in this range' : 'No delivery in this range'} />}
        {partial ? <p className="muted small">Days with too few viewers aren’t shown, so these totals can be lower than what you spent.</p> : null}
        <p className="muted small">IST days, from the daily reports of {read.length} {read.length === 1 ? 'campaign' : 'campaigns'} with delivery{withDelivery.length > read.length ? ` (the first ${read.length} of ${withDelivery.length})` : ''}.{failed ? ` ${failed} couldn’t be read and are left out.` : ''}</p>
      </>}
    </div>
  </>);
}

const SERIES = [['impressions', 'Impressions', 'var(--brand)'], ['clicks', 'Clicks', 'var(--accent2)'], ['spend', 'Spend', 'var(--warn)']] as const;
/** Three lines, each scaled to its own peak (the tip and the table give the real values). Pointer or arrow keys move the tip. */
function LineChart({ days }: { days: Day[] }) {
  const W = 600, H = 160;
  const [at, setAt] = useState(days.length - 1); const i = Math.min(at, days.length - 1);
  const lines = SERIES.map(([k, label, color]) => ({ k, label, color, ...linePath(days.map(d => d[k]), W, H) }));
  const x = lines[0].pts[i]?.x ?? 0, d = days[i];
  const pick = (e: { clientX: number; currentTarget: SVGSVGElement }) => { const r = e.currentTarget.getBoundingClientRect(); if (!r.width) return;
    const px = (e.clientX - r.left) / r.width * W; let best = 0; lines[0].pts.forEach((p, j) => { if (Math.abs(p.x - px) < Math.abs(lines[0].pts[best].x - px)) best = j; }); setAt(best); };
  return (
    <figure className="chart">
      <div className="chart__plot">
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" tabIndex={0} role="img" aria-label={`Daily impressions, clicks and spend, ${dayOf(days[0].day)} to ${dayOf(days[days.length - 1].day)}. Arrow keys move between days.`}
          onPointerMove={pick} onKeyDown={e => { if (e.key === 'ArrowLeft') { e.preventDefault(); setAt(Math.max(0, i - 1)); } else if (e.key === 'ArrowRight') { e.preventDefault(); setAt(Math.min(days.length - 1, i + 1)); } else if (e.key === 'Home') setAt(0); else if (e.key === 'End') setAt(days.length - 1); }}>
          <line x1={x} x2={x} y1={0} y2={H} className="chart__cursor" />
          {lines.map(l => <path key={l.k} d={l.d} fill="none" stroke={l.color} strokeWidth={2} strokeDasharray={l.k === 'clicks' ? '6 4' : undefined} vectorEffect="non-scaling-stroke" />)}
        </svg>
        <div className="chart-tip" role="status" aria-live="polite" style={{ left: `${x / W * 100}%`, transform: `translateX(${x / W < 0.25 ? 0 : x / W > 0.75 ? -100 : -50}%)` }}><b className="nowrap">{dayOf(d.day)}</b> {num(d.impressions)} impressions · {num(d.clicks)} clicks · {rupees(d.spend)}</div>
      </div>
      <figcaption className="chart__legend small">{lines.map(l => <span key={l.k}><i style={{ background: l.k === 'clicks' ? `repeating-linear-gradient(90deg,${l.color} 0 4px,transparent 4px 6px)` : l.color }} aria-hidden="true" />{l.label}</span>)}<span className="muted">Each line is scaled to its own peak.</span></figcaption>
      <details><summary className="small">Daily numbers as a table</summary>
        <div className="table-wrap"><table><thead><tr><th scope="col">Day (IST)</th><th scope="col">Impressions</th><th scope="col">Clicks</th><th scope="col">Spend</th></tr></thead>
          <tbody>{days.map(r => <tr key={r.day}><td className="nowrap">{dayOf(r.day)}</td><td>{num(r.impressions)}</td><td>{num(r.clicks)}</td><td>{rupees(r.spend)}</td></tr>)}</tbody></table></div></details>
    </figure>
  );
}

// ================= campaigns =================
type RowResult = { name: string; ok: boolean; msg: string };
function CampaignTable({ cs, minBudget, onChanged }: { cs: Campaign[]; minBudget?: number; onChanged?: () => void }) {
  // R113: sortable columns (click again to flip; a third click goes back to the server's order)
  const [sort, setSort] = useState<Sort>(null);
  const rows = sortRows(cs, sort);
  // R113: bulk actions, one campaign at a time, only those the server allows for each status; and an inline budget on drafts
  const [sel, setSel] = useState<string[]>([]); const [busy, setBusy] = useState(false); const [results, setResults] = useState<RowResult[] | null>(null);
  const picked = rows.filter(c => sel.includes(c.id));
  const all = rows.length > 0 && picked.length === rows.length;
  const bulk = async (action: Bulk, verb: string) => {
    const ok = picked.filter(c => bulkAllowed(action, c.status, canArchive)), skip = picked.length - ok.length;
    if (!ok.length || !await ask(`${verb} ${ok.length} ${ok.length === 1 ? 'campaign' : 'campaigns'}?${skip ? ` ${skip} selected can’t be ${verb.toLowerCase()}d in their status and are left as they are.` : ''}`, verb)) return;
    setBusy(true); const out: RowResult[] = [];
    for (const c of ok) { try { await CAMPAIGN_ACTION[action](c.id); out.push({ name: c.name, ok: true, msg: `${verb}d` }); }
      catch (e) { out.push({ name: c.name, ok: false, msg: e instanceof Error ? e.message : String(e) }); } }
    setBusy(false); setResults(out); setSel([]); onChanged?.();
  };
  const h = (k: SortKey, children: string) => <th scope="col" aria-sort={ariaSort(sort, k)}>
    <button type="button" className="th-sort" onClick={() => setSort(nextSort(sort, k))}>{children}<span className="th-sort__arrow" aria-hidden="true"><Icon name={sort?.key === k ? (sort.dir === 'asc' ? 'sortUp' : 'sortDown') : 'sortBoth'} size={14} /></span></button></th>;
  const n = (a: Bulk) => picked.filter(c => bulkAllowed(a, c.status, canArchive)).length;
  return (
    <div data-mscreen="CampaignTable">
      {picked.length ? <div className="bulk-bar" role="region" aria-label="Selected campaigns"><b>{picked.length} selected</b>
        {([['pause', 'Pause'], ['resume', 'Resume'], ['archive', 'Archive']] as [Bulk, string][]).map(([a, verb]) => <button key={a} type="button" className="btn" disabled={busy || !n(a)} onClick={() => bulk(a, verb)}>{verb} ({n(a)})</button>)}
        <button type="button" className="btn btn--link" disabled={busy} onClick={() => setSel([])}>Clear selection</button>{busy && <span className="muted small" role="status">Working…</span>}</div> : null}
      {results && <div className="notice" role="status"><ul className="bulk-results">{results.map((r, i) => <li key={i} className={r.ok ? '' : 'bad'}>{r.name}: {r.ok ? r.msg : `not changed — ${r.msg}`}</li>)}</ul>
        <button type="button" className="btn btn--link" onClick={() => setResults(null)}>Dismiss</button></div>}
      <div className="table-wrap"><table>
      <thead><tr><th scope="col"><input type="checkbox" aria-label="Select all campaigns" checked={all} ref={el => { if (el) el.indeterminate = picked.length > 0 && !all; }} onChange={() => setSel(all ? [] : rows.map(c => c.id))} /></th>
        {h('name', 'Campaign')}{h('status', 'Status')}{h('budget', 'Budget')}{h('spent', 'Spent')}{h('impressions', 'Impr.')}<th scope="col">Click rate</th>{h('startAt', 'Dates (IST)')}</tr></thead>
      <tbody>{rows.map(c => (
        <tr key={c.id}><td><input type="checkbox" aria-label={`Select ${c.name}`} checked={sel.includes(c.id)} onChange={e => setSel(e.target.checked ? [...sel, c.id] : sel.filter(x => x !== c.id))} /></td>
          <td><a href={`#/campaigns/${c.id}`}>{c.name}</a><div className="muted small">{goalLabel(c.objective)} · {c.label ?? priceWords(c.pricing)}</div></td>
          <td><SayStatus c={c} why /></td><td>{c.pricing === 'free' ? <Cost c={c} /> : canEditBudget(c.status) ? <BudgetCell c={c} minBudget={minBudget} onSaved={() => onChanged?.()} /> : <Cost c={c} />}</td><td>{c.pricing === 'free' ? '—' : rupees(c.spent)}</td><td>{num(c.impressions)}</td>
          <td>{c.ctr == null ? '—' : `${(c.ctr * 100).toFixed(2)}%`}</td><td className="small">{day(c.startAt)} – {day(c.endAt)}</td></tr>))}</tbody>
      </table></div>
    </div>
  );
}

/** R113: a draft's budget, edited in place (PUT /business/campaigns/{id} with everything else unchanged). Enter saves, Esc puts it back. */
function BudgetCell({ c, minBudget, onSaved }: { c: Campaign; minBudget?: number; onSaved: () => void }) {
  const start = String(c.budget / 100);
  const [v, setV] = useState(start); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const id = `bud-${c.id}`;
  const save = async () => {
    if (v === start) return;
    const p = budgetProblem(v, minBudget, c.dailyCap); if (p) { setErr(p); return; }
    if (c.status !== 'draft' && !await ask(`Change the budget to ${rupees(Math.round(Number(v) * 100))}? The campaign goes back to draft and needs submitting again.`, 'Change budget')) return;
    setBusy(true); setErr(null);
    try { await api(`/business/campaigns/${c.id}`, { method: 'PUT', body: withBudget(c, Math.round(Number(v) * 100)) }); onSaved(); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  return (<>
    <input className="budget-in" type="number" min={minBudget ? minBudget / 100 : 1} step="0.01" inputMode="decimal" value={v} disabled={busy} aria-label={`Budget for ${c.name} (₹)`} aria-invalid={err ? true : undefined} aria-describedby={err ? `${id}-err` : `${id}-hint`}
      onChange={e => { setV(e.target.value); setErr(null); }} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); save(); } else if (e.key === 'Escape') { setV(start); setErr(null); } }} />
    {err ? <div id={`${id}-err`} className="form-err small" role="alert"><AlertLogo />{err}</div> : <div id={`${id}-hint`} className="sr">Enter saves, Escape cancels</div>}
  </>);
}

const tabLabel = (s: string) => s === 'pending' ? 'in review' : s;
export function Campaigns({ adv }: { adv?: Advertiser } = {}) {
  const [filter, setFilter] = useState('all'); const [kind, setKind] = useState('all');
  const [text, setText] = useState('');
  const q = useLoad(() => api<Campaign[]>(filter === 'archived' ? '/business/campaigns/archived' : '/business/campaigns'), [filter === 'archived']);
  const chips = filterChips(filter, text, tabLabel);
  const bs = useLoad(async () => { const c = await api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null);      // L347 (adworks.brandSwitch, OFF)
    return brandSwitchOn(c?.features) ? api<Brand[]>('/business/brands').then(r => r.filter(b => b.status === 'active')).catch(() => [] as Brand[]) : [] as Brand[]; }, []);
  const [brand, setBrand] = useState(savedBrand); const myBrand = current(brand, bs.data ?? []);
  return (
    <section data-mscreen="Campaigns" className="page">
      <div className="page__head"><h1>Campaigns</h1>{mayOpen(adv?.can, '/campaigns/new') && <div className="row"><Open part="easy"><button className="btn" onClick={() => go('/easy')}>Easy ad</button></Open><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>New campaign</button></div>}</div>
      <div className="tabs" role="tablist" aria-label="Filter campaigns">
        {['all', 'draft', 'pending', 'active', 'paused', 'completed', 'archived'].map(s => <button key={s} role="tab" aria-selected={filter === s} className={filter === s ? 'on' : ''} onClick={() => setFilter(s)}>{tabLabel(s)}</button>)}
      </div>
      <label className="field search"><span className="field__label">Search by name</span><input type="search" value={text} onChange={e => setText(e.target.value)} maxLength={120} /></label>
      {q.data?.some(c => c.pricing === 'free') ? <Field label="Kind of ad"><select value={kind} onChange={e => setKind(e.target.value)}><option value="all">All ads</option><option value="paid">Paid ads</option><option value="free">Free ads</option><option value="gift">Gifts from LoopVib</option></select></Field> : null}
      {chips.length ? <div className="chips" aria-label="Filters in use">{chips.map(c => <span key={c.kind} className="chip">{c.label}
        <button type="button" aria-label={`Remove filter: ${c.label}`} onClick={() => c.kind === 'status' ? setFilter('all') : setText('')}>×</button></span>)}</div> : null}
      {bs.data?.length ? <label className="field"><span className="field__label">Working on brand</span><select value={myBrand} onChange={e => { setBrand(e.target.value); saveBrand(e.target.value); }}>
        <option value={ALL}>All brands and {adv?.businessName ?? 'your business'}</option>{bs.data.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label> : null}
      <Gate q={q}>{cs => {
        const rows = filterRows(byKind(byBrand(cs, myBrand), kind), filter, text);
        return rows.length ? <CampaignTable cs={rows} minBudget={adv?.policy?.minBudget} onChanged={q.reload} /> : kind !== 'all' ? <Empty title="No campaigns of this kind"><button className="btn btn--link" onClick={() => { setKind('all'); setFilter('all'); setText(''); }}>Show all campaigns</button></Empty> : filter === 'all' && !text.trim()
          ? <Empty title="No campaigns yet"><p>Start with a draft. Nothing is charged until it's approved and starts delivering.</p><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>New campaign</button></Empty>
          : filter === 'archived' && !text.trim() ? <Empty title="No archived campaigns"><p>Archive a finished, cancelled or rejected campaign from its page to tidy this list. Its reports and invoices stay.</p></Empty>
          : text.trim() ? <Empty title="No campaigns match"><button className="btn btn--link" onClick={() => { setFilter('all'); setText(''); }}>Clear filters</button></Empty>
          : <Empty title="No campaigns with this status"><button className="btn btn--link" onClick={() => setFilter('all')}>Show all campaigns</button></Empty>;
      }}</Gate>
      <Packages />
    </section>
  );
}

/** R90: ready-made packages the admin set (none are invented; with none set this shows nothing). Choosing one makes a fixed-price
 *  draft; the usual review, wallet and approval rules apply. */
function Packages() {
  const q = useLoad(() => api<{ items: Pkg[] }>('/business/packages').then(r => r.items).catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return [] as Pkg[]; throw e; }), []);
  const [pick, setPick] = useState<Pkg | null>(null);
  const [name, setName] = useState(''); const [postId, setPostId] = useState(''); const [start, setStart] = useState(toIstInput(Date.now() + 3600_000));
  const again = useRef(sameTry()).current; const a = useAction();
  if (!q.data?.length) return null;
  const make = (e: FormEvent) => { e.preventDefault(); if (!pick) return;
    a.run(async () => { const c = await api<Campaign>('/business/campaigns/from-package', { method: 'POST', body: again({ packageId: pick.id, postId: postId.trim(), name: (name.trim().length >= 2 ? name.trim() : pick.name), startAt: fromIstInput(start) }) }); go(`/campaigns/${c.id}`); }); };
  return (<>
    <h2>Ready-made packages</h2>
    <p className="muted small">A fixed price for a set number of days. It starts as a draft: nothing is charged until it's reviewed, approved and starts showing.</p>
    <div className="cards">{q.data.map(p => <div key={p.id} className="card"><h3>{p.name}</h3><p>{pkgSummary(p, rupees)}</p>
      <button className="btn" aria-pressed={pick?.id === p.id} onClick={() => { setPick(p); setName(p.name); }}>Use this package</button></div>)}</div>
    {pick && <form className="card stack" onSubmit={make} aria-label={`Start from ${pick.name}`}>
      <Field label="Campaign name" hint="Optional; the package name is used if you leave it empty"><input value={name} onChange={e => setName(e.target.value)} maxLength={120} /></Field>
      <Field label="Post ID *" hint="A package sponsors one of your own live Glow posts. Open the post in Glow → Share → Copy ID."><input value={postId} onChange={e => setPostId(e.target.value)} required maxLength={40} /></Field>
      <Field label="Starts (IST)" hint={`Runs ${pick.days} ${pick.days === 1 ? 'day' : 'days'} from the start`}><input type="datetime-local" value={start} onChange={e => setStart(e.target.value)} required /></Field>
      <HolidayNote start={start} days={pick.days} />
      <FormError err={a.err} />
      <div className="row"><button className="btn btn--primary" disabled={a.busy || !postId.trim()}>Create draft</button><button type="button" className="btn btn--link" onClick={() => setPick(null)}>Cancel</button></div>
    </form>}
  </>);
}

/** Sales the business reported for this ad, beside what it cost (adsEarnings; hidden while it is OFF). */
type Earned = { cost: number; sales: number | null; value: number | null; perRupee: number | null; state: 'none' | 'few' | 'known'; note: string };
function EarnedStat({ id }: { id: string }) {
  const q = useLoad(() => api<Earned>(`/business/campaigns/${id}/earnings`).catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null; throw e; }), [id]);
  const d = q.data; if (!d?.state) return null;
  return <><div className="stats" aria-label="Earned against cost"><Stat label="What this ad cost" value={rupees(d.cost)} />
    <Stat label="Sales reported" value={d.state === 'known' ? rupees(d.value ?? 0) : d.state === 'few' ? 'Hidden' : 'None yet'} note={d.state === 'known' ? `${d.sales} sales${d.perRupee == null ? '' : ` · ₹${d.perRupee} for every ₹1 spent`}` : undefined} /></div>
    <p className="muted small">{d.note}</p></>;
}

/** R90: the result for the campaign's goal, counted only from what LoopVib measures. Hidden on servers without it. */
function GoalResult({ id }: { id: string }) {
  const q = useLoad(() => api<GoalResults>(`/business/campaigns/${id}/results`).catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null; throw e; }), [id]);
  if (!isGoalResults(q.data)) return null;
  const v = resultView(q.data, rupees), back = returnView(q.data, rupees);
  return <div className="stats" aria-label="Goal result"><Stat label={goalLabel(q.data.objective) === v.title ? `Goal: ${v.title}` : `Goal: ${goalLabel(q.data.objective)} · ${v.title}`} value={v.value} note={v.note} />{back ? <Stat label="Return on ad spend" value={back.value} note={back.note} /> : null}</div>;
}

type Draft = { name: string; type: string; objective: string; postId: string; url: string; pricing: string; budget: string; dailyCap: string; start: string; end: string;
  countries: string; interests: string; adultsOnly: boolean; placements: string[]; extra: ExtraTargeting; androidUrl: string; iosUrl: string; brandId: string; learnRouteId: string; giftId: string; words: WordsForm };
const toDraft = (c?: Campaign): Draft => {
  const now = Date.now() + 3600_000;
  const qs = new URLSearchParams(location.hash.split('?')[1] ?? '');
  return { name: c?.name ?? '', type: c?.type ?? (qs.get('post') ? 'sponsored_post' : 'profile_promotion'), objective: c?.objective ?? qs.get('objective') ?? 'reach', postId: c?.postId ?? qs.get('post') ?? '', url: String(c?.creative?.url ?? ''),
    pricing: c?.pricing ?? 'cpm', budget: c?.budget ? String(c.budget / 100) : '500', dailyCap: c?.dailyCap ? String(c.dailyCap / 100) : '',
    start: toIstInput(c?.startAt ?? now), end: toIstInput(c?.endAt ?? now + 7 * 86_400_000),
    countries: ((c?.targeting?.countries as string[]) ?? []).join(', '), /* what an older campaign targeted: only to warn before saving it as India */ interests: ((c?.targeting?.interests as string[]) ?? []).join(', '),
    adultsOnly: Boolean(c?.targeting?.adultsOnly), placements: c?.placements ?? ['feed'], extra: emptyExtra(c?.targeting),
    androidUrl: String(c?.creative?.androidUrl ?? ''), iosUrl: String(c?.creative?.iosUrl ?? ''), brandId: String(c?.creative?.brandId ?? ''), learnRouteId: String(c?.creative?.learnRouteId ?? ''), giftId: String(c?.creative?.giftId ?? ''), words: wordsForm(c?.creative as Creative | undefined) };
};
const STEPS = ['Goal', 'Audience', 'Budget & schedule', 'Review'] as const;

/** R113: on Next / Save, mark the fields the browser itself finds invalid (required, pattern, min…) and jump to the first one. */
type Checkable = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
function jumpToInvalid(e: MouseEvent<HTMLButtonElement>) {
  const f = e.currentTarget.form; if (!f) return;
  const els = [...f.elements].filter((x): x is Checkable => x instanceof HTMLInputElement || x instanceof HTMLSelectElement || x instanceof HTMLTextAreaElement);
  const bad = els.filter(x => !x.disabled && !x.validity.valid);
  for (const x of els) { if (bad.includes(x)) x.setAttribute('aria-invalid', 'true'); else if (x.getAttribute('aria-invalid') === 'true') x.removeAttribute('aria-invalid'); }
  if (!bad.length) return;
  e.preventDefault();
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  bad[0].scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' });
  bad[0].focus({ preventScroll: true }); bad[0].reportValidity();   // the browser's own message says what's wrong
}
function clearInvalid(e: FormEvent<HTMLFormElement>) {
  const t = e.target as Checkable;
  if (t.getAttribute?.('aria-invalid') === 'true' && t.validity?.valid) t.removeAttribute('aria-invalid');
}

export function CampaignWizard({ existing, adv, copyOf }: { existing?: Campaign; adv: Advertiser; copyOf?: Campaign }) {
  const [d, setD] = useState<Draft>(() => { const x = toDraft(existing ?? copyOf); return copyOf ? { ...x, giftId: '', name: `${copyOf.name} (copy)`.slice(0, 120) } : x; });
  // R113: editing — a dot while the draft differs from the campaign as loaded, and the browser asks before leaving the page
  const [loaded] = useState(() => JSON.stringify(d));
  const dirty = !!existing && JSON.stringify(d) !== loaded;
  useEffect(() => { if (!dirty) return; const h = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', h); return () => window.removeEventListener('beforeunload', h); }, [dirty]);
  // Drafts on this device (OFF unless features['adworks.autosave']): offered, never put back by itself
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  const auto = autosaveOn(cfg.data?.features) && !copyOf, key = draftKey(adv.id, existing?.id);
  const [found, setFound] = useState<{ at: number; d: Draft } | null>(null); const [ready, setReady] = useState(false);
  useEffect(() => { if (auto) { setFound(findDraft(localStorage, key, JSON.parse(loaded) as Draft, Date.now(), !!existing)); setReady(true); } }, [auto, key, loaded, existing]);
  useEffect(() => { if (!auto || !ready || found) return; const t = setTimeout(() => keepDraft(localStorage, key, loaded, d, Date.now()), 600); return () => clearTimeout(t); }, [auto, ready, found, key, loaded, d]);
  const [step, setStep] = useState(0); const a = useAction(); const simple = useSimple();
  // Vibe Reach §06: Quick = objective → budget → review (audience defaults: India, 18+ off, feed); Advanced = every step
  const [mode, setMode] = useState<'quick' | 'advanced' | 'everything'>(existing || copyOf ? 'advanced' : 'quick');
  // R191 part 5: "Everything" walks the Advanced form in 21 short steps (features['adworks.guide21'], OFF)
  const g21 = guideOn(cfg.data?.features); const [stop, setStop] = useState(0); const [noField, setNoField] = useState(false); const formRef = useRef<HTMLFormElement>(null);
  useEffect(() => { if (mode !== 'everything') return; setStep(GUIDE[stop].step);
    const t = setTimeout(() => { const root = formRef.current; if (!root) return; root.querySelectorAll('.guide-on').forEach(e => e.classList.remove('guide-on'));
      const el = findStop(root, GUIDE[stop].find); setNoField(!el); if (!el) return;
      for (let p: HTMLElement | null = el; p; p = p.parentElement) if (p instanceof HTMLDetailsElement) p.open = true;
      el.classList.add('guide-on'); el.scrollIntoView({ block: 'center', behavior: 'smooth' }); }, 60);
    return () => clearTimeout(t); }, [mode, stop]);
  const order = mode === 'quick' ? [0, 2, 3] : [0, 1, 2, 3];
  const nextStep = () => setStep(order[Math.min(order.indexOf(step) + 1, order.length - 1)]);
  // HGV2-25 (#313) helpers — optional: older servers answer 404 and the wizard works without them
  const tpl = useLoad(() => api<{ templates: { objective: string; name: string; pricing: string; placements: string[]; targeting: Record<string, unknown> }[] }>('/business/campaigns/templates').catch(() => ({ templates: [] })), []);
  const aud = useLoad(() => api<{ id: string; name: string; targeting: Record<string, unknown> }[]>('/business/audiences').catch(() => []), []);
  const audOn = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => pageOn(c?.features, 'adworks.audiences')).catch(() => true), []).data !== false;      // bg vibeloop8: no Save audience while that page is off
  const brands = useLoad(() => api<Brand[]>('/business/brands').then(r => r.filter(b => b.status !== 'archived')).catch(() => [] as Brand[]), []);  // Vibe Reach A01 (#490)
  const bsOn = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => brandSwitchOn(c?.features)).catch(() => false), []);
  useEffect(() => {      // L347 (tab vibeloop4): a new campaign starts with the brand being worked on, only while adworks.brandSwitch is on and that brand is still active
    if (existing || copyOf || !bsOn.data || !brands.data || d.brandId) return;
    const b = savedBrand(); if (b && brands.data.some(x => x.id === b && x.status === 'active')) setD(x => ({ ...x, brandId: b }));
  }, [bsOn.data, brands.data]);
  // A company's campaign needs a brand (the server refuses it otherwise): asked for at the first step, filled in when there is only one
  const noBrand = adv.needsBrand === true && !d.brandId;
  useEffect(() => { const one = brands.data?.filter(b => b.status === 'active') ?? []; if (noBrand && one.length === 1) setD(x => x.brandId ? x : { ...x, brandId: one[0].id }); }, [noBrand, brands.data]);
  const lrn = useLoad(() => api<{ items: { id: string; name: string }[] }>('/business/learn-route/listings').then(r => r.items).catch(() => [] as { id: string; name: string }[]), []);      // R186 Learn Route ads (learnRouteAds + learnRouteAdsWeb, OFF: 404)
  const [est, setEst] = useState<{ estimate: number | null; atLeast: string | null; note: string; audience?: Audience } | null>(null);
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD({ ...d, [k]: v });
  const list = (s: string) => s.split(',').map(x => x.trim()).filter(Boolean);
  const allowed = useAllowed().data, free = d.pricing === 'free', freeRules = rulesOf(allowed, d.giftId), badWords = wordsProblem(d.words ?? NO_WORDS);
  const budget = free ? 0 : Math.round(Number(d.budget) * 100), cap = !free && d.dailyCap ? Math.round(Number(d.dailyCap) * 100) : null;
  const body = () => ({ name: d.name.trim().length >= 2 ? d.name.trim() : defaultName(d.objective, d.start), type: d.type, objective: d.objective, postId: d.type === 'sponsored_post' ? d.postId.trim() || null : null,
    ...(free && d.giftId ? { giftId: d.giftId } : {}), creative: { ...wordsBody(d.words ?? NO_WORDS), ...(d.url ? { url: d.url.trim() } : {}), ...(d.brandId ? { brandId: d.brandId } : {}), ...(d.type === 'profile_promotion' && d.learnRouteId ? { learnRouteId: d.learnRouteId } : {}), ...(d.objective === 'app_installs' ? { ...(d.androidUrl ? { androidUrl: d.androidUrl.trim() } : {}), ...(d.iosUrl ? { iosUrl: d.iosUrl.trim() } : {}) } : {}) }, pricing: d.pricing, budget, dailyCap: cap, startAt: fromIstInput(d.start), endAt: fromIstInput(d.end),
    targeting: { countries: [...INDIA_ONLY], interests: list(d.interests), adultsOnly: d.adultsOnly, ...extraToTargeting(d.extra) }, placements: d.placements });
  // a new ad starts with what can be sent now: the free one while paid ads are closed. Once, and only while nobody chose.
  const began = useRef(false); useEffect(() => { if (!allowed || began.current) return; began.current = true; const w = firstWay(allowed); if (existing || copyOf || w === 'paid') return;
    setD(x => { const r = chooseWay(x, w, allowed, fromIstInput(x.start), fromIstInput(x.end)); return { ...r.d, end: toIstInput(r.end) }; }); }, [allowed]);      // eslint-disable-line react-hooks/exhaustive-deps
  const again = useRef(sameTry()).current;
  const save = () => a.run(async () => {
    if (badWords) { setStep(0); throw new Error(badWords); }
    if (noBrand) { setStep(0); if (mode === 'everything') setStop(BRAND_STOP); throw new Error(brands.data?.length ? 'Choose the brand this campaign is for.' : 'Add a brand first: Company page, Brands.'); }
    // Vibe Reach §06: a material change to a campaign that was reviewed goes back to review; show the money difference first
    if (existing && !free && existing.pricing !== 'free' && (budget !== existing.budget || (cap ?? null) !== (existing.dailyCap ?? null))) {
      const diff = budget - existing.budget;
      if (!await ask(`Budget ${rupees(existing.budget)} → ${rupees(budget)} (${diff >= 0 ? '+' : '−'}${rupees(Math.abs(diff))})${(cap ?? null) !== (existing.dailyCap ?? null) ? `, daily cap ${rupees(existing.dailyCap)} → ${rupees(cap)}` : ''}.\n\nNothing is charged now. When you resubmit, the new budget must be available in your wallet, and you're only charged for real delivery.`, 'Continue')) return;
    }
    const c = existing ? await api<Campaign>(`/business/campaigns/${existing.id}`, { method: 'PUT', body: body() }) : await api<Campaign>('/business/campaigns', { method: 'POST', body: again(body()) });
    try { localStorage.removeItem(key); } catch { /* blocked */ }      // saved on the server now
    go(`/campaigns/${c.id}`);
  });
  const minBudget = adv.policy?.minBudget;
  return (
    <section data-mscreen="CampaignWizard" className="page narrow">
      <h1>{existing ? `Edit “${existing.name}”` : 'New campaign'}{dirty && <> <span className="dirty-dot" role="img" aria-label="Unsaved changes" title="Unsaved changes" /></>}</h1>
      {found && <p className="notice" role="status">You have an unfinished {existing ? 'change to this campaign' : 'campaign'} from {when(found.at)}. <button type="button" className="btn btn--link" onClick={() => { setD(found.d); setFound(null); }}>Continue it</button> <button type="button" className="btn btn--link" onClick={() => { try { localStorage.removeItem(key); } catch { /* blocked */ } setFound(null); }}>Start fresh</button></p>}
      {!existing && <div className="tabs" role="tablist" aria-label="Setup mode">{(g21 ? ['quick', 'advanced', 'everything'] as const : ['quick', 'advanced'] as const).map(m => <button key={m} type="button" role="tab" aria-selected={mode === m} className={mode === m ? 'on' : ''} onClick={() => { setMode(m); if (m === 'quick' && step === 1) setStep(2); if (m === 'everything') setStop(0); }}>{m === 'quick' ? 'Quick setup' : m === 'advanced' ? 'Advanced' : 'Everything (21 steps)'}</button>)}</div>}
      {mode === 'everything' && <div className="guidebar" role="status"><div><b>{guideLabel(stop)}</b><span className="muted small"> {noBrand && stop >= BRAND_STOP ? brands.data?.length ? 'Choose the brand first. Your company needs one for every campaign.' : 'Your company has no brand yet. Add one on the Company page, then come back.' : noField ? 'This campaign does not need it. Go on to the next step.' : GUIDE[stop].hint}</span></div>
        <div className="row"><button type="button" className="btn" disabled={stop === 0} onClick={() => setStop(clampStop(stop - 1))}>Back</button><button type="button" className="btn btn--primary" disabled={stop === GUIDE.length - 1 || (noBrand && stop >= BRAND_STOP)} onClick={() => setStop(clampStop(stop + 1))}>Next</button></div></div>}
      <ol className="steps" aria-label="Steps">{STEPS.map((s, i) => !order.includes(i) ? null : <li key={s} aria-current={i === step ? 'step' : undefined} className={i === step ? 'on' : i < step ? 'done' : ''}><button type="button" onClick={() => setStep(i)}>{order.indexOf(i) + 1}. {s}</button></li>)}</ol>
      <form ref={formRef} className="card" onSubmit={e => { e.preventDefault(); if (step < STEPS.length - 1) nextStep(); else save(); }} onInput={clearInvalid} onChange={clearInvalid}>
        {step === 0 && <>
          <PayPick a={allowed} d={d} start={d.start ? fromIstInput(d.start) : 0} end={d.end ? fromIstInput(d.end) : 0} set={(x, end) => setD({ ...x, end: end ? toIstInput(end) : x.end })} />
          {!existing && tpl.data?.templates.length ? <div className="row" style={{ marginBottom: 12 }}>{tpl.data.templates.filter(t => !adv.policy?.goalsOff?.includes(t.objective)).map(t => <button type="button" key={t.objective} className="btn" onClick={() => setD({ ...d, objective: t.objective, ...(free ? {} : { pricing: t.pricing, placements: t.placements }) })}>{t.name}</button>)}</div> : null}
          {adv.needsBrand && brands.data && !brands.data.length ? <p className="notice" role="status">Your company has no brand yet. A campaign needs one. <a href="#/company">Add a brand on the Company page</a>.</p> : null}
          {brands.data?.length ? <Field label={adv.needsBrand ? 'Brand *' : 'Brand'} hint={adv.needsBrand ? 'Your company’s budgets are kept for each brand.' : 'Shown as the advertiser on the ad. Leave as your business if unsure.'}><select value={d.brandId} required={adv.needsBrand === true} onChange={e => set('brandId', e.target.value)}><option value="">{adv.needsBrand ? 'Choose the brand' : adv.businessName}</option>{brands.data.map(b => <option key={b.id} value={b.id}>{b.name}{b.verified ? ' (verified)' : ''}</option>)}</select></Field> : null}
          <Field label="Campaign name" hint="Optional. Left empty, it's named after the objective and start date."><input value={d.name} onChange={e => set('name', e.target.value)} maxLength={120} /></Field>
          <Field label="What are you promoting?"><select value={d.type === 'profile_promotion' && d.learnRouteId ? `lr:${d.learnRouteId}` : d.type} onChange={e => { const v = e.target.value; setD({ ...d, type: v.startsWith('lr:') ? 'profile_promotion' : v, learnRouteId: v.startsWith('lr:') ? v.slice(3) : '' }); }}><option value="profile_promotion">Your Glow profile</option><option value="sponsored_post">One of your Glow posts</option>{lrn.data?.map(l => <option key={l.id} value={`lr:${l.id}`}>{`Learn Route: ${l.name}`}</option>)}{d.learnRouteId && lrn.data && !lrn.data.some(l => l.id === d.learnRouteId) ? <option value={`lr:${d.learnRouteId}`}>A Learn Route listing that is not open now</option> : null}</select></Field>
          {d.type === 'sponsored_post' && simple && <PickOwn what="posts" label="Which post? *" now={d.postId ? [d.postId] : []} set={x => set('postId', x[0] ?? '')} />}
          {d.type === 'sponsored_post' && !simple && <Field label="Post ID *" hint="Open the post in Glow → Share → Copy ID. It must be your own visible post."><input value={d.postId} onChange={e => set('postId', e.target.value)} required maxLength={40} /></Field>}
          <Field label="Goal" hint={goalHint(d.objective)}><select value={d.objective} onChange={e => set('objective', e.target.value)}>{goalsOffered(adv.policy?.goalsOff, d.objective).map(([g, label]) => <option key={g} value={g}>{label}</option>)}</select></Field>
          <Field label="Landing page (optional)" hint="https:// only; checked by review"><input type="url" value={d.url} onChange={e => set('url', e.target.value)} pattern="https://.*" /></Field>
          <LinkHelp a={allowed} url={d.url} pick={url => set('url', url)} />
          <AdWords a={allowed} w={d.words ?? NO_WORDS} set={w => set('words', w)} video={d.type === 'sponsored_post'} picture={d.type === 'sponsored_post'} />
          {d.objective === 'app_installs' && <div className="grid2">
            <Field label="Google Play link" hint="https://play.google.com/store/apps/details?id=…"><input type="url" value={d.androidUrl} onChange={e => set('androidUrl', e.target.value)} pattern="https://play\.google\.com/.*" /></Field>
            <Field label="App Store link" hint="https://apps.apple.com/…"><input type="url" value={d.iosUrl} onChange={e => set('iosUrl', e.target.value)} pattern="https://apps\.apple\.com/.*" /></Field>
          </div>}
        </>}
        {step === 1 && <>
          {aud.data?.length ? <Field label="Saved audiences"><select defaultValue="" onChange={e => { const p = aud.data!.find(x => x.id === e.target.value); if (p) setD({ ...d, interests: ((p.targeting.interests as string[]) ?? []).join(', '), adultsOnly: !!p.targeting.adultsOnly }); }}><option value="">Choose…</option>{aud.data.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field> : null}
          <Field label="Country" hint="Ads run in India only. Narrow by state or PIN below."><input value="India" readOnly aria-readonly="true" /></Field>
          {notOnlyIndia(d.countries) ? <p className="notice" role="status">This campaign targeted {d.countries}. Saving it changes the audience to India only.</p> : null}
          <Field label="Interests (max 10)" hint="Matches interests people chose themselves. Messages, moods, health and other sensitive data are never used."><input value={d.interests} onChange={e => set('interests', e.target.value)} /></Field>
          <label className="check"><input type="checkbox" checked={d.adultsOnly} onChange={e => set('adultsOnly', e.target.checked)} /> Adults (18+) only</label>
          {!existing && !free ? <Bundles pick={b => setD({ ...d, placements: b.placements, budget: String(b.price / 100), dailyCap: '', end: toIstInput(fromIstInput(d.start || toIstInput(Date.now() + 3600_000)) + b.days * 86_400_000) })} /> : null}
          {/* Hush placements are listed only when LoopVib has switched at least one on (approved Hush ad-free policy otherwise) */}
          {(([['Glow', PLACEMENTS.map(p => [p, PLACE_LABEL[p] ?? p])]] as [string, (readonly [string, string])[]][]).concat(HUSH_PLACEMENTS.some(([p]) => (adv.policy?.placements ?? []).includes(p)) ? [['Hush', HUSH_PLACEMENTS.map(x => [x[0], x[1]] as const)]] : [])).map(([app, opts]) => (
            <fieldset key={app} className="field"><legend className="field__label">{app} placements</legend>
              {opts.map(([p, label]) => { const on = (adv.policy?.placements ?? ['feed', 'explore']).includes(p) && (!free || !freeRules || freeRules.places.includes(p));  // admin policy decides what's offered
                return <label key={p} className="check" style={on ? undefined : { opacity: 0.6 }}><input type="checkbox" disabled={!on} checked={on && d.placements.includes(p)} onChange={e => set('placements', e.target.checked ? [...d.placements, p] : d.placements.filter(x => x !== p))} /> {label}{on ? '' : free && (adv.policy?.placements ?? ['feed', 'explore']).includes(p) ? ' — Not for free ads' : ' — Turned off by LoopVib'}</label>; })}
            </fieldset>))}
          <TargetingExtra x={d.extra} set={x => set('extra', x)} radius={adv.policy?.radius} />
          <p className="muted small">Ads never appear inside conversations, calls or locked chats, and never use messages, contacts or other private data. Hush placements are billed and reported separately. Under-18s never see ads targeted to them.</p>
          <div className="row">
            <button type="button" className="btn" onClick={() => api<typeof est>('/business/campaigns/estimate', { method: 'POST', body: { targeting: { countries: [...INDIA_ONLY], interests: list(d.interests), adultsOnly: d.adultsOnly, ...extraToTargeting(d.extra) } } }).then(setEst).catch(() => setEst({ estimate: null, atLeast: null, note: 'No estimate right now.' }))}>Estimate audience</button>
            {audOn && <button type="button" className="btn btn--link" onClick={async () => { const name = await askText('Name this audience', 'Save audience'); if (name && name.length >= 2) api('/business/audiences', { method: 'POST', body: { name, targeting: { countries: [...INDIA_ONLY], interests: list(d.interests), adultsOnly: d.adultsOnly } } }).then(aud.reload).catch(() => undefined); }}>Save as audience</button>}
          </div>
          {est ? <div role="status">
            {est.audience && bucketStep(est.audience) ? <div key={bucketStep(est.audience)} className="gauge" role="meter" aria-label="Audience size" aria-valuemin={1} aria-valuemax={BUCKETS.length} aria-valuenow={bucketStep(est.audience)!} aria-valuetext={est.audience.bucket}>
              {BUCKETS.map((b, i) => <i key={b} className={i < bucketStep(est.audience!)! ? 'on' : ''} />)}</div> : null}
            <p className="small">{audienceText(est.audience) ?? (est.atLeast ? `Fewer than ${est.atLeast.replace(/^fewer than /, '')} accounts match: too few to show.` : est.estimate != null ? `At least ${num(est.estimate)} accounts match today.` : '')} <span className="muted">{est.note}</span></p></div> : null}
        </>}
        {step === 2 && <>
          {free ? <FreeFacts r={freeRules} /> : <><Field label="Pricing"><select value={d.pricing} onChange={e => set('pricing', e.target.value)}><option value="cpm">Pay per 1,000 views (CPM)</option><option value="fixed">Fixed budget</option></select></Field>
          <Field label="Total budget (₹) *" hint={minBudget ? `Minimum ${rupees(minBudget)}` : undefined}><input type="number" min={1} step="0.01" value={d.budget} onChange={e => set('budget', e.target.value)} required /></Field>
          <Field label="Daily cap (₹, optional)"><input type="number" min={1} step="0.01" value={d.dailyCap} onChange={e => set('dailyCap', e.target.value)} /></Field></>}
          <div className="grid2">
            <Field label="Starts (IST)"><input type="datetime-local" value={d.start} onChange={e => set('start', e.target.value)} required /></Field>
            <Field label="Ends (IST)" hint={`At most ${free && freeRules ? freeRules.days : 90} days`}><input type="datetime-local" value={d.end} onChange={e => set('end', e.target.value)} required /></Field>
          </div>
          <HolidayNote start={d.start} end={d.end} />
          {free ? null : <><QuotePanel body={quoteBody(d, budget, cap, d.start ? fromIstInput(d.start) : null, d.end ? fromIstInput(d.end) : null, extraToTargeting(d.extra))} />
          <ReachPanel body={quoteBody(d, budget, cap, d.start ? fromIstInput(d.start) : null, d.end ? fromIstInput(d.end) : null, extraToTargeting(d.extra))} /></>}
        </>}
        {step === 3 && <div>
          <h2>Review</h2>
          <dl className="dl">
            <div><dt>Name</dt><dd>{d.name || '—'}</dd></div><div><dt>Promoting</dt><dd>{d.type === 'sponsored_post' ? `Post ${d.postId}` : d.learnRouteId ? `Learn Route: ${lrn.data?.find(l => l.id === d.learnRouteId)?.name ?? 'your listing'}` : 'Your profile'}</dd></div>
            <div><dt>Goal</dt><dd>{goalLabel(d.objective)}</dd></div><div><dt>Placements</dt><dd>{placeNames(d.placements) || '—'}</dd></div>
            <div><dt>Audience</dt><dd>India{d.interests && ` · ${d.interests}`}{d.adultsOnly && ' · 18+'}</dd></div>
            {[['Where', placeText(extraToTargeting(d.extra))], ['For', peopleText(extraToTargeting(d.extra))]].map(([k, v]) => v ? <div key={k}><dt>{k}</dt><dd>{v}</dd></div> : null)}
            {timesOut(d.extra.times ?? noTimes) ? <div><dt>Times</dt><dd>Only at the times you chose</dd></div> : null}
            <div><dt>Budget</dt><dd>{free ? d.giftId ? 'Gift from LoopVib: nothing to pay' : 'Free ad: nothing to pay' : `${rupees(budget)} · ${priceWords(d.pricing)}`}{cap ? ` · daily cap ${rupees(cap)}` : ''}</dd></div>
            <div><dt>Schedule</dt><dd>{d.start && d.end ? `${when(fromIstInput(d.start))} → ${when(fromIstInput(d.end))}` : '—'}</dd></div>
          </dl>
          {d.words?.tagline || d.words?.offer ? <dl className="dl"><div><dt>Words</dt><dd>{[d.words.tagline, d.words.offer].filter(Boolean).join(' · ')}</dd></div></dl> : null}
          {free ? <><FreeFacts r={freeRules} /><p className="muted small">Saving creates a draft. Open it and send it for review when it is ready.</p></> : <div className="notice">Saving creates a <b>draft</b> — nothing is charged. When you submit, the budget must be available in your ad wallet; spend is charged only for real, valid delivery, and unspent budget stays in your wallet. Reach and clicks are estimates, never guaranteed. The CPM rate is locked when staff approve.</div>}
        </div>}
        <FormError err={a.err} />
        <div className="row">
          {step > 0 && <button type="button" className="btn" onClick={() => setStep(order[Math.max(order.indexOf(step) - 1, 0)])}>Back</button>}
          <span className="grow" />
          <button type="button" className="btn btn--link" onClick={() => go(existing ? `/campaigns/${existing.id}` : '/campaigns')}>Cancel</button>
          <button className="btn btn--primary" disabled={a.busy} onClick={jumpToInvalid}>{step < STEPS.length - 1 ? 'Next' : a.busy ? 'Saving…' : existing ? 'Save changes' : 'Save draft'}</button>
        </div>
      </form>
    </section>
  );
}

/** Vibe Reach §06 duplicate: a new draft with the same settings (creatives are copied from the library separately). */
export function CampaignDuplicate({ id, adv }: { id: string; adv: Advertiser }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  return <div data-mscreen="CampaignDuplicate"><Gate q={q}>{c => <CampaignWizard adv={adv} copyOf={c} />}</Gate></div>;
}

export function CampaignEdit({ id, adv }: { id: string; adv: Advertiser }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  return <Gate q={q}>{c => ['draft', 'changes', 'rejected'].includes(c.status) ? <div data-mscreen="CampaignEdit"><CampaignWizard existing={c} adv={adv} /></div>
    : <section data-mscreen="CampaignEdit" className="page"><Empty title="This campaign can’t be edited">Only drafts or campaigns sent back for changes can be edited. Pause it, or create a new one.</Empty></section>}</Gate>;
}

/** Screen 14: the report counts live, so its age is the time it was loaded. */
function Fresh({ of, reload }: { of: unknown; reload: () => void }) {
  const at = useMemo(() => Date.now(), [of]);      // eslint-disable-line react-hooks/exhaustive-deps
  return <p className="muted small">Numbers as of {when(at)}. <button className="btn btn--link" onClick={reload}>Update</button></p>;
}

export function CampaignDetail({ id }: { id: string }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  const a = useAction();
  const act = (action: CampaignAction) => a.run(async () => { await CAMPAIGN_ACTION[action](id); q.reload(); });
  const allowed = useAllowed().data;
  const shop = useLoad(loadOptions, []), hold = shows(shop.data, 'hold');      // the hold card takes the place of Pause and Resume
  return (
    <Gate q={q}>{c => (
      <section data-mscreen="CampaignDetail" className="page">
        <p><a href="#/campaigns" className="back-link"><Icon name="back" size={14} /> Campaigns</a> · <a href={`#/campaigns/${c.id}/preview`}>Full-screen preview</a> · <span className="muted small">ID {c.id}</span> <CopyButton text={c.id} label="Copy ID" /></p>
        <div className="page__head"><h1>{c.name} <SayStatus c={c} /></h1>
          <div className="row">
            {shows(shop.data, 'groups') ? <button className="btn" onClick={() => go(`/campaigns/${id}/groups`)}>Ad groups</button> : null}
            <button className="btn" onClick={() => go(`/campaigns/${id}/duplicate`)}>Duplicate</button>
            {['draft', 'changes', 'rejected'].includes(c.status) && <><button className="btn" onClick={() => go(`/campaigns/${id}/edit`)}>Edit</button><button className="btn btn--primary" disabled={a.busy} onClick={() => act('submit')}>Submit for review</button></>}
            {!hold && ['approved', 'active'].includes(c.status) && <button className="btn" disabled={a.busy} onClick={() => act('pause')}>Pause</button>}
            {!hold && c.status === 'paused' && <button className="btn btn--primary" disabled={a.busy} onClick={() => act('resume')}>Resume</button>}
            {canArchive(c.status) && <button className="btn" disabled={a.busy} onClick={() => act('archive')}>Archive</button>}
            {c.status === 'archived' && <button className="btn" disabled={a.busy} onClick={() => act('unarchive')}>Bring back</button>}
            {!['completed', 'cancelled', 'archived'].includes(c.status) && <button className="btn btn--danger" disabled={a.busy} onClick={async () => { if (await ask(c.pricing === 'free' ? 'Stop this ad for good?' : 'Stop this campaign for good? Unspent budget stays in your wallet.', 'Stop campaign')) act('cancel'); }}>Stop</button>}
          </div>
        </div>
        <FormError err={a.err} />
        {hold && <HoldCard c={c} done={q.reload} />}
        {c.reviewNote && !(hold && c.state?.key === 'stopped') && <div className="notice">Reviewer note: {c.reviewNote}</div>}
        {c.status === 'rejected' && <AppealBox kind="campaign" id={c.id} />}
        <RunAgain c={c} done={q.reload} />
        <SameCampaign key={c.status} c={c} />
        <div className="stats">
          {c.pricing === 'free' ? <Stat label={c.label ?? 'Free ad'} value="Free" note={c.free?.viewsADay ? `At most ${num(c.free.viewsADay)} views a day` : 'Nothing is charged'} /> : <Stat label="Spent" value={rupees(c.spent)} note={`of ${rupees(c.budget)} · ${rupees(c.remaining)} left`} />}
          <Stat label="Impressions" value={num(c.impressions)} />
          <Stat label="Unique reach" value={c.reach == null ? 'Fewer than 50' : num(c.reach)} note={c.reach == null ? undefined : c.reachNote} />
          <Stat label="Clicks" value={num(c.clicks)} note={c.ctr == null ? undefined : `Click rate ${(c.ctr * 100).toFixed(2)}%`} />
          {c.refunded > 0 && <Stat label="Refunded" value={rupees(c.refunded)} />}
        </div>
        {c.status === 'archived' && <div className="notice">Archived: hidden from your campaign list, kept for reports and invoices.</div>}
        {c.pricing === 'free' ? null : <BudgetChange c={c} done={q.reload} />}
        <WhatWorked id={c.id} />
        {['approved', 'active', 'paused'].includes(c.status) ? <VersionsCard id={c.id} /> : null}
        <GoalResult id={id} /><EarnedStat id={id} />
        <WindowReport id={id} />
        {c.pricing === 'cpm' && !['completed', 'cancelled', 'rejected'].includes(c.status) ? <FreqCap id={id} /> : null}
        {!['completed', 'cancelled', 'archived'].includes(c.status) ? <RulesCard id={c.id} free={c.pricing === 'free'} /> : null}
        <DeliveryCard id={c.id} />
        <AudienceReport id={c.id} />
        {c.pricing === 'free' ? null : <><NotCharged invalid={c.invalid} />
        <OutcomeBilling c={c} /></>}{/* R135 §8: only while features.adsOutcomeBilling is on */}
        <h2>By day (IST)</h2>
        {c.byDay.length ? (<>
          <div className="table-wrap"><table><thead><tr><th scope="col">Day</th><th scope="col">Impressions</th><th scope="col">Clicks</th><th scope="col">Spend</th></tr></thead>
            <tbody>{c.byDay.map(r => <tr key={r.day}><td className="nowrap">{dayOf(r.day)}</td><td>{num(r.impressions)}</td><td>{num(r.clicks)}</td><td>{rupees(r.spend)}</td></tr>)}</tbody></table></div>
          <button className="btn" disabled={a.busy} onClick={() => a.run(() => download(`/business/campaigns/${c.id}/report.csv`, `campaign-${c.id}-report.csv`))}>Full report CSV</button>
          <button className="btn" onClick={() => saveBlob(new Blob([toCsv(dailyRows(c.byDay))], { type: 'text/csv' }), `campaign-${c.id}-daily.csv`)}>Export CSV</button>
          {/* R114 port (owner 28 Nov): the same daily rows as Excel, and as a printable page for "Save as PDF" */}
          <button className="btn" onClick={() => saveBlob(toXlsx(dailyRows(c.byDay).map(r => ({ ...r, spend_inr: Number(r.spend_inr) })), 'Daily'), `campaign-${c.id}-daily.xlsx`)}>Excel</button>
          <button className="btn" onClick={() => printPdf(`Campaign report: ${c.name}`, dailyRows(c.byDay), 'By day (IST)')}>PDF</button>
        </>) : c.impressions === null && mayHaveRun(c) ? <Empty title="No days to show">Days with too few viewers aren’t shown.{c.pricing === 'free' ? '' : ' What you spent is above.'}</Empty> : <Empty title="No delivery yet">Numbers appear once the campaign is approved and starts showing.</Empty>}
        <p className="muted small">{c.metricsNote}</p>
        <p className="muted small">{KIND_NOTE}</p>
        <Fresh of={c} reload={q.reload} />
        <Creatives campaign={c} />
        <AskAd a={allowed} c={c} />
        <Versions id={c.id} />
        <h2>Settings</h2>
        <dl className="dl">
          <div><dt>Schedule</dt><dd>{when(c.startAt)} → {when(c.endAt)}</dd></div><div><dt>Placements</dt><dd>{placeNames(c.placements)}</dd></div>
          <div><dt>Pricing</dt><dd>{c.label ?? priceWords(c.pricing)}{c.cpmRate ? ` · your price stays ${rupees(c.cpmRate)} per 1,000 views` : ''}{c.dailyCap ? ` · daily cap ${rupees(c.dailyCap)}` : ''}</dd></div>
          <div><dt>Audience</dt><dd>{countriesLabel(c.targeting.countries)}{((c.targeting.interests as string[]) ?? []).length ? ` · ${(c.targeting.interests as string[]).join(', ')}` : ''}{c.targeting.adultsOnly ? ' · 18+ only' : ''}</dd></div>
          {placeText(c.targeting) ? <div><dt>Where</dt><dd>{placeText(c.targeting)}</dd></div> : null}
          {peopleText(c.targeting) ? <div><dt>For</dt><dd>{peopleText(c.targeting)}</dd></div> : null}
          {timesText(c.targeting.slots) ? <div><dt>Times (India)</dt><dd>{timesText(c.targeting.slots)}</dd></div> : null}
        </dl>
      </section>
    )}</Gate>
  );
}

/** HGV2-25 (#313) + R113 batch 4: what changed, when and by whom (vibeloop8 GET /business/campaigns/{id}/versions, newest first, one full
 *  snapshot per step). Each step lists the fields that changed against the step before it. "by" is shown exactly as the server gives it
 *  (your own handle for your steps, "LoopVib review" otherwise). Hidden on servers without it. */
function Versions({ id }: { id: string }) {
  const q = useLoad(() => api<Version[]>(`/business/campaigns/${id}/versions`).then(r => Array.isArray(r) ? r : []).catch(() => [] as Version[]), [id]);
  if (!q.data?.length) return null;
  return (<>
    <h2>History</h2>
    <div data-mscreen="Versions" className="table-wrap"><table><thead><tr><th scope="col">What</th><th scope="col">Who</th><th scope="col">When (IST)</th><th scope="col">Note</th><th scope="col">Changes</th></tr></thead>
      <tbody>{withDiffs(q.data).map((v, i) => <tr key={`${v.at}-${i}`}><td>{v.action}</td><td>{v.by}</td><td>{when(v.at)}</td><td className="small">{v.note || '—'}</td>
        <td className="small">{v.changes === null ? <span className="muted">First version</span> : !v.changes.length ? <span className="muted">No field changes</span>
          : <ul className="diff">{v.changes.map(c => <li key={c.field} className={`diff__${c.kind}`}><b>{c.label}</b>{c.kind === 'added' ? <> added: {c.after}</> : c.kind === 'removed' ? <> removed (was {c.before})</>
            : <> <del>{c.before}</del> <span aria-hidden="true">→</span><span className="sr"> changed to</span> <ins>{c.after}</ins></>}</li>)}</ul>}</td></tr>)}</tbody></table></div>
  </>);
}

/** HGV2-25 (#313) creative library: every creative across your campaigns; copy one into another campaign (it's reviewed again).
 *  R113 batch 4: GET /business/creatives?before=<at>&limit=… → {items, next}; "Load more" asks for the page before `next`. An older
 *  server answering with a plain list is shown as one page; a server without the library (404/405) shows a short note only. */
type CreativePage = { items: Creative[]; next: number | string | null } | null;
const creativePage = (before: number | string | null) => api<Creative[] | { items: Creative[]; next: number | string | null }>(`/business/creatives?limit=60${before != null ? `&before=${encodeURIComponent(String(before))}` : ''}`)
  .then(r => Array.isArray(r) ? { items: r, next: null } : { items: r.items ?? [], next: r.next ?? null })
  .catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null; throw e; });
export function Library({ studio = false, magic = false }: { studio?: boolean; magic?: boolean } = {}) {   const [made, setMade] = useState(0);   // R132: Studio creatives only while adworks.studioCreatives is on
  const q = useLoad<CreativePage>(() => creativePage(null), []);
  const cs = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const a = useAction(); const more = useAction(); const [msg, setMsg] = useState<string | null>(null);
  const loadMore = (pg: { items: Creative[]; next: number | string | null }) => more.run(async () => { const r = await creativePage(pg.next);
    if (r) { const seen = new Set(pg.items.map(x => x.id)); q.setData({ items: [...pg.items, ...r.items.filter(x => !seen.has(x.id))], next: r.next !== pg.next ? r.next : null }); } });   // a repeated cursor ends the list
  return (
    <section data-mscreen="Library" className="page">
      <h1>Creative library</h1>
      {magic && <MagicPicture onSaved={() => setMade(n => n + 1)} />}
      {studio && <StudioCreatives key={made} />}
      {q.error ? <Gate q={q}>{() => null}</Gate> : q.loading && !q.data ? <Loading rows={4} label="Loading your creatives" />
      : !q.data ? <p className="muted">Your creatives are in each campaign.</p>
      : !q.data.items.length ? <Empty title="No creatives yet">Creatives you add to campaigns appear here.</Empty> : (<>
        <div className="cards">{q.data.items.map(cr => (
          <article key={cr.id} className="card creative">
            <div className="creative__preview"><span className="sponsored">Sponsored</span>{cr.media?.[0]?.url && <img src={mediaSrc(firstPicture(cr.media))} alt="" loading="lazy" />}<b>{cr.title || '(no headline)'}</b><p>{cr.body}</p><WordsOn w={cr} /></div>
            <p><Status s={cr.status} /> <span className="muted small">{formatLabel(cr.format)}</span></p>
            <Field label="Use in campaign"><select defaultValue="" onChange={e => { const cid = e.target.value; if (cid) a.run(async () => { await api(`/business/creatives/${cr.id}/copy`, { method: 'POST', body: { campaignId: cid } }); setMsg('Copied as a draft — submit it for review in that campaign.'); }); }}>
              <option value="">Choose a campaign…</option>{(cs.data ?? []).filter(c => ['draft', 'changes', 'rejected', 'approved', 'active', 'paused'].includes(c.status)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          </article>))}</div>
        {q.data.next != null && <p><button className="btn" disabled={more.busy} aria-busy={more.busy} onClick={() => q.data && loadMore(q.data)}>{more.busy ? 'Loading…' : 'Load more'}</button></p>}
        <FormError err={more.err} /></>)}
      {msg && <p className="notice" role="status">{msg}</p>}<FormError err={a.err} />
    </section>
  );
}

// ================= creatives =================
function Creatives({ campaign }: { campaign: Campaign }) {
  const q = useLoad(() => api<Creative[] | { creatives: Creative[]; gap?: { from: number; until: number } | null }>(`/business/campaigns/${campaign.id}/creatives`).then(r => Array.isArray(r) ? { creatives: r, gap: null } : { creatives: r.creatives ?? [], gap: r.gap }), [campaign.id]);
  const [open, setOpen] = useState(false); const [edit, setEdit] = useState<Creative | null>(null);
  const a = useAction(), top = useRef<HTMLDivElement>(null);
  useEffect(() => { if (edit) top.current?.scrollIntoView({ block: 'start' }); }, [edit]);
  const editable = !['completed', 'cancelled'].includes(campaign.status);
  const allowed = useAllowed().data;
  return (<div data-mscreen="Creatives" ref={top}>
    <div className="page__head"><h2>Creatives</h2>{editable && <button className="btn" onClick={() => { setEdit(null); setOpen(!open); }}>{open ? 'Close' : 'Add creative'}</button>}</div>
    {open && <CreativeForm cid={campaign.id} name={campaign.name} allowed={allowed} free={campaign.pricing === 'free'} giftId={String(campaign.creative?.giftId ?? '')} done={() => { setOpen(false); q.reload(); }} />}
    {edit && <CreativeForm key={edit.id} edit={edit} close={() => setEdit(null)} cid={campaign.id} name={campaign.name} allowed={allowed} free={campaign.pricing === 'free'} giftId={String(campaign.creative?.giftId ?? '')} done={() => { setEdit(null); q.reload(); }} />}
    <FormError err={a.err} />
    <Gate q={q}>{({ creatives: list, gap }) => list.length ? (<>
      {gap && editable && <p className="notice" role="status">From {when(gap.from)} until {when(gap.until)} no version is shown, so the ad rests then.</p>}
      <div className="cards">{list.map(cr => (
        <article key={cr.id} className="card creative">
          <div className="creative__preview" aria-label="Preview">
            <span className="sponsored">Sponsored</span>
            {cr.media?.[0]?.url && <img src={mediaSrc(firstPicture(cr.media))} alt={cr.alt ?? ''} loading="lazy" />}
            <b>{cr.title || '(no headline)'}</b><p>{cr.body}</p><WordsOn w={cr} /><span className="cta">{cr.cta}</span>
          </div>
          <AdEffectsPick id={cr.id} picture={cr.media?.[0]?.url ? mediaSrc(firstPicture(cr.media)) : undefined} />{/* adEffects (OFF): nothing shows until admin turns it on */}
          <p><Status s={cr.status} /> <span className="muted small">{formatLabel(cr.format)}</span></p>
          {cr.reviewNote && <p className="small">Reviewer: {cr.reviewNote}</p>}
          {cr.status === 'rejected' && <AppealBox kind="creative" id={cr.id} />}
          <VersionDates cr={cr} c={campaign} open={!!allowed?.versionDates && editable} done={q.reload} />
          <div className="row">
            {['draft', 'rejected', 'changes'].includes(cr.status) && <button className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api(`/business/creatives/${cr.id}/submit`, { method: 'POST' }); q.reload(); })}>Submit for review</button>}
            {editable && <button className="btn btn--link" disabled={a.busy} onClick={() => { setOpen(false); setEdit(cr); }}>Edit</button>}
            {editable && list.length < 10 && <button className="btn btn--link" disabled={a.busy} onClick={() => a.run(async () => { await api(`/business/creatives/${cr.id}/copy`, { method: 'POST', body: { campaignId: campaign.id } }); q.reload(); })}>Make a copy</button>}
            <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask('Delete this creative?', 'Delete')) a.run(async () => { await api(`/business/creatives/${cr.id}`, { method: 'DELETE' }); q.reload(); }); }}>Delete</button>
          </div>
        </article>))}</div></>
    ) : <Empty title="No creatives">Without creatives the campaign shows your post or profile as-is.</Empty>}</Gate>
  </div>);
}

function CreativeForm({ cid, name, allowed, free, giftId, done, edit, close }: { cid: string; name: string; allowed: Allowed | null | undefined; free: boolean; giftId: string; done: () => void; /** a saved version to change */ edit?: Creative; close?: () => void }) {
  const [f, setF] = useState<VersionForm>(() => edit ? formOf(edit, mediaSrc, toIstInput) : NEW_VERSION);
  const only = free ? rulesOf(allowed, giftId)?.formats ?? null : null, wordsNow = f.words ?? NO_WORDS;
  useEffect(() => { if (only?.length && !only.includes(f.format)) setF(cur => ({ ...cur, format: only[0], cta: ctaFor(only[0], cur.cta) })); }, [only?.join()]);      // eslint-disable-line react-hooks/exhaustive-deps
  const formats = useLoad(() => api<{ promotions?: { formats?: Record<string, unknown> } }>('/app-config').then(c => c.promotions?.formats ?? {}).catch(() => null), []);
  const isEvent = f.format === 'event', isGroup = f.format === 'group_invite', isBanner = f.format === 'banner_ad', isJob = f.format === 'job_ad', isShop = f.format === 'product_ad' || f.format === 'collection_ad', isService = f.format === 'service_ad';
  const shopIds = (f.productIds ?? '').split(/[\s,]+/).filter(Boolean);
  const ev = { name: f.evName, place: f.evPlace, startAt: f.evStart ? fromIstInput(f.evStart) : null };
  const { media: _m, ...words } = f;      // pictures and videos are added again
  const [kept, sent] = useKept(edit ? `ad.${cid}.${edit.id}` : `ad.${cid}`, words, d => setF(cur => ({ ...cur, ...d })));
  const problem = isEvent ? eventProblem(ev) : isBanner ? bannerProblem(f.title, f.body) : isGroup && !f.groupId.trim() ? 'Give the ID of a public group you run.' : isJob && !(f.jobId ?? '').trim() ? 'Give the ID of an open job of your business.'
    : f.format === 'product_ad' && shopIds.length !== 1 ? 'Give the ID of one item of your store.' : f.format === 'collection_ad' && (shopIds.length < 2 || shopIds.length > 6) ? 'Give 2–6 item IDs of your store.'
    : isService && !(f.serviceId ?? '').trim() ? 'Give the ID of one of your services.' : wordsProblem(wordsNow);
  const opts = useLoad(loadOptions, []), looks = shows(opts.data, 'formatPage');
  const a = useAction(); const simple = useSimple();
  const storyPages = opts.data?.storyPages ?? 1, most = f.format === 'audio' ? 2 : f.format === 'blink' ? storyPages : 10;
  const up = useAction(); const many = f.format === 'carousel' || f.format === 'audio' || (f.format === 'blink' && storyPages > 1); const cards = f.format === 'carousel' || (f.format === 'blink' && many); const isText = f.format === 'text'; const isAudio = f.format === 'audio';
  const needsUrl = ['image', 'video', 'carousel'].includes(f.format) && !PROFILE_BUTTONS.includes(f.cta) && !allowed?.linkCheck;
  const headMax = isBanner ? 40 : 80, hc = counter(f.title.length, headMax);   // R113: headline counter
  // R113: the picker's types, shared by the drop zone (dropped files go through the same upload as picked ones)
  const accept = isAudio ? 'audio/mpeg,audio/mp4,audio/x-m4a,audio/wav,audio/ogg,image/jpeg,image/png,image/webp' : isEvent || isGroup || isBanner || f.format === 'image' || f.format === 'lead_form' ? 'image/jpeg,image/png,image/webp,image/gif' : 'image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm';
  const [over, setOver] = useState(false); const [dropErr, setDropErr] = useState<string | null>(null);
  const [size, setSize] = useState<SizeKey>('1:1');   // R114: framing guide only (CreativeIn has no size field; nothing is sent)
  const add = (files: File[]) => up.run(async () => {
    const done: typeof f.media = []; for (const fl of files) { const r = await uploadMedia(fl); done.push({ id: r.id, url: r.url, name: fl.name, ...(fl.type.startsWith('image/') ? { local: await readAsDataUrl(fl) } : {}) }); }
    setF(cur => ({ ...cur, media: many ? [...cur.media, ...done].slice(0, most) : done.slice(0, 1) }));
  });
  return (
    <div className={simple && !looks ? 'beside' : undefined}><form data-mscreen="CreativeForm" className="card" onSubmit={e => { e.preventDefault(); if (problem) return; a.run(async () => {
      await api(edit ? `/business/creatives/${edit.id}` : `/business/campaigns/${cid}/creatives`, { method: edit ? 'PUT' : 'POST', body: { format: f.format, title: f.title, body: f.body, cta: f.cta, url: f.url,
        media: f.media.map(m => ({ mediaId: m.id, ...(cards && m.headline?.trim() ? { headline: m.headline.trim() } : {}), ...(m.link ? { url: m.link } : {}) })), leadForm: f.format === 'lead_form' ? { fields: f.fields, privacyUrl: f.privacyUrl, ...(f.thankYou ? { thankYou: f.thankYou } : {}) } : null, style: isText ? f.style : null, ...wordsBody(wordsNow),
        ...(isEvent ? { event: { name: ev.name.trim(), place: ev.place.trim(), startAt: ev.startAt } } : {}), ...(isGroup ? { groupId: f.groupId.trim() } : {}), ...(isJob ? { jobId: (f.jobId ?? '').trim() } : {}), ...(f.format === 'product_ad' ? { productId: shopIds[0] } : {}), ...(f.format === 'collection_ad' ? { productIds: shopIds } : {}), ...(isService ? { serviceId: (f.serviceId ?? '').trim() } : {}) } });
      sent(); done();
    }); }}>{edit && <h3>Change this version</h3>}{edit && changeNote(edit.status) && <p className="notice">{changeNote(edit.status)}</p>}{kept}
      {looks ? <LookPick now={f.format} on={x => (!only || only.includes(x)) && (opts.data?.looks ? opts.data.looks.includes(x) : !formats.data || formatOn(formats.data, x))} pick={x => setF({ ...f, format: x, cta: ctaFor(x, f.cta) })} title={f.title} body={f.body} cta={f.cta} photo={f.media.find(m => m.local)?.local} words={wordsBody(wordsNow)} /> : null}
      <div className="grid2">
        {looks ? null : <Field label="Format"><select value={f.format} onChange={e => setF({ ...f, format: e.target.value, cta: ctaFor(e.target.value, f.cta) })}>{FORMATS.filter(x => !only || only.includes(x)).map(x => <option key={x} value={x}>{formatLabel(x)}{(NEW_FORMATS as readonly string[]).includes(x) && formats.data && !formatOn(formats.data, x) ? ' (not showing yet)' : ''}</option>)}</select></Field>}
        <Field label="Button" hint={f.format === 'click_to_chat' ? 'Click-to-chat ads always use “Message us”.' : isGroup ? 'Group invites always use “Join group”.' : undefined}><select value={f.cta} disabled={f.format === 'click_to_chat' || isGroup} onChange={e => setF({ ...f, cta: e.target.value })}>{[...CTAS, ...(allowed?.moreButtons ?? [])].filter(x => x === f.cta || (x !== 'Join group' && x !== 'Message us')).map(x => <option key={x}>{x}</option>)}</select></Field>
        <div><Field label={isBanner ? 'Banner line *' : 'Headline'} hint={isBanner ? '2–40 characters' : undefined}><input value={f.title} onChange={e => setF({ ...f, title: e.target.value })} maxLength={headMax} required={isBanner} aria-describedby="cf-head-count" /></Field>
          <span id="cf-head-count" className={`counter${hc.near ? ' counter--near' : ''}`} aria-live="polite">{hc.text}</span></div>
        <Field label={needsUrl ? 'Landing page *' : 'Landing page'} hint="https:// only"><input type="url" required={needsUrl} value={f.url} onChange={e => setF({ ...f, url: e.target.value })} pattern="https://.*" /></Field>
      </div>
      <Field label="Text" hint={isBanner ? 'At most 90 characters on a banner' : undefined}><textarea value={f.body} onChange={e => setF({ ...f, body: e.target.value })} maxLength={isBanner ? 90 : 500} rows={isBanner ? 2 : 3} /></Field>
      <CaptionChecks title={f.title} body={f.body} />
      <LinkHelp a={allowed} url={f.url} pick={url => setF(cur => ({ ...cur, url }))} />
      <AdWords a={allowed} w={wordsNow} set={words => setF(cur => ({ ...cur, words }))} video={['video', 'flick', 'blink'].includes(f.format)} picture={!isText && !isAudio} />
      {(NEW_FORMATS as readonly string[]).includes(f.format) && formats.data && !formatOn(formats.data, f.format) && <div className="notice">LoopVib hasn't switched {formatLabel(f.format).toLowerCase()} ads on yet. You can prepare and submit this one; it only shows once they're on and it's approved.</div>}
      {isEvent && <fieldset className="field"><legend className="field__label">The event</legend><div className="grid2">
        <Field label="Event name *"><input value={f.evName} onChange={e => setF({ ...f, evName: e.target.value })} maxLength={80} required /></Field>
        <Field label="Where *" hint="A venue or “Online”. Never a home address."><input value={f.evPlace} onChange={e => setF({ ...f, evPlace: e.target.value })} maxLength={120} required /></Field>
        <Field label="Event starts (IST) *" hint="In the next 12 months. The ad stops once the event starts."><input type="datetime-local" value={f.evStart} onChange={e => setF({ ...f, evStart: e.target.value })} required /></Field>
      </div></fieldset>}
      {isShop && simple && <PickOwn what="items" label={f.format === 'product_ad' ? 'Which item? *' : 'Which items? Choose 2 to 6 *'} now={shopIds} most={f.format === 'product_ad' ? 1 : 6} set={x => setF(cur => ({ ...cur, productIds: x.join(',') }))} />}
      {isShop && !simple && <Field label="Store item IDs *" hint={f.format === 'product_ad' ? 'One item of your own store that is on sale. The ad stops if it goes off sale.' : '2–6 items of your own store, separated by commas. The ad stops if one goes off sale.'}><input value={f.productIds ?? ''} onChange={e => setF({ ...f, productIds: e.target.value })} maxLength={300} required /></Field>}
      {isService && <Field label="Service ID *" hint="One of your active services. Only a verified provider's services can be advertised."><input value={f.serviceId ?? ''} onChange={e => setF({ ...f, serviceId: e.target.value })} maxLength={40} required /></Field>}
      {isJob && <Field label="Job ID *" hint="The ID of an open job your business posted. The ad stops when the job closes or its last day passes."><input value={f.jobId ?? ''} onChange={e => setF({ ...f, jobId: e.target.value })} maxLength={40} required /></Field>}
      {isGroup && <Field label="Group ID *" hint="The ID of a public group you own or admin. The ad stops if the group goes private or you stop running it."><input value={f.groupId} onChange={e => setF({ ...f, groupId: e.target.value })} maxLength={40} required /></Field>}
      {isText && <Field label="Text style" hint="A professional layout for a text-only ad"><div className="row">{TEXT_STYLES.map(x => <label key={x} className="check"><input type="radio" name="style" checked={f.style === x} onChange={() => setF({ ...f, style: x })} /> {x}</label>)}</div></Field>}
      {/* R113: one live preview for every format (text ads keep their style); plain text only — React escapes it */}
      {!looks && !simple && (f.title || f.body) && <div className={`creative__preview${isText ? ` textad textad--${f.style}` : ' textad'}`} role="group" aria-label="Preview">{f.title && <b>{f.title}</b>}{f.body && <p>{f.body}</p>}<WordsOn w={wordsBody(wordsNow)} />
        {(!isText || f.url) && <span key={f.cta} className="btn btn--primary">{f.cta}</span>}</div>}
      {!isText && <Field label={isAudio ? 'Sound (MP3/M4A/WAV, up to 60 s) * + optional cover photo' : f.format === 'blink' && many ? `Pages of the story (1–${most}), in this order *` : many ? 'Images (2–10) *' : f.format === 'video' || f.format === 'flick' ? 'Video *' : isEvent || isGroup || isBanner || f.format === 'image' || f.format === 'lead_form' ? 'Photo *' : 'Image or video *'} hint={`${isEvent || isGroup || isBanner || f.format === 'image' || f.format === 'lead_form' ? 'JPEG, PNG, WebP or GIF up to 5 MB.' : 'JPEG, PNG, WebP, GIF up to 5 MB, or MP4/MOV/WebM up to 50 MB.'} Files are safety-scanned and location data is removed.`}>
        <div className={`drop${over ? ' drop--over' : ''}`} onDragOver={e => { if (up.busy) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={e => { e.preventDefault(); setOver(false); if (up.busy) return; const fs = [...e.dataTransfer.files]; const ok = fs.filter(x => accepts(accept, x));
            if (!ok.length) { setDropErr(fs.length ? 'That file type isn’t accepted here. Use one of the types listed for this field.' : null); return; }
            setDropErr(ok.length < fs.length ? fs.length - ok.length === 1 ? '1 file was left out: its type isn’t accepted.' : `${fs.length - ok.length} files were left out: their type isn’t accepted.` : null); add(many ? ok : ok.slice(0, 1)); }}>
          <span className="drop__hint muted small" aria-hidden="true">Drag {many ? 'files' : 'a file'} here, or</span>
          <input type="file" accept={accept} multiple={many} disabled={up.busy}
            onChange={e => { const files = [...(e.target.files ?? [])]; e.target.value = ''; setDropErr(null); add(files); }} />
        </div>
      </Field>}
      {!isText && <StudioPick format={f.format} taken={f.media.map(m => m.id)} add={m => setF(cur => ({ ...cur, media: many ? [...cur.media, m].slice(0, most) : [m] }))} />}
      {!isText && !isAudio && <SizeGuide value={size} set={setSize} src={f.media.find(m => m.local)?.local} busy={up.busy} cut={file => up.run(async () => { const old = f.media.find(m => m.local)?.id, r = await uploadMedia(file), local = await readAsDataUrl(file); setF(cur => ({ ...cur, media: cur.media.map(m => m.id === old ? { ...m, id: r.id, url: r.url, name: file.name, local } : m) })); })} />}
      {up.busy && <p className="muted small" role="status">Uploading…</p>}<FormError err={up.err} /><FormError err={dropErr} />
      {f.media.length > 0 && <ul className="thumbs">{f.media.map((m, i) => <li key={m.id}><span>{m.name}</span>{cards ? <input aria-label={`Words on ${f.format === 'blink' ? 'page' : 'card'} ${i + 1} (optional)`} placeholder={`Words on ${f.format === 'blink' ? 'page' : 'card'} ${i + 1} (optional)`} maxLength={60} value={m.headline ?? ''} onChange={e => setF(cur => ({ ...cur, media: cur.media.map(x => x.id === m.id ? { ...x, headline: e.target.value } : x) }))} /> : null}<button type="button" className="btn btn--link" onClick={() => { setF(cur => ({ ...cur, media: cur.media.filter(x => x.id !== m.id) })); }}>Remove<span className="sr"> {m.name}</span></button></li>)}</ul>}
      {f.format === 'lead_form' && <fieldset className="field"><legend className="field__label">Fields people are asked for (each person reviews and consents before sending)</legend>
        {['name', 'phone', 'email', 'city'].map(x => <label key={x} className="check"><input type="checkbox" checked={f.fields.includes(x)} onChange={e => setF({ ...f, fields: e.target.checked ? [...f.fields, x] : f.fields.filter(y => y !== x) })} /> {x}</label>)}
        <Field label="Your privacy policy URL *"><input type="url" value={f.privacyUrl} onChange={e => setF({ ...f, privacyUrl: e.target.value })} pattern="https://.*" required /></Field>
      </fieldset>}
      {problem && (f.evName || f.evPlace || f.evStart || f.title || f.groupId) ? <p className="muted small" role="status">{problem}</p> : null}
      <FormError err={a.err} />
      <div className="row"><button className="btn btn--primary" disabled={a.busy || up.busy || !!problem}>{a.busy ? 'Saving…' : edit ? 'Save the change' : 'Save creative'}</button>{close && <button type="button" className="btn btn--link" onClick={close}>Cancel</button>}</div>
    </form>
    {simple && !looks ? <LiveAd name={name} title={f.title} body={f.body} cta={isText && !f.url ? undefined : f.cta} picture={f.media.find(m => m.local)?.local} textStyle={isText ? f.style : null} words={wordsBody(wordsNow)} /> : null}</div>
  );
}

// ================= leads =================
// RAJI Outreach leads (replied / waiting / stopped). GET /rji/outreach/leads answers 404 while rjiOutreach is OFF: then nothing shows.
type OutreachLead = { id: string; name: string; handle: string; sentAt: number; stage: 'replied' | 'waiting' | 'stopped' };
const OUTREACH_STAGE: Record<string, string> = { replied: 'Replied', waiting: 'Waiting', stopped: 'Stopped offers' };
export function OutreachLeads() {
  const q = useLoad(() => api<{ items: OutreachLead[] }>('/rji/outreach/leads').catch(() => null), []);
  const items = q.data?.items; if (!items) return null;
  return <div className="card" data-outreach-leads>
    <h2>RAJI Outreach</h2>
    {!items.length ? <p className="muted small">Nobody reached yet.</p> : <table className="table"><thead><tr><th>Business</th><th>Sent</th><th>Stage</th></tr></thead>
      <tbody>{items.map(l => <tr key={l.id}><td>{l.name} <span className="muted">{l.handle}</span></td><td>{new Date(l.sentAt).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{OUTREACH_STAGE[l.stage] ?? l.stage}</td></tr>)}</tbody></table>}
  </div>;
}
export function Leads() {
  const q = useLoad(() => api<{ leads: Lead[]; retentionDays: number }>('/business/leads'), []);
  // R113 batch 4: stages. Owners change them (PATCH, owner only on the server too); team members see the pill read-only.
  const org = useLoad(() => api<{ myRole?: string }>('/org').catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return 'none' as const; return null; }), []);
  const owner = canSetStage(org.data); const st = useAction(); const [stErr, setStErr] = useState<{ id: string; text: string } | null>(null);
  const setStage = (l: Lead, stage: Stage) => st.run(async () => { setStErr(null);
    try { const r = await api<{ id: string; stage: string }>(`/business/leads/${encodeURIComponent(l.id)}`, { method: 'PATCH', body: { stage } });
      q.setData(cur => cur && { ...cur, leads: cur.leads.map(x => x.id === l.id ? { ...x, stage: r.stage } : x) }); }   // shown only once the server has saved it
    catch (e) { setStErr({ id: l.id, text: e instanceof ApiError ? stageError(e.status) : stageError(0) }); } });
  // R113: the export reads every page from the server (X-Next-Cursor, 1,000 a page), not just the rows on screen. The total isn't known
  // up front, so the bar is indeterminate and the text counts what has arrived.
  const ex = useAction(); const [got, setGot] = useState(0); const [pages, setPages] = useState(0);
  const exportAll = (kind: 'csv' | 'xlsx' | 'pdf' = 'csv') => ex.run(async () => {
    const all: Lead[] = []; let cur: string | null = null, n = 0; setGot(0); setPages(0);
    const seen = new Set<string>();
    do { const box: { next: string | null } = { next: null };
      const r: { leads: Lead[] } = await api<{ leads: Lead[] }>(`/business/leads?limit=1000${cur ? `&before=${encodeURIComponent(cur)}` : ''}`, { onHeaders: h => { box.next = h.get('X-Next-Cursor'); } });
      all.push(...r.leads); n += 1; setGot(all.length); setPages(n); if (box.next && seen.has(box.next)) break; if (box.next) seen.add(box.next); cur = box.next;   // a repeated cursor would loop for ever (vibeloop5 LOW)
    } while (cur && n < 1000);
    const staged = hasStages(all);   // R113 batch 4: the stage column only when the server sends stages
    const rows = all.map(l => leadRow({ id: l.id, campaign: l.campaignId, received_ist: when(l.at), ...(staged ? { stage: stageOf(l) } : {}) }, l.fields ?? {}));
    if (kind === 'xlsx') saveBlob(toXlsx(rows, 'Leads'), 'leads.xlsx');   // R114 port: Excel and PDF beside CSV, same rows
    else if (kind === 'pdf') { if (!printPdf('Leads', rows, `${rows.length} leads`)) throw new Error('Allow pop-ups for this site to print or save as PDF.'); }
    else saveBlob(new Blob([toCsv(rows)], { type: 'text/csv' }), 'leads.csv');
  });
  return (
    <section data-mscreen="Leads" className="page">
      <h1>Leads</h1>
      <p className="muted">Only people who chose to send you their details through your own lead form. LoopVib never sells or shares personal data. Every view and export is logged.</p>
      <Gate q={q}>{r => r.leads.length ? (<>
        <div className="row"><span className="muted small">{r.leads.length} leads · deleted automatically after {r.retentionDays} days</span><span className="grow" />
          <button className="btn" disabled={ex.busy} aria-busy={ex.busy} onClick={() => exportAll('csv')}>{ex.busy ? 'Exporting…' : 'Export CSV'}</button>
          <button className="btn" disabled={ex.busy} onClick={() => exportAll('xlsx')}>Excel</button><button className="btn" disabled={ex.busy} onClick={() => exportAll('pdf')}>PDF</button></div>
        {ex.busy && <div className="export-progress" role="status"><div className="progress" role="progressbar" aria-label="Exporting leads" aria-busy="true" aria-valuetext={`${got} leads fetched`}><i /></div>
          <span className="small muted">{got} leads fetched{pages > 1 ? ` · page ${pages}` : ''}…</span></div>}
        <FormError err={ex.err} />
        <div className="table-wrap"><table><thead><tr><th scope="col">Received (IST)</th><th scope="col">Campaign</th>{hasStages(r.leads) && <th scope="col">Stage</th>}<th scope="col">Details</th></tr></thead>
          <tbody>{r.leads.map(l => { const s0 = stageOf(l); return <tr key={l.id}><td>{when(l.at)}</td><td><a href={`#/campaigns/${l.campaignId}`}>{l.campaignId.slice(0, 8)}</a></td>
            {hasStages(r.leads) && <td><span key={s0} className={`pill stage ${stagePill(s0)}`}>{STAGE_LABEL[s0]}</span>
              {owner && <label className="stage__set"><span className="sr">Change stage of lead received {when(l.at)}</span><select value={s0} disabled={st.busy} onChange={e => setStage(l, e.target.value as Stage)}>
                {STAGES.map(x => <option key={x} value={x}>{STAGE_LABEL[x]}</option>)}</select></label>}
              {stErr?.id === l.id && <p className="form-err small" role="alert"><AlertLogo />{stErr.text}</p>}</td>}
            <td>{Object.entries(l.fields).map(([k, v]) => <div key={k}><span className="muted">{k}:</span> {v}</div>)}<LeadChatBtn lid={l.id} /></td></tr>; })}</tbody></table></div>
      </>) : <Empty title="No leads yet">Add a lead-form creative to a campaign to collect consented enquiries.</Empty>}</Gate>
      <OutreachLeads />
    </section>
  );
}

// ================= billing, wallet, invoices =================
export function BillingPage({ adv, refresh }: { adv: Advertiser; refresh: () => void }) {
  const b = useLoad(() => api<Billing>('/business/billing'), []);
  const [amt, setAmt] = useState(String((adv.policy?.minTopup ?? 50000) / 100));
  const top = useAction(); const save = useAction();
  const topupOn = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => pageOn(c?.features, 'adworks.walletTopup') && payShown(c, 'ad_topup')).catch(() => false), []).data === true;   // 12 Dec sweep
  const [gstin, setGstin] = useState<string | null>(null); const [cap, setCap] = useState<string | null>(null);
  // L1485 (vibeloop9): a promo code gives ad credit; the box shows only while LoopVib has adCoupons on. Owner only on the server (biz_access).
  const promoOn = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => c?.features?.adCoupons === true).catch(() => false), []);
  const [code, setCode] = useState(''); const promo = useAction(); const [gotPromo, setGotPromo] = useState<number | null>(null);
  const redeem = () => promo.run(async () => {
    const r = await api<{ credited: number }>('/business/promo', { method: 'POST', body: { code: code.trim() } });
    setGotPromo(r.credited); setCode(''); refresh();
  });
  const topup = () => top.run(async () => {
    const r = await api<{ orderId: string; payUrl: string | null; testMode?: boolean }>('/business/wallet/topup', { method: 'POST', body: { amount: Math.round(Number(amt) * 100) } });
    try { sessionStorage.setItem('vibeloop.adworks.pendingOrder', r.orderId); } catch { /* ignore */ }
    // Checkout opens in a new tab; this tab waits on the result page, which asks the server (never the redirect) whether it was paid.
    if (r.payUrl) {
      const w = window.open(r.payUrl, '_blank');  // ('noopener' would make open() return null, so detach the opener by hand)
      if (!w) { window.location.assign(r.payUrl); return; }
      w.opener = null;
    }
    go(`/billing/result?order=${encodeURIComponent(r.orderId)}`);
  });
  return (
    <section data-mscreen="BillingPage" className="page">
      <h1>Billing</h1>
      <div className="stats"><Stat label="Ad wallet" value={rupees(adv.wallet)} />{typeof b.data?.spentThisMonth === 'number' && <Stat label="Spent this month" value={rupees(b.data.spentThisMonth)} note={b.data.spendLimitMonth != null ? `Cap ${rupees(b.data.spendLimitMonth)}` : undefined} />}{b.data && <Stat label="Spendable" value={rupees(b.data.spendable)} note="Wallet plus any approved credit line" />}{b.data?.setAside != null ? <><Stat label="Set aside" value={rupees(b.data.setAside)} note="What your campaigns may still spend" /><Stat label="Free for a new campaign" value={rupees(b.data.freeForNew ?? 0)} /></> : null}{b.data?.creditLimit ? <Stat label="Credit line" value={rupees(b.data.creditLimit)} note={b.data.creditTermsDays ? `Invoices are due in ${b.data.creditTermsDays} days` : undefined} /> : null}</div>
      {(topupOn || promoOn.data) && <div className="card">
        <h2>{topupOn ? 'Add funds' : 'Ad credit'}</h2>
        {topupOn && <p className="muted small">Prepaid ad credit for your own Glow campaigns only — not transferable and can’t be cashed out. Your wallet is credited only after the payment provider confirms the payment to our server (closing the payment page doesn’t charge twice; retrying reuses nothing that was paid). Test mode until LoopVib enables live payments.</p>}
        {topupOn && <div className="row row--field">
          <Field label="Amount (₹)"><input type="number" min={1} step="1" value={amt} onChange={e => setAmt(e.target.value)} /></Field>
          {<button className="btn btn--primary" disabled={top.busy || adv.status !== 'verified'} onClick={topup}>{top.busy ? 'Opening checkout…' : `Pay ${rupees(Math.round(Number(amt) * 100) || 0)}`}</button>}
        </div>}
        {topupOn && adv.policy && <p className="muted small">Minimum {rupees(adv.policy.minTopup)}</p>}
        {topupOn && adv.status !== 'verified' && <p className="small">Available once your business is verified.</p>}
        {promoOn.data && <form className="row" onSubmit={e => { e.preventDefault(); redeem(); }}>
          <Field label="Promo code" hint="Ad credit from LoopVib. It pays for ads only and can’t be refunded or cashed out."><input value={code} onChange={e => setCode(e.target.value)} maxLength={40} autoComplete="off" /></Field>
          <button className="btn" disabled={promo.busy || code.trim().length < 4}>{promo.busy ? 'Checking…' : 'Use code'}</button>
        </form>}
        {promo.err && <FormError err={promo.err} />}
        {gotPromo != null && <p className="small" role="status">{rupees(gotPromo)} of promo credit was added to your ad wallet.</p>}
        <FormError err={top.err} />
      </div>}
      <AutoTopup min={adv.policy?.minTopup ?? 50000} pay={topupOn} />
      <Gate q={b}>{bd => (
        <form className="card" onSubmit={e => { e.preventDefault(); save.run(async () => {
          b.setData(await api<Billing>('/business/billing', { method: 'PUT', body: { gstin: gstin ?? bd.gstin ?? '', stateCode: bd.stateCode ?? '', spendLimitMonth: cap == null ? bd.spendLimitMonth ?? null : cap.trim() === '' ? null : Math.round(Number(cap) * 100),
            rechargeOn: false, rechargeBelow: 0, rechargeAmount: 0 } }));
        }); }}>
          <h2>Tax details and spend cap</h2>
          <Field label="GSTIN (optional)" hint="Add it to get GST tax invoices with input credit."><input value={gstin ?? bd.gstin ?? ''} onChange={e => setGstin(e.target.value.toUpperCase())} maxLength={15} /></Field>
          <Field label="Monthly spend cap (₹, optional)" hint="Ads pause for the rest of the month once this much is spent. Leave empty for no cap."><input type="number" min={0} step="1" value={cap ?? (bd.spendLimitMonth != null ? String(bd.spendLimitMonth / 100) : '')} onChange={e => setCap(e.target.value)} /></Field>
          <FormError err={save.err} />
          <button className="btn" disabled={save.busy}>{save.busy ? 'Saving…' : 'Save'}</button>
        </form>
      )}</Gate>
      <h2>Wallet history</h2>
      {adv.walletHistory?.length ? (
        <div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">Type</th><th scope="col">Amount</th><th scope="col">Note</th></tr></thead>
          <tbody>{adv.walletHistory.map((e, i) => <tr key={i}><td className="nowrap">{when(e.at)}</td><td className="nowrap">{movedText(e.kind)}</td><td className={e.amount < 0 ? 'neg' : 'pos'}>{rupees(e.amount)}</td>
            <td className="small">{e.campaignId ? <a href={`#/campaigns/${e.campaignId}`}>Campaign</a> : null}{movedWhy(e)}</td></tr>)}</tbody></table></div>
      ) : <Empty title="No wallet activity yet" />}
      <button className="btn btn--link" onClick={refresh}>Refresh balance</button>
      <Refunds adv={adv} />
      <LeadCharges />
    </section>
  );
}

/** Lead charges (vl5 lead_price.py): what the wallet paid for leads, deposits and refunds. Hidden while lead billing is off (404). */
function LeadCharges() {
  const q = useLoad(() => api<{ items: { at: number; kind: string; amount: number; form: string; formId: string | null }[]; summary: { leads: number; spentPaise: number; refundedPaise: number } }>('/me/leads/purchases').catch(() => null), []);
  if (!q.data) return null;
  const d = q.data;
  return (<div data-mscreen="LeadCharges">
    <h2>Lead charges</h2>
    <p className="muted small">Last 30 days: {d.summary.leads} leads, {rupees(d.summary.spentPaise)} spent, {rupees(d.summary.refundedPaise)} refunded.</p>
    {d.items.length ? <div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">What</th><th scope="col">Form</th><th scope="col">Amount</th></tr></thead>
      <tbody>{d.items.map((x, i) => <tr key={i}><td className="nowrap">{when(x.at)}</td><td>{x.kind === 'lead' ? 'Lead' : x.kind === 'refund' ? 'Refund' : 'Deposit'}</td><td>{x.form || '—'}</td><td className={x.amount < 0 ? 'neg' : 'pos'}>{rupees(x.amount)}</td></tr>)}</tbody></table></div>
      : <Empty title="No lead charges yet" />}
  </div>);
}

/** Refund requests for wallet top-ups (PR #340 /me/refund-requests). Finance reviews each one; spent budget can't be refunded.
 *  Hidden on servers without the endpoint. */
const REASONS: [string, string][] = [['duplicate_charge', 'Charged twice'], ['accidental', 'Paid by mistake'], ['cancelled_service', 'Stopped advertising'], ['not_received', 'Money not added'], ['other', 'Something else']];
function Refunds({ adv }: { adv: Advertiser }) {
  const q = useLoad(() => api<unknown>('/me/refund-requests').then(r => (Array.isArray(r) ? r : (r as { requests?: unknown[] }).requests ?? []) as { id: string; ticket: string; orderId: string; orderAmount: number | null; reason: string; status: string; refund: { amount: number } | null; message?: string | null }[]).catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null; throw e; }), []);
  const [order, setOrder] = useState(''); const [reason, setReason] = useState('duplicate_charge'); const [note, setNote] = useState(''); const a = useAction();
  const [kept, sent] = useKept('refund', { order, reason, note }, d => { setOrder(d.order); setReason(d.reason); setNote(d.note); });
  if (q.data === null && !q.loading && !q.error) return null;  // older server
  const topups = (adv.walletHistory ?? []).filter(e => e.kind === 'topup' && e.orderId);
  return (<div data-mscreen="Refunds">
    <h2>Refunds</h2>
    <form className="card" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/me/refund-requests', { method: 'POST', body: { orderId: order, reason, note } }); sent(); setOrder(''); setReason('duplicate_charge'); setNote(''); q.reload(); }); }}>
      {kept}<p className="muted small">Ask for a refund of a wallet top-up. Finance reviews each request (usually within 3 working days); budget already spent on delivered ads can’t be refunded. Requests are accepted for a limited time after payment.</p>
      <div className="grid2">
        <Field label="Top-up"><select value={order} onChange={e => setOrder(e.target.value)} required><option value="">Choose…</option>{topups.map(t => <option key={t.orderId!} value={t.orderId!}>{rupees(t.amount)} · {day(t.at)}</option>)}</select></Field>
        <Field label="Reason"><select value={reason} onChange={e => setReason(e.target.value)}>{REASONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
      </div>
      <Field label="Details (optional)"><textarea value={note} onChange={e => setNote(e.target.value)} maxLength={1000} rows={2} /></Field>
      <FormError err={a.err} /><button className="btn" disabled={a.busy || !order}>{a.busy ? 'Sending…' : 'Request refund'}</button>
    </form>
    <Gate q={q}>{rs => rs && rs.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Ticket</th><th scope="col">Order</th><th scope="col">Reason</th><th scope="col">Progress</th><th scope="col">Refunded</th></tr></thead>
      <tbody>{rs.map(r => <tr key={r.id}><td>{r.ticket}</td><td className="small">{r.orderId.slice(0, 10)} · {rupees(r.orderAmount)}</td><td>{r.reason.replace(/_/g, ' ')}</td>
        <td><ol className="timeline" aria-label={`Refund request ${r.ticket} progress`}>{refundSteps(r.status).map(st => <li key={st.key} className={`timeline__${st.state}`} aria-current={st.state === 'current' ? 'step' : undefined}>{st.label}</li>)}</ol>
          {r.message && <p className="muted small">{r.message}</p>}</td><td>{r.refund ? rupees(r.refund.amount) : '—'}</td></tr>)}</tbody></table></div> : <Empty title="No refund requests" />}</Gate>
  </div>);
}

/** Shown after returning from the provider. It never trusts the redirect: it re-reads the wallet from the server. */
export function PaymentResult({ refresh, adv }: { refresh: () => void; adv: Advertiser }) {
  const order = new URLSearchParams(location.hash.split('?')[1] ?? '').get('order') ?? (() => { try { return sessionStorage.getItem('vibeloop.adworks.pendingOrder'); } catch { return null; } })();
  // Server-side order status (GET /me/orders/{id}, PR for vlq #249). Older servers answer 404 → fall back to the wallet entry.
  const q = useLoad(() => order ? api<{ status: string; amount: number; canRetry: boolean; statusNote?: string | null }>(`/me/orders/${encodeURIComponent(order)}`).catch(() => null) : Promise.resolve(null), [order]);
  const retry = useAction();
  const credited = adv.walletHistory?.some(e => e.orderId === order && e.kind === 'topup');
  const status = credited ? 'paid' : q.data?.status ?? 'pending';
  const again = () => { refresh(); q.reload(); };
  const reopen = () => retry.run(async () => {
    const r = await api<{ payUrl: string }>(`/me/orders/${encodeURIComponent(order ?? '')}/retry`, { method: 'POST' });
    const w = window.open(r.payUrl, '_blank'); if (w) w.opener = null; else window.location.assign(r.payUrl);
  });
  return (
    <section data-mscreen="PaymentResult" className="page narrow">
      <div className="card" role="status" aria-live="polite">
        {status === 'paid' ? <><h1>Payment confirmed</h1><p>{rupees(adv.walletHistory?.find(e => e.orderId === order && e.kind === 'topup')?.amount ?? q.data?.amount)} {credited ? 'was added to your ad wallet.' : 'is confirmed; your wallet updates in a moment.'}</p>
            {!credited && <button className="btn" onClick={again}>Refresh wallet</button>}</>
          : status === 'failed' || status === 'expired' || status === 'cancelled' ? <><h1>Payment {status === 'failed' ? 'failed' : status}</h1><p>Nothing was charged for this attempt. If money left your account, your bank returns it automatically — or contact support with the reference below.</p>
            <div className="row"><button className="btn btn--primary" onClick={() => go('/billing')}>Try again</button></div></>
          : <><h1>{q.data?.statusNote && !q.data.canRetry ? 'We couldn’t confirm this payment yet' : 'Waiting for confirmation'}</h1><p>{q.data?.statusNote ?? 'We add funds only after the payment provider confirms it to our server. This usually takes a few seconds. If you closed the payment page you can reopen it — you won’t be charged twice.'}</p>
            <div className="row"><button className="btn btn--primary" onClick={again}>Check again</button>
              {q.data?.canRetry && <button className="btn" disabled={retry.busy} onClick={reopen}>Open payment again</button>}
              <button className="btn" onClick={() => go('/billing')}>Back to billing</button></div><FormError err={retry.err} /></>}
        {order && <p className="muted small">Order reference: <code>{order}</code>. Questions? <SupportMail subject={`Ad wallet payment ${order}`} /></p>}
      </div>
    </section>
  );
}

export function Invoices() {
  const q = useLoad(() => api<{ invoices: Invoice[] }>('/business/invoices'), []);
  return (
    <section data-mscreen="Invoices" className="page">
      <h1>Invoices</h1>
      <p className="muted">Monthly invoices for ad spend (tax invoices when GST applies, credit notes for refunds).</p>
      <Gate q={q}>{r => r.invoices.length ? (
        <div className="table-wrap"><table><thead><tr><th scope="col">Number</th><th scope="col">Month</th><th scope="col">Type</th><th scope="col">Taxable</th><th scope="col">Tax</th><th scope="col">Total</th><th scope="col"><span className="sr">Details</span></th></tr></thead>
          <tbody>{r.invoices.map(i => <InvoiceRow key={i.id} i={i} />)}</tbody></table></div>
      ) : <Empty title="No invoices yet">Invoices are issued after a month with ad spend.</Empty>}</Gate>
    </section>
  );
}

/** R113: an invoice row opens in place to its tax summary (from the list) and its lines (the invoice's own GET, read once on first open). */
function InvoiceRow({ i }: { i: Invoice }) {
  const [open, setOpen] = useState(false); const [lines, setLines] = useState<Invoice['lines'] | null>(null); const a = useAction();
  const toggle = () => { setOpen(!open); if (!open && lines === null && !a.busy) a.run(async () => setLines((await api<Invoice>(`/business/invoices/${i.id}`)).lines ?? [])); };
  const more = `inv-more-${i.id}`;
  return (<>
    <tr><td><a href={`#/invoices/${i.id}`}>{i.number}</a></td><td>{i.month}</td><td>{i.kind.replace('_', ' ')}</td><td>{rupees(i.taxable)}</td><td>{rupees(i.tax)}</td><td>{rupees(i.gross)}</td>
      <td><button type="button" className="btn btn--link btn--sm" aria-expanded={open} aria-controls={more} onClick={toggle}>{open ? 'Hide' : 'Details'}<span className="sr"> for {i.number}</span></button></td></tr>
    {open && <tr id={more} className="inv-more"><td colSpan={7}>
      <dl className="dl">
        <div><dt>Taxable</dt><dd>{rupees(i.taxable)}</dd></div>
        {i.cgst > 0 && <div><dt>CGST</dt><dd>{rupees(i.cgst)}</dd></div>}{i.sgst > 0 && <div><dt>SGST</dt><dd>{rupees(i.sgst)}</dd></div>}{i.igst > 0 && <div><dt>IGST</dt><dd>{rupees(i.igst)}</dd></div>}
        <div><dt>Total</dt><dd>{rupees(i.gross)}</dd></div>
        <div><dt>Tax invoice</dt><dd>{i.taxInvoice ? `Yes${i.buyerGstin ? ` · GSTIN ${i.buyerGstin}` : ''}` : 'No'}</dd></div>
        <div><dt>Place of supply</dt><dd>{i.placeOfSupply || '—'}</dd></div>
        <div><dt>Issued (IST)</dt><dd>{day(i.at)}{i.dueAt ? ` · due ${day(i.dueAt)}` : ''}</dd></div>
      </dl>
      {a.busy ? <Loading rows={1} label="Loading invoice lines" /> : lines?.length ? <ul className="list small">{lines.map((l, k) => <li key={k}>{l.description}{l.rateBps ? ` (GST ${l.rateBps / 100}%)` : ''} · {rupees(l.taxable)}</li>)}</ul> : null}
      <FormError err={a.err} />
    </td></tr>}
  </>);
}

export function InvoiceDetail({ id }: { id: string }) {
  const q = useLoad(() => api<Invoice>(`/business/invoices/${id}`), [id]);
  return (
    <Gate q={q}>{i => (
      <section data-mscreen="InvoiceDetail" className="page narrow">
        <p className="noprint"><a href="#/invoices" className="back-link"><Icon name="back" size={14} /> Invoices</a></p>
        <article className="card invoice">
          <h1>{i.taxInvoice ? 'Tax invoice' : i.kind === 'credit_note' ? 'Credit note' : 'Invoice'} {i.number}</h1><CopyButton text={i.number} label="Copy number" />
          <div className="grid2">
            <div><h3>From</h3><p>{i.seller?.legalName}<br />{i.seller?.address}{i.seller?.gstin && <><br />GSTIN {i.seller.gstin}</>}</p></div>
            <div><h3>To</h3><p>{i.buyer?.name}<br />{i.buyer?.address}{i.buyer?.gstin && <><br />GSTIN {i.buyer.gstin}</>}</p></div>
          </div>
          <p className="small">Month {i.month} · FY {i.fy} · Place of supply {i.placeOfSupply || '—'} · SAC {i.sac} · Issued {day(i.at)}</p>
          <table><thead><tr><th scope="col">Description</th><th scope="col">Taxable</th></tr></thead>
            <tbody>{i.lines?.map((l, k) => <tr key={k}><td>{l.description}{l.rateBps ? ` (GST ${l.rateBps / 100}%)` : ''}</td><td>{rupees(l.taxable)}</td></tr>)}</tbody>
            <tfoot>
              {i.cgst > 0 && <tr><td>CGST</td><td>{rupees(i.cgst)}</td></tr>}{i.sgst > 0 && <tr><td>SGST</td><td>{rupees(i.sgst)}</td></tr>}{i.igst > 0 && <tr><td>IGST</td><td>{rupees(i.igst)}</td></tr>}
              <tr><th scope="row">Total</th><th>{rupees(i.gross)}</th></tr>
            </tfoot></table>
          <button className="btn noprint" onClick={() => window.print()}>Print / save as PDF</button>
        </article>
      </section>
    )}</Gate>
  );
}

// ================= settings & support =================
export function Settings({ signOut, looks = false }: { signOut: () => void; looks?: boolean }) {
  const a = useAction();
  return (
    <section data-mscreen="Settings" className="page narrow">
      <h1>Settings</h1>
      <div className="card"><h2>Security</h2>
        <p className="muted small">2-step verification, devices and password are managed in your LoopVib account (shared with the app). This tab keeps you signed in only until you close it.</p>
        <div className="row"><a className="btn" href={`${WEB_APP_URL}?space=glow`}>Open account settings</a>
          <button className="btn btn--danger" disabled={a.busy} onClick={() => a.run(async () => { await api('/auth/logout-all', { method: 'POST' }); signOut(); })}>Sign out everywhere</button></div>
        <FormError err={a.err} />
      </div>
      <Devices signOut={signOut} />
      <PublicPage />
      <BusinessEvents />
      <BusinessApi />
      <MotionChoice />
      {looks && <LookPicker />}
    </section>
  );
}

/** R124: the person's own animation switch for this browser (admin switches decide what exists; this only turns them off for me). */
function MotionChoice() {
  const [off, setOff] = useState(() => { try { return localStorage.getItem(MOTION_KEY) === 'off'; } catch { return false; } });
  const flip = () => { const n = !off; try { localStorage.setItem(MOTION_KEY, n ? 'off' : 'on'); } catch { /* storage blocked */ } setOff(n);
    api<Parameters<typeof applyMotion>[0]>('/app-config').then(c => applyMotion(c)).catch(() => undefined); };
  return (
    <div className="card"><h2>Animations</h2>
      <p className="muted small">Small movements when things appear or change. They are also off automatically when your device asks for less motion, on data saver, on slow networks and on low-memory devices.</p>
      <label className="check"><input type="checkbox" checked={!off} onChange={flip} /> Show animations in this browser</label>
    </div>
  );
}

/** Signed-in devices (audit B7): see where this LoopVib account is signed in and end any of them. Hidden where the admin turned the list off. */
function Devices({ signOut }: { signOut: () => void }) {
  const q = useLoad(() => api<{ items: Ses[] }>('/me/sessions').then(r => sortSessions(r.items)).catch(e => { if (e instanceof ApiError && [403, 404, 405].includes(e.status)) return null; throw e; }), []);
  const a = useAction();
  if (q.data === null && !q.loading && !q.error) return null;
  const end = async (x: Ses) => { if (!await ask(x.current ? 'Sign out this browser?' : `Sign out ${deviceName(x)}?`, 'Sign out')) return;
    a.run(async () => { const r = await api<{ signedOutSelf?: boolean }>(`/me/sessions/${encodeURIComponent(x.id)}`, { method: 'DELETE' }); if (endsHere(r, x)) signOut(); else q.reload(); }); };
  return (
    <div className="card" aria-labelledby="devices-title"><h2 id="devices-title">Signed-in devices</h2>
      <p className="muted small">Everywhere your LoopVib account is signed in: the app and the web. Don't recognise one? Sign it out, then change your password in account settings.</p>
      <Gate q={q}>{xs => xs && xs.length ? <>
        <ul className="list">{xs.map(x => <li key={x.id} className="row"><div className="grow"><b>{deviceName(x)}</b>{x.current ? <> <span className="pill pill--ok">This browser</span></> : null}
          <div className="muted small">Last used {when(x.lastSeen ?? x.createdAt)}{x.ip ? ` · ${x.ip}` : ''}</div></div>
          <button className="btn" disabled={a.busy} onClick={() => end(x)}>Sign out</button></li>)}</ul>
        {xs.length > 1 && <button className="btn" disabled={a.busy} onClick={async () => { if (await ask('Sign out every other device? This browser stays signed in.', 'Sign out')) a.run(async () => { await api('/me/sessions/revoke-others', { method: 'POST' }); q.reload(); }); }}>Sign out all other devices</button>}
      </> : <Empty title="No other devices">Only this browser is signed in.</Empty>}</Gate>
      <FormError err={a.err} />
    </div>
  );
}

export function Support() {
  return (
    <section data-mscreen="Support" className="page narrow">
      <h1>Helpdesk</h1>
      <div className="card">
        <ul className="list">
          <li><b>Payments, refunds, invoices:</b> email <SupportMail subject="Ads Manager billing" /> with your order reference or invoice number. Unspent budget of a stopped campaign stays in your wallet; refunds of wallet balance follow the published refund terms.</li>
          <li><b>Campaign review:</b> the reviewer note on the campaign tells you what to change; edit and submit again.</li>
          <li><b>What we never do:</b> show ads in Hush, chats or calls; target by messages, health or other sensitive traits; target teens; sell personal data; guarantee reach, leads or installs.</li>
        </ul>
      </div>
      <Tickets />
    </section>
  );
}

export const isNoAccount = (e: unknown) => e instanceof ApiError && e.status === 404;

/** R53 campaign analytics by time window (approved 2 Dec). Hidden on a server that doesn't return windows. */
function WindowReport({ id }: { id: string }) {
  const [w, setW] = useState<Win>('7d');
  const q = useLoad(() => api<WinReport>(`/business/campaigns/${id}/report?window=${w}`), [id, w]);
  if (!q.loading && !q.error && !hasWindows(q.data)) return null;
  return (
    <div data-mscreen="WindowReport" className="card" aria-busy={q.loading}>
      <div className="row" role="group" aria-label="Time window">{WINDOWS.map(([k, l]) => <button key={k} type="button" className={`btn${w === k ? ' btn--primary' : ''}`} aria-pressed={w === k} onClick={() => setW(k)}>{l}</button>)}</div>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : !q.data ? <Loading rows={2} /> : null}
      {q.data && hasWindows(q.data) ? <div className="stats">{winTiles(q.data).map(t => <Stat key={t.label} label={t.label} value={t.value} note={t.note} />)}</div> : null}
      {q.data?.reachNote ? <p className="muted small">{q.data.reachNote}</p> : null}
      <p className="muted small">Paid results only. Organic results of your posts are in the Glow app's creator analytics.</p>
    </div>
  );
}

/** R67: what this campaign would cost, from the server's own rates (an estimate; nothing is stored or charged). Hidden on a server without it. */
function QuotePanel({ body }: { body: ReturnType<typeof quoteBody> }) {
  const now = body ? JSON.stringify(body) : ''; const [key, setKey] = useState(now);      // asked once the typing rests, not at every letter
  useEffect(() => { if (now === key) return; const t = setTimeout(() => setKey(now), 400); return () => clearTimeout(t); }, [now, key]);
  const q = useLoad(() => key ? api<Quote>('/business/campaigns/quote', { method: 'POST', body: JSON.parse(key) }).catch(e => { if (e instanceof ApiError && [403, 404].includes(e.status)) return null; throw e; }) : Promise.resolve(null), [key]);
  const was = useRef<Quote | null>(null); if (q.data) was.current = q.data; const x = q.data ?? (q.loading || now !== key ? was.current : null);      // the last price stays, dimmed, while the new one is worked out
  if (!body) return null;
  if (q.error && now === key) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!x) return q.loading ? <p className="muted small" role="status">Working out the price…</p> : null;
  return (
    <div className="card" aria-live="polite" aria-busy={x !== q.data || now !== key} style={x !== q.data || now !== key ? { opacity: .6 } : undefined}>
      <h3>Estimate</h3>
      {x.problems.length ? <ul className="list">{x.problems.map((p, i) => <li key={i} className="form-err">{p}</li>)}</ul> : null}
      <dl className="dl">
        {x.lines.map((l, i) => <div key={i}><dt>{l.label}</dt><dd>{rupees(l.amount)}</dd></div>)}
        {x.slab ? <div><dt>Price tier</dt><dd>{x.slab.name}</dd></div> : null}
        {(x.fees ?? []).map((f, i) => <div key={`f${i}`}><dt>{f.name}</dt><dd>{feeText(f)}</dd></div>)}
        {x.perDay ? <div><dt>About per day</dt><dd>{rupees(x.perDay)}</dd></div> : null}
        {shownRange(x) ? <div><dt>Times shown (estimate)</dt><dd className="estimate">{shownRange(x)}</dd></div> : null}
      </dl>
      {x.notes.map((n, i) => <p key={i} className="muted small">{n}</p>)}
    </div>
  );
}

/** R67: how many times one person may see this ad in a day (server: /business/campaigns/{cid}/bid; the auction uses the smaller of this and LoopVib's own cap). */
function FreqCap({ id }: { id: string }) {
  const q = useLoad(() => api<{ bidType: 'cpm' | 'cpc' | 'cpv' | 'cpl' | 'cpi' | 'cpd' | 'cpa' | 'cpe' | 'day' | 'dur'; maxBid: number; freqCapPerDay: number; pacing: 'even' | 'asap' }>(`/business/campaigns/${id}/bid`).catch(() => null), [id]);
  const [v, setV] = useState(''); const a = useAction();
  if (!q.data) return null;
  const n = Number(v || q.data.freqCapPerDay);
  const ok = Number.isInteger(n) && n >= 1 && n <= 50;
  return (
    <form className="card" onSubmit={e => { e.preventDefault(); if (!ok) return; a.run(async () => { const now = await api<typeof q.data>(`/business/campaigns/${id}/bid`);      // the price may have changed on this page since
      await api(`/business/campaigns/${id}/bid`, { method: 'PUT', body: { ...now!, freqCapPerDay: n } }); setV(''); q.reload(); }); }}>
      <Field label="Times one person can see it in a day" hint="1–50. LoopVib's own limit still applies if it is lower. Saving keeps the current price settings."><input type="number" min={1} max={50} value={v || String(q.data.freqCapPerDay)} onChange={e => setV(e.target.value)} aria-invalid={!ok} /></Field>
      <FormError err={a.err} /><button className="btn" disabled={a.busy || !ok || !v || n === q.data.freqCapPerDay}>Save</button>
    </form>
  );
}
